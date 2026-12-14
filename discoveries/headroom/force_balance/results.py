"""Reduce full solver outputs to the mass, force, and convergence checks used here."""
import csv
from itertools import groupby, islice
import json
import math

from run import BASES, ENERGY_KWH, HERE, PARENTS, WORK, jobs, save_csv


def member_loads(r, stations):
    # In truss.rs the three links per force node are contiguous, but the
    # solver omits links with exactly zero force. Split by endpoint instead
    # of assuming that the global truss always starts after 3 * mesh_cells.
    beams = r["structures"][:stations]
    assert all(b["kind"] == "winding beam" for b in beams)
    members = r["structures"][stations:]
    count = r["mesh_cells"]
    groups = groupby(members, key=lambda p: tuple(p["link"][1]))
    nodes = {point: list(group) for point, group in islice(groups, count)}
    assert len(nodes) == count and count % len(r["loads"]) == 0
    assert all(tuple(b["link"][0]) not in nodes for b in beams)
    local = []
    forces = {point: [0., 0., 0.] for point in nodes}
    for i, (point, links) in enumerate(nodes.items()):
        assert 1 <= len(links) <= 3
        for link in links:
            assert link["coil"] == i * len(r["loads"]) // count
            local.append(link)
            a = tuple(link["link"][0])
            scale = link["stress_pa"] * math.pi * link["outer"]**2 / link["height"]
            for axis in range(3):
                reaction = (point[axis] - a[axis]) * scale
                forces[point][axis] += reaction
                if a in forces:
                    forces[a][axis] -= reaction
    global_bars = members[len(local):]
    assert all(tuple(end) not in nodes for bar in global_bars for end in bar["link"])
    for sample in r["force_samples"]:
        force = forces[tuple(sample["position"])]
        assert math.dist(force, sample["force"]) <= 1e-7 * max(1., math.hypot(*force))
    # Check the magnitude sum and resultant for each bundle independently.
    ordered = iter(forces.values())
    gross = 0.
    for load in r["loads"]:
        bundle = list(islice(ordered, count // len(r["loads"])))
        magnitude = sum(math.hypot(*f) for f in bundle)
        net = [math.fsum(component) for component in zip(*bundle)]
        assert math.dist(net, load["net_force_n"]) <= 1e-12 * magnitude
        assert math.isclose(math.hypot(*load["net_force_n"]) / magnitude,
                            load["force_balance_index"], rel_tol=1e-9)
        gross += magnitude
    return gross, beams, local, global_bars


def check_baseline(row):
    if row["design"] not in BASES or row["level"] not in (7, 10):
        return
    with (PARENTS / "evaluations.csv").open() as stream:
        ref, = (r for r in csv.DictReader(stream) if r["source"] == "full"
                and r["design"] == ("g61" if row["design"] == "base512" else "g6")
                and int(r["level"]) == row["level"])
    # The LP may choose different optimal bars with different buckling penalties.
    for key in ("mass_kg", "energy_kwh", "peak_t", "current_margin", "bearing_mpa"):
        tolerance = .001 if key == "mass_kg" else 1e-6
        if not math.isclose(row[key], float(ref[key]), rel_tol=tolerance):
            raise ValueError(f"Disagreement with published {key} for {row['design']} at {row['level']}")


def check_path(config, packs):
    # Sample the angular path to catch stale results from a different winding.
    f = config["contour"]
    assert not any(f["b"] + f["d"])
    for i, pack in enumerate(packs):
        path = pack["path"]
        assert len(path) == 128 * config["pitch_number"]
        for j in range(0, len(path), 7):
            t = math.tau * j / len(path)
            theta = config["pitch_number"] * t + math.tau * i / len(packs)
            rho = config["major_radius"] + sum(x * math.cos(k * theta) for k, x in enumerate(f["a"], 1))
            z = sum(x * math.sin(k * theta) for k, x in enumerate(f["c"], 1))
            phi = t + sum(x * math.sin(k * theta) for k, x in enumerate(f["alpha"], 1))
            if math.dist(path[j], (rho * math.cos(phi), rho * math.sin(phi), z)) > 1e-10:
                raise ValueError("Full solve winding differs from input contour")


def summarize(name, level, q, r):
    c = q["config"]
    loads, packs = r["loads"], r["packs"]
    stations = q["counts"][0] * c["count"]
    assert len(loads) == len(packs) == c["count"]
    assert r["level"] == level and r["model"] == "truss_membrane_lp"
    check_path(c, packs)
    assert all(p[k] == c[k] for p in packs for k in ("current", "turns", "build", "height"))
    assert math.isclose(r["mass"]["conductor"] / r["mass"]["winding_matrix"],
                        c["fill"] * c["sc"]["density"] / ((1 - c["fill"]) * 1500))
    gross, beams, local, global_bars = member_loads(r, stations)
    beam = sum(b["mass"] for b in beams)
    ties = sum(b["mass"] for b in r["structures"] if b["kind"] == "tension tie")
    struts = r["mass"]["supports"]
    assert math.isclose(ties + beam, r["mass"]["reinforcement"], rel_tol=1e-9)
    assert math.isclose(sum(r["mass"].values()), r["mass_kg"], rel_tol=1e-9)
    material = c["support"]
    allowable = min(material["compressive"], material["transverseCompressive"]) / c["safety"]
    compression = -r["compression_virial_j"]
    strength_mass = compression * material["density"] / allowable
    def compressive_work(bars):
        return sum(-p["stress_pa"] * math.pi * p["outer"]**2 * p["height"]
                   for p in bars if p["kind"] == "compression strut")

    local_c = compressive_work(local)
    global_c = compressive_work(global_bars)
    assert math.isclose(compression, local_c + global_c, rel_tol=1e-9)
    bearing = max((load["strain"] - c["strand_thickness"] /
                   (2 * pack["bend_radius"] - math.hypot(pack["build"], pack["height"])))
                  * c["sc"]["transverseYoung"] / 1e6 for load, pack in zip(loads, packs))
    equilibrium = r["diagnostics"]["equilibrium_residual"]
    buckling = max(load["buckling_utilization"] for load in loads)
    strength = max(max(load["compression_utilization"], load["utilization"]) for load in loads)
    error = r["energy_kwh"] / ENERGY_KWH - 1
    checks = {
        "solver": r["feasible"] and r["mechanical_supported"] and not r["violations"],
        "energy": abs(error) <= .0002,
        "diameter": r["diameter"] <= 40,
        "margin": r["current_margin"] >= .15,
        "bearing": 0 <= bearing <= 100,
        "equilibrium": 0 <= equilibrium <= 1e-6,
        "buckling": 0 <= buckling <= 1 + 1e-10,
        "strength": 0 <= strength <= 1 + 1e-10,
        "field": r["field_energy_j"] > 0 and 0 <= r["field_residual"] <= .10,
        "virial": 0 <= r["virial_residual"] <= .12,
    }
    row = dict(design=name, level=level, stations=stations, current_a=c["current"], fill=c["fill"],
               energy_kwh=r["energy_kwh"], energy_error=error, mass_kg=r["mass_kg"], wh_kg=r["wh_kg"],
               compression_over_energy=compression / r["energy_j"], peak_t=r["peak_t"],
               diameter_m=r["diameter"], current_margin=r["current_margin"], bearing_mpa=bearing,
               stray_mt_35m=r["stray_mt"], equilibrium_residual=equilibrium,
               buckling_utilization=buckling, strength_utilization=strength,
               field_residual=r["field_residual"], virial_residual=r["virial_residual"],
               conductor_kg=r["mass"]["conductor"], matrix_kg=r["mass"]["winding_matrix"],
               beams_kg=beam, struts_kg=struts, ties_kg=ties, struts_strength_only_kg=strength_mass,
               local_compression_over_energy=local_c / r["energy_j"],
               global_compression_over_energy=global_c / r["energy_j"],
               struts_excess_kg=struts - strength_mass, local_attachments_kg=sum(p["mass"] for p in local),
               global_truss_kg=sum(p["mass"] for p in global_bars),
               max_span_m=max(b["height"] for b in beams), major_radial_n=r["major_radial_force_n"],
               minor_outward_n=sum(l["outward_n"] for l in loads), minor_inward_n=sum(l["inward_n"] for l in loads),
               gross_load_n=gross, omitted_zero_links=3 * r["mesh_cells"] - len(local),
               max_resultant_n=max(math.hypot(*l["net_force_n"]) for l in loads),
               force_balance_index=r["force_balance_index"], feasible=r["feasible"],
               violations=" | ".join(r["violations"]), study_pass=all(checks.values()),
               failed_checks=" | ".join(k for k, passed in checks.items() if not passed))
    assert math.isclose(row["local_attachments_kg"] + row["global_truss_kg"], ties + struts, rel_tol=1e-9)
    check_baseline(row)
    return row


def collect():
    rows = []
    for name, q in jobs([]):
        level = q["level"]
        path = WORK / f"{name}_{level}.json"
        row = summarize(name, level, q, json.loads(path.read_bytes()))
        rows.append(row)
        print(name, level, f"{row['wh_kg']:.5f}", f"{row['compression_over_energy']:.5f}",
              row["failed_checks"] or "pass", flush=True)
    save_csv(HERE / "evaluations.csv", rows)


if __name__ == "__main__":
    collect()

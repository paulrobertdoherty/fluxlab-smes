"""O2d fixed hardware check. Regenerate the field, solve the displacement
equations with enclosures and test every angular harmonic at every load.
"""

import argparse

from certificate import exact, I, V, PI, TAU, imin, imax, pos, SF, SIGC
from common import HERE, save, table
from wheel_fields import GRIDS
from wheel_magnetic import geometry, magnetic, winding, check_magnetic
from wheel_equilibrium import equilibrium, bar_checks, mirror, read_bars
from tangent import certify


def print_intervals(x):
    if isinstance(x, I):
        return x.display(15)
    if isinstance(x, dict):
        return {k: print_intervals(y) for k, y in x.items()}
    if isinstance(x, (tuple, list)):
        return [print_intervals(y) for y in x]
    return x


def rib_check(q, v, w):
    """Each biaxial section has four bonded, titanium load paths, plus the
    full carbon bending beam. Use full half-width load and cantilever Euler.
    """
    m = q["sectors"]
    x, diag = geometry(q["packs_um"])
    depth = q["depth_10um"]
    ribs = q["ribs_area_01mm2"]
    assert len(depth) == len(ribs) == len(x)
    assert depth == depth[::-1]
    pressure = []
    buckling = []
    gauge = []
    beam = []
    rib_mass = V(0)
    beam_mass = V(0)
    volume = V(0)
    radius = []
    top = []
    for i, ((r, z, b, h), load) in enumerate(zip(x, v["loads"])):
        assert type(depth[i]) is int and depth[i] > 0
        d = V(depth[i]) / 100000
        pos(h - d)
        volume += TAU * r * b * h
        beam_mass += 1570 * m * w["span"][i] * b * d
        beam.append((w["depth"][i] / d).sq())
        assert len(ribs[i]) == 4
        i0, i1, i2, i3 = ribs[i]
        assert [i0, i1, i3, i2] == ribs[-1 - i]
        radius.append(r + diag[i] / 2)
        top.append(abs(z) + diag[i] / 2)
        for j, (A, P) in enumerate(zip(ribs[i], load["ribs"])):
            if "fork_um" in q:
                assert len(A) == 8
                areas = A
                demand = load["profiles"][j]
            else:
                areas = [A]
                demand = [P]
            assert all(type(x) is int and x >= 1000 for x in areas)
            values = [V(x) / 10**7 for x in areas]
            a = imin(*values)
            g = imin(h, b) / 2
            L = b if j < 2 else h
            F = P / m
            pressure.extend(x / (m * SIGC * t) for x, t in zip(demand, values))
            buckling.append(4 * F * SF * L.sq() / (PI * 107000000000 * a.sq()))
            gauge.append(4 * F * SF * L.sq() / (PI.sq() * 107000000000 * g.sq() * a))
            rib_mass += 4420 * sum(values) * m * L / (2 * len(values))
            # Individual rib clearance in its winding envelope. Two axes
            # share the bonded section and the transfer point by definition.
            dia = 2 * (imax(*values) / PI).sqrt()
            pos((h if j < 2 else b) - dia)
            pos(w["span"][i] - dia)
    fill = V(q["fill"])
    checks = dict(
        beam=imax(*beam),
        rib_stress=imax(*pressure),
        rib_euler=imax(*buckling),
        rib_gauge=imax(*gauge),
    )
    pos(1 - imax(*checks.values()))
    mass = dict(
        conductor=volume * 8500 * fill,
        matrix=volume * 1500 * (1 - fill),
        beams=beam_mass,
        ribs=rib_mass,
    )
    return checks, mass, imax(*radius), imax(*top)


def run(name, grids, stable=True):
    q = exact(HERE / f"{name}.json")
    m = q["sectors"]
    assert 0 <= q["registration_um"] <= 5000 and type(q["registration_um"]) is int
    rest, _ = read_bars(q)
    items = {}
    modal = []
    total = {}
    for k in grids:
        v = magnetic(q["packs_um"], q["drives_At"], k)
        w = winding(q, v)
        checks = check_magnetic(q, v, w)
        p, states, b, du = equilibrium(q, v)
        a, bar_mass, terms, R, Z = bar_checks(q, p, states)
        c, local_mass, maxr, maxz = rib_check(q, v, w)
        if "fork_um" in q:
            from wheel_joint import head_check

            c["crosshead"], local_mass["crossheads"] = head_check(q, p, states)
        radius = imax(R, maxr)
        top = imax(Z, maxz)
        pos(20 - radius)
        pos(35 - (radius.sq() + top.sq()).sqrt())
        checks.update(**a, **b, **c, diameter_m=2 * radius, height_m=2 * top)
        part_masses = dict(**bar_mass, **local_mass)
        for label, mass in part_masses.items():
            total[label] = imax(total.get(label, V(0)), mass)
        if stable:
            blocks = certify(p, m, mirror, terms, subdivision=2)
            modal.extend(dict(k=k, **r) for r in blocks)
            worst = min(blocks, key=lambda row: float(row["lo_N_m"]))
            checks.update(minimum_block=worst)
            if not all(r["positive"] for r in blocks):
                print(k, worst, flush=True)
                table(HERE / f"{name}_failed_modes.csv", modal)
                raise ArithmeticError("stability")
        items[k] = dict(
            checks=checks,
            linear_generalized_m=du,
            loaded_rz_m=p,
            frame_N=[e[-1] for e in states],
            frame_m=[e[-2] for e in states],
            resultants_N=[x["force"] for x in v["loads"]],
            peak_rib_forces_N=[[f / m for f in x["ribs"]] for x in v["loads"]],
        )
        print(
            k,
            checks["energy_Wh"].display(3),
            checks["margin"].display(6),
            checks["registration_m"].display(7),
            checks.get("minimum_block", {}).get("lo_N_m"),
            flush=True,
        )
    # Fix one mass for all loads. Every mirrored element is charged at its
    # maximum of free and all certified loaded lengths, including rods.
    for kind in ("rim", "spoke", "hub", "strut"):
        total[kind] = V(0)
    for j, (i, t, h, A, E, c, L0) in enumerate(read_bars(q)[1]):
        kind = "rim" if i == t else "strut" if t < 5 else "hub" if i >= 5 else "spoke"
        L = imax(L0, *[item["frame_m"][j] for item in items.values()])
        total[kind] += A * L * m * (4420 if kind == "strut" else 1570)
    kg = sum(total.values())
    for item in items.values():
        x = item["checks"]
        e = x["energy_Wh"]
        x.update(wh_kg=e / kg, spare_kg=e / 20 - kg, spare_205_kg=e / V("20.5") - kg)
    for field in ("peak_T", "energy_Wh"):
        u = [item["checks"][field] for item in items.values()]
        pos(V("1.08") - imax(*u) / imin(*u))
    score = imin(*(item["checks"]["wh_kg"] for item in items.values()))
    report = dict(
        model="O2d",
        input=f"{name}.json",
        total_kg=kg,
        mass_kg=total,
        minimum_Wh_kg=score,
        grids=items,
        complete=tuple(grids) == GRIDS and stable,
    )
    print(
        "kg",
        kg,
        "minimum Wh/kg",
        score,
        "all grids and blocks",
        report["complete"],
        flush=True,
    )
    out = name if report["complete"] else name + "_partial"
    save(HERE / f"{out}_certificate.json", print_intervals(report))
    if modal:
        table(HERE / f"{out}_modes.csv", modal)
    return report


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--grids", nargs="+", type=int, default=GRIDS)
    args = ap.parse_args()
    run(args.name, args.grids)

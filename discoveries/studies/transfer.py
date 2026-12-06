"""Transfer matched installed windings across catalog grades, coupling and mass classes."""
import copy
import itertools

from refine import bound, read
from scan import Fluxlab, OUT, verified, write_json


PARENTS = ("density_bonded_utility_r4", "density_decoupled_utility_r3",
           "density_bonded_compact_r5", "density_decoupled_compact_r3")
TRACKS = ("bonded", "decoupled")
SIZES = ("utility", "1000", "500")


def installed(config):
    c = copy.deepcopy(config)
    pose, = c["poses"]
    for key in ("radius", "height", "build", "band", "former", "current", "prestress_mpa"):
        if pose[key] is not None:
            c[key], pose[key] = pose[key], None
    return c


def rescale(config, factor):
    c = dict(config)
    for key in ("radius", "height", "build", "band", "former", "current"):
        c[key] *= factor
    c["band"] = max(c["band"], .0002)
    c["former"] = max(c["former"], .0002)
    return c


DIMENSION_LIMITS = {
    "radius": (.01, 10), "height": (.001, 10), "build": (.001, 2),
    "band": (.0002, 1), "former": (.0002, 1), "current": (.001, 1e7),
}


def dimensions_bounds(config, intervals):
    return [bound(key, max(DIMENSION_LIMITS[key][0], lo * config[key]),
                  min(DIMENSION_LIMITS[key][1], hi * config[key]))
            for key, lo, hi in intervals]


def main():
    server = Fluxlab()
    rows, best = [], {}
    sizes = {"utility": None, "1000": 1000, "500": 500}
    try:
        catalog = server.call("list_materials")
        materials = {m["id"]: {k: v for k, v in m.items() if k != "specificTensileJPerKg"}
                     for m in catalog["superconductors"] + catalog["structures"]}
        for name in PARENTS:
            parent = read(OUT / f"archives/{name}.json")["candidates"][0]
            source = installed(parent["config"])
            choices = itertools.product(
                TRACKS, SIZES,
                (("nbti", 4.2), ("nb3sn", 4.2), ("rebco", 15), ("rebco", 20), ("mgb2", 20)),
                ("titanium", "carbon"), (.90, 1., 1.06))
            while points := list(itertools.islice(choices, 24)):
                configs = []
                for mode, size, (grade, temp), support, drive in points:
                    cap = sizes[size]
                    factor = (cap * .96 / parent["result"]["mass_kg"]) ** (1/3) if cap else 9 / source["radius"]
                    c = rescale(source, factor)
                    c.update(coupling=mode, sc=dict(materials[grade], temperature=temp),
                             limits=dict(c["limits"], mass=cap, probe_radius=35, diameter=40),
                             support=materials[support], current=c["current"] * drive)
                    if mode == "decoupled":
                        c["prestress_mpa"] = 0.
                    configs.append(c)
                results = server.call("evaluate_batch", configs=configs, auto_size=False)["results"]
                for point, c, response in zip(points, configs, results, strict=True):
                    mode, size, grade, support, drive = point
                    result = response.get("result", {})
                    row = dict(id=len(rows), parent=name, parent_trial=parent["id"], coupling=mode,
                               scale_target_kg=sizes[size], conductor=grade[0], temperature=grade[1],
                               support=support, drive_factor=drive, verified=verified(result),
                               violations=result.get("violations"), diagnostics=result.get("diagnostics"),
                               error=response.get("error"))
                    rows.append(row)
                    if not row["verified"]:
                        continue
                    row.update({k: result[k] for k in ("wh_kg", "mass_kg", "energy_kwh", "peak_t")})
                    if (mode, size) not in best or row["wh_kg"] > best[mode, size][0]["wh_kg"]:
                        best[mode, size] = row, c
        write_json(OUT / "archives/transfer_scan.json", rows)
        for mode, size in itertools.product(TRACKS, SIZES):
            row, c = best[mode, size]
            limits = {"radius": (.80, 1.24), "height": (.60, 1.5), "build": (.65, 1.5),
                      "band": (.45, 1.65), "former": (.65, 1.45), "current": (.78, 1.30)}
            bounds = dimensions_bounds(c, ((key, *interval) for key, interval in limits.items()))
            if mode == "bonded":
                bounds.append(bound("prestress_mpa", 0, 160))
            seed = 66000 + 10 * TRACKS.index(mode) + SIZES.index(size)
            name = f"transfer_{mode}_{size}"
            write_json(OUT / f"studies/{name}.json",
                       dict(config=c, bounds=bounds, algorithm="cmaes", seed=seed, budget=2400,
                            population=32, goal="wh_kg", auto_size=False, lock_uniform=True, top_k=12))
            print(name, "scan row", row["id"], "seed", seed, flush=True)
    finally:
        server.close()


if __name__ == "__main__":
    main()

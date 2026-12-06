"""Follow verified high-field material seeds and winning utility-search architectures."""
import argparse
from copy import deepcopy
import itertools
import json

from mesh import mesh_reader, passes_refinement
from refine import bound, evolve, read
from scan import Fluxlab, OUT, verified, write_json
from transfer import dimensions_bounds, installed


def fixed_field_study(material):
    label = "above8t" if material == "nbti" else "nb3sn_above8t"
    server = Fluxlab()
    try:
        with mesh_reader() as mesh:
            candidates = []
            for mode in ("bonded", "decoupled"):
                filename = f"high_field_{mode}_{label}.json"
                c = installed(read(OUT / "seeds" / filename))
                r = server.call("evaluate_config", config=c, auto_size=False)["result"]
                if not verified(r):
                    continue
                fixed = mesh(c)
                if passes_refinement(r, fixed) and min(r["peak_t"], fixed["peak_t"]) > 8:
                    candidates.append((r["wh_kg"], filename, c))
            if not candidates:
                raise ValueError(f"No verified seed above 8 T for {material}")
    finally:
        server.close()
    _, filename, c = max(candidates, key=lambda item: item[0])
    name = f"high_field_refine_{material}"
    intervals = (("height", .8, 1.25), ("build", .78, 1.25),
                 ("current", .92, 1.14), ("band", .65, 1.4), ("former", .72, 1.35))
    bounds = dimensions_bounds(c, intervals) + [bound("fill", .32, .85)]
    study = dict(config=c, bounds=bounds, algorithm="cmaes", auto_size=False, lock_uniform=True,
                 budget=1600, population=32, top_k=16, seed=69001 + int(material == "nb3sn"), goal="wh_kg")
    write_json(OUT / f"studies/{name}_origin.json", {"seed_file": filename})
    evolve(name, study)


def utility_candidates(archive, name):
    entries = list(archive["family_champions"].values())
    entries.extend(slot["candidate"] for slot in archive["archive"])
    yield from sorted(entries, key=lambda item: item["result"]["wh_kg"], reverse=True)
    # The densest adaptive archive member can fail level 7 while a runner-up passes.
    with (OUT / f"checkpoints/{name}.jsonl").open() as journal:
        next(journal)
        for line in journal:
            for trial in json.loads(line):
                if trial["result"] and verified(trial["result"]):
                    yield dict(id=trial["trial"]["id"], config=trial["config"], result=trial["result"])


def broad_seeds():
    """Pick the densest common-mesh contender per architecture in the four utility studies."""
    best = {}
    with mesh_reader() as mesh:
        for mode, algorithm in itertools.product(("bonded", "decoupled"), ("map_elites", "tournament")):
            name = f"{mode}_utility_{algorithm}"
            archive = read(OUT / f"archives/{name}.json")
            if archive["cancelled"] or archive["evaluated"] != archive["search"]["budget"]:
                raise ValueError(f"Finish {name} before selecting follow-up seeds")
            for entry in utility_candidates(archive, name):
                c, r = entry["config"], entry["result"]
                key = c["family"]
                if key == "freeform":
                    if not c["mirror_z"] or len(r["packs"]) < 3:
                        continue
                    key = "mirror"
                if key not in ("contour_toroid", "curve_3d", "toroidal", "mirror") or not verified(r):
                    continue
                if key in best and best[key][0] >= r["wh_kg"]:
                    continue
                if passes_refinement(r, r if r["level"] == 7 else mesh(c)):
                    best[key] = (r["wh_kg"], name, entry)
    return best


def architecture_bounds(family, c, width):
    bounds = dimensions_bounds(c, [("current", 1-width, 1+width)])
    if family == "contour_toroid":
        # Vary only occupied harmonics to retain symmetry and winding closure.
        for key in ("a", "c"):
            for i, x in enumerate(c["contour"][key]):
                if x:
                    lo, hi = sorted((x * (1 - width), x * (1 + width)))
                    bounds.append(bound(f"contour.{key}.{i}", max(-20, lo), min(20, hi)))
    elif family == "curve_3d":
        for j, curve in enumerate(c["curves"]):
            for key in ("u", "v"):
                for i, vec in enumerate(curve[key]):
                    for axis, x in enumerate(vec):
                        if abs(x) > .001:
                            lo, hi = sorted((x * (1-width), x * (1+width)))
                            bounds.append(bound(f"curves.{j}.{key}.{i}.{axis}", max(-20,lo), min(20,hi)))
    elif family == "toroidal":
        bounds.extend(dimensions_bounds(c, [(k, 1-width, 1+width) for k in ("radius","height","build")]))
    else:
        for i, p in enumerate(c["poses"]):
            for key in ("radius", "current"):
                x = p[key] if p[key] is not None else c[key]
                interval = dimensions_bounds({key:x}, [(key, 1-width, 1+width)])[0]
                interval["key"] = f"pose.{i}.{key}"
                bounds.append(interval)
    return bounds


def architecture_studies():
    server = Fluxlab()
    try:
        with mesh_reader() as mesh:
            for index, (family, (_, origin, entry)) in enumerate(sorted(broad_seeds().items())):
                for stage, width in enumerate((.08, .035), 1):
                    name = f"utility_refine_{family}_r{stage}"
                    c = deepcopy(entry["config"])
                    study = dict(config=c, bounds=architecture_bounds(family, c, width),
                                 algorithm="cmaes", auto_size=True, goal="wh_kg", seed=70000+10*index+stage,
                                 budget=24 if family in ("curve_3d","contour_toroid") else 320,
                                 population=8 if family in ("curve_3d","contour_toroid") else 20, top_k=12)
                    write_json(OUT / f"studies/{name}_origin.json", dict(study=origin, trial=entry["id"]))
                    archive = evolve(name, study)
                    for trial in archive["candidates"]:
                        r = trial["result"]
                        if r["wh_kg"] <= entry["result"]["wh_kg"] or not verified(r):
                            continue
                        fresh = server.call("evaluate_config", config=trial["config"], auto_size=False)["result"]
                        if verified(fresh) and passes_refinement(fresh, mesh(trial["config"])):
                            origin, entry = name, trial
                            break
    finally:
        server.close()


def installed_drive_studies():
    """Keep independent pose currents centered on the installed operating point."""
    server = Fluxlab()
    try:
        with mesh_reader() as mesh:
            for index, family in enumerate(("curve_3d", "mirror", "toroidal")):
                initial = f"utility_refine_{family}_r1"
                c = read(OUT / f"studies/{initial}.json")["config"]
                origin = read(OUT / f"studies/{initial}_origin.json")
                topology = read(OUT / f"studies/{origin['study']}.json")["topology"]
                native = server.call("evaluate_config", config=c, auto_size=False)["result"]
                assert verified(native) and passes_refinement(native, mesh(c))
                for stage, width in enumerate((.08, .035), 1):
                    name = f"installed_drive_{family}_r{stage}"
                    bounds = [b for b in architecture_bounds(family, c, width)
                              if b["key"] != "current" and not b["key"].endswith(".current")]
                    for i, pose in enumerate(c["poses"]):
                        current = pose["current"] if pose["current"] is not None else c["current"]
                        bounds.append(bound(f"pose.{i}.current", max(.001, current*(1-width)),
                                            min(1e7, current*(1+width))))
                    study = dict(config=c, bounds=bounds, topology=topology, algorithm="cmaes",
                                 auto_size=False, goal="wh_kg", seed=70400 + 10*index + stage,
                                 budget=32 if family == "curve_3d" else 320,
                                 population=8 if family == "curve_3d" else 20, top_k=12)
                    write_json(OUT / f"studies/{name}_origin.json", dict(origin, native_wh_kg=native["wh_kg"]))
                    archive = evolve(name, study)
                    for entry in archive["candidates"]:
                        candidate = entry["config"]
                        result = server.call("evaluate_config", config=candidate, auto_size=False)["result"]
                        if (verified(result) and result["wh_kg"] > native["wh_kg"] and
                                passes_refinement(result, mesh(candidate))):
                            c, native = candidate, result
                            origin = dict(study=name, trial=entry["id"])
                            break
    finally:
        server.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("basin", choices=("high-field","architectures","installed-drives"))
    basin = parser.parse_args().basin
    if basin == "architectures":
        architecture_studies()
    elif basin == "installed-drives":
        installed_drive_studies()
    else:
        for grade in ("nbti", "nb3sn"):
            fixed_field_study(grade)

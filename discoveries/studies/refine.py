"""Create seeded follow-up studies and run the bundled native optimizer."""
import argparse
import json
import math
import subprocess
from scan import BIN, OUT, verified, write_json


def read(path):
    return json.loads(path.read_text())


def bound(key, low, high):
    return {"key":key, "min":low, "max":high, "steps":5}


def evolve(name, study):
    path = OUT / f"studies/{name}.json"
    checkpoint = OUT / f"checkpoints/{name}.jsonl"
    archive = OUT / f"archives/{name}.json"
    if not path.exists():
        write_json(path, study)
    if not archive.exists() or read(archive)["cancelled"]:
        subprocess.run([BIN, "evolve", path, "--resume" if checkpoint.exists() else "--checkpoint",
                        checkpoint, "--out", archive], check=True)
    return read(archive)


def density(coupling, scale):
    compact = scale == "compact"
    seed = read(OUT / f"seeds/field_{coupling}_{'1000kg' if compact else 'overall'}.json")
    seed["limits"]["mass"] = 1000 if compact else None
    for stage in range(1, 6):
        bounds = []
        for key, limits in {"radius": (.03,10.), "build": (.001,2.), "height": (.002,10.),
                            "current": (1.,1e7)}.items():
            x = seed[key]
            lo, hi = (.30,2.8) if stage == 1 else (.55,1.8) if stage == 2 else (.78,1.35)
            bounds.append(bound(key, max(limits[0],lo*x), min(limits[1],hi*x)))
        if stage == 2:
            bounds.extend([bound("sc_grade",0,3), bound("reinforcement_grade",0,5),
                           bound("support_grade",0,5)])
        if stage in (4, 5):
            # Compression governed round three. Vary installed members directly
            # alongside the winding instead of relying solely on discrete auto-sizing.
            pose=seed["poses"][0]
            for key in ("band","former"):
                value=pose.get(key) or seed[key]
                seed[key]=value
                bounds.append(bound(key,max(.0002,.55*value),min(1.,1.7*value)))
        if stage == 5:
            bounds.extend([bound("reinforcement_grade",0,5),bound("support_grade",0,5)])
        if stage >= 3 and coupling == "bonded":
            bounds.append(bound("prestress_mpa",0,160))
        study = dict(config=seed, algorithm="cmaes", auto_size=True, lock_uniform=True,
                     population=28, budget=700, goal="wh_kg", top_k=8,
                     seed=63000+20*compact+stage, bounds=bounds)
        report = evolve(f"density_{coupling}_{scale}_r{stage}", study)
        if report["candidates"]:
            seed = report["candidates"][0]["config"]
        print(coupling,scale,stage,report["feasible"],flush=True)


def fourier(family):
    name = "polish_" + family
    path = OUT / f"studies/{name}.json"
    if path.exists():
        evolve(name, read(path))
        return
    # The tournament and MAP-Elites journals retain each proposed trial, including its genome.
    best = None
    for journal in sorted((OUT/"checkpoints").glob("*_*_*.jsonl")):
        if not journal.stem.endswith(("_tournament", "_map_elites")):
            continue
        with journal.open() as stream:
            next(stream)
            for line in stream:
                if not line.endswith("\n") or '"feasible":true' not in line:
                    continue
                for t in json.loads(line):
                    r = t["result"]
                    if r and t["config"]["family"] == family and verified(r):
                        if best is None or r["wh_kg"] > best[0]["result"]["wh_kg"]:
                            best = t, journal.stem
    if best is None:
        raise RuntimeError(f"No verified seed yet for {family}")
    trial, source = best
    c = trial["config"]
    bounds = []
    if family == "contour_toroid":
        f = c["contour"]
        scale = max(abs(v) for k in ("a","b","c","d") for v in f[k])
        for key in ("a","b","c","d") + (("alpha",) if f["continuous"] else ()):
            for i,x in enumerate(f[key]):
                span = (.18 if key == "alpha" else .18*scale)/(i+1)
                bounds.append(bound(f"contour.{key}.{i}", max(-20,x-span), min(20,x+span)))
    else:
        for j,curve in enumerate(c["curves"]):
            size=max(math.hypot(*v) for k in ("u","v") for v in curve[k])
            for key in ("u","v"):
                for i,vec in enumerate(curve[key]):
                    for axis,x in enumerate(vec):
                        span=.15*size/(i+1)
                        bounds.append(bound(f"curves.{j}.{key}.{i}.{axis}",max(-20,x-span),min(20,x+span)))
    bounds.append(bound("current", max(.001,.5*c["current"]), min(1e7,1.8*c["current"])))
    study = dict(config=c, bounds=bounds, seed=64001+(family=="curve_3d"),
                 budget=10000,population=40,top_k=10,algorithm="cmaes",auto_size=True,
                 goal="wh_kg",topology=dict(min_coils=1,max_coils=16,radial_limit=20,
                                           axial_limit=20,auto_size=True))
    write_json(OUT/f"studies/{name}_origin.json",dict(study=source,trial=trial["trial"]["id"]))
    print(name,source,trial["trial"]["id"], flush=True)
    evolve(name, study)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("kind",choices=["density", "fourier"])
    parser.add_argument("target")
    parser.add_argument("scale",nargs="?")
    args=parser.parse_args()
    if args.kind == "fourier":
        fourier(args.target)
    else:
        density(args.target,args.scale)

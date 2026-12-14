"""Run the independent-support driver on matched-energy, one-coordinate perturbations."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import math
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PARENTS = HERE.parent / "independent_supports"
TARGET = HERE.parents[2] / "target"
RUNNER = TARGET / "support/study"
WORK = TARGET / "force_balance"
MESHES = (7, 8, 9, 10)
ENERGY_KWH = 36674.233
BASES = ("base512", "base480")

# Each tuple changes one coefficient of the four-bundle path. Units are radians
# for alpha and metres for a and c. Coefficient indices here are zero-based.
SWEEP = {
    "pitch1": ("alpha", 0, .005),
    "pitch2": ("alpha", 1, .0025),
    "pitch3": ("alpha", 2, .005 / 3),
    "radial1": ("a", 0, .04),
    "radial2": ("a", 1, .02),
    "radial3": ("a", 2, .015),
    "vertical1": ("c", 0, .05),
    "vertical2": ("c", 1, .02),
    "vertical3": ("c", 2, .015),
}
CHANGES = {f"{name}_{sign}": (key, index, direction * step)
           for name, (key, index, step) in SWEEP.items()
           for sign, direction in (("minus", -1), ("plus", 1))}


def request(name):
    source = "study_480.json" if name == "base480" else "study_512.json"
    q = json.loads((PARENTS / source).read_text())
    if name not in BASES:
        key, index, delta = CHANGES[name]
        q["config"]["contour"][key][index] += delta
    return q


def save_csv(path, rows):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def screen(name):
    q = request(name)
    q["mode"] = "screen"
    records = []
    for level in MESHES:
        response = subprocess.run([RUNNER], input=json.dumps(dict(q, level=level)),
                                  text=True, stdout=subprocess.PIPE, check=True)
        result = json.loads(response.stdout)
        if "error" in result:
            raise ValueError(f"{name}, level {level}: {result['error']}")
        case, = result["cases"]
        assert case["n"] == q["counts"][0]
        records.append(dict(design=name, level=level, stations=case["n"] * q["config"]["count"],
                            drive_a=result["drive"], fill_16pct=case["fill"], peak_t=result["peak"],
                            diameter_m=result["diameter"], bearing_mpa=case["bearing"],
                            pack_kg=case["pack"], beams_kg=case["beam"], attachments_kg=case["attachments"]))
    return records


def screen_all(workers):
    rows = []
    with ThreadPoolExecutor(workers) as pool:
        for records in pool.map(screen, (*BASES, *CHANGES)):
            rows.extend(records)
            pressure = max(r["bearing_mpa"] for r in records)
            partial = max(r["pack_kg"] for r in records) + max(
                r["beams_kg"] + r["attachments_kg"] for r in records)
            print(records[0]["design"], round(pressure, 2), round(partial), flush=True)
    save_csv(HERE / "screening.csv", rows)


def tuned(name):
    q = request(name)
    if name not in BASES:
        with (HERE / "screening.csv").open() as stream:
            checks = [r for r in csv.DictReader(stream) if r["design"] == name]
        assert [int(r["level"]) for r in checks] == list(MESHES)
        fill = max(float(r["fill_16pct"]) for r in checks)
        q["config"]["current"] = round(float(checks[0]["drive_a"]) * 1.0001, 3)
        q["config"]["fill"] = math.ceil((fill + .0006) * 1000) / 1000
    q["integrate"] = True
    return q


def solve(job):
    name, q = job
    level = q["level"]
    case = f"{name}:{level}"
    path = WORK / f"{name}_{level}.json"
    print("Starting", case, flush=True)
    with tempfile.TemporaryDirectory(dir=WORK) as scratch:
        tmp = Path(scratch) / "full.json"
        with tmp.open("wb") as out:
            subprocess.run([RUNNER], input=json.dumps(q).encode(), stdout=out, check=True)
        result = json.loads(tmp.read_bytes())
        if "error" in result:
            raise ValueError(f"{case}: {result['error']}")
        assert result["level"] == level and result["field_energy_j"] > 0
        tmp.replace(path)
    print(case, result["wh_kg"], -result["compression_virial_j"] / result["energy_j"],
          result["current_margin"], result["violations"], flush=True)


def jobs(cases):
    if not cases:
        manifest = json.loads((HERE / "inputs.json").read_text())
        if set(manifest) != set(BASES).union(CHANGES):
            raise ValueError("Frozen inputs do not cover the complete sweep")
        for name, spec in manifest.items():
            if tuple(spec["levels"]) != MESHES:
                raise ValueError(f"Incomplete mesh series for {name}")
            q = json.loads((PARENTS / spec["parent"]).read_text())
            q["config"].update(spec["overrides"])
            expected = request(name)
            if name not in BASES:
                expected["config"].update(current=q["config"]["current"], fill=q["config"]["fill"])
            if q != expected:
                raise ValueError(f"Frozen geometry differs from sweep for {name}")
            for level in spec["levels"]:
                yield name, dict(q, integrate=True, level=level)
        return
    for case in cases:
        name, mesh = case.split(":")
        level = int(mesh)
        if level not in MESHES:
            raise ValueError(case)
        yield name, dict(tuned(name), level=level)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("screen", "full"))
    cli.add_argument("cases", nargs="*", help="design:mesh pairs, default to the published full runs")
    cli.add_argument("--jobs", type=int, default=1)
    args = cli.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    if args.mode == "screen":
        if args.cases:
            cli.error("Screening runs the entire sweep. Select individual cases in full mode.")
        screen_all(args.jobs)
    else:
        with ThreadPoolExecutor(args.jobs) as pool:
            list(pool.map(solve, jobs(args.cases)))

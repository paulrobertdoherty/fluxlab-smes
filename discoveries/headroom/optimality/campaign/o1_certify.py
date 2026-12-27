"""Conditional work floors for fixed pickup rays, also with independent currents."""

import argparse
from fractions import Fraction as Q

from common import HERE, read, save, table
from work_bound import extract, report, work_floor, common_structure, HIGH, LOW
from graph import certfile, discover, check

PATH = HERE / "o1_conditional_inputs.json"


def evaluate(inputs):
    rows = []
    for h in inputs:
        unrestricted = work_floor(h)
        graph = check(h) if certfile(h).exists() else None
        row = report(h, unrestricted, graph)
        for label, mass in [("all", unrestricted), ("graph", graph)]:
            if mass is None:
                continue
            # Necessary saving outside the global truss at this drive.
            row[f"{label}_necessary_saving_kg"] = max(
                0, int(h["fixed_lo_kg"] + mass - Q(h["energy_hi_Wh"], 20))
            )
        rows.append(row)
    table(HERE / "o1_conditional_bounds.csv", rows)
    print(len(rows), "bounds checked", flush=True)


def groups(inputs):
    by_key = {(h["name"], h["level"]): h for h in inputs}
    common = []
    for row in read(HERE / "o1_families.json"):
        keys = [tuple(x) for x in row["requests"]]
        if not all(k in by_key and certfile(by_key[k]).exists() for k in keys):
            continue
        cases = [dict(by_key[k], name=row["label"]) for k in keys]
        if max(LOW / h["energy_hi_Wh"] for h in cases) > min(
            HIGH / h["energy_lo_Wh"] for h in cases
        ):
            common.append(dict(name=row["label"], issue="no common current scale"))
            continue
        bound = common_structure(
            cases, list(map(work_floor, cases)), [check(by_key[k]) for k in keys]
        )
        common.append(bound)
    if common:
        table(HERE / "o1_conditional_common.csv", common)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    parser = argparse.ArgumentParser()
    parser.add_argument("requests", nargs="*", help="name:level or name:7,8,9,10")
    opt = parser.parse_args()
    inputs = read(PATH) if PATH.exists() else []
    known = {(h["name"], h["level"]): h for h in inputs}
    for key in opt.requests:
        name, levels = key.split(":")
        for level in map(int, levels.split(",")):
            h = extract(name, level)
            if (name, level) in known:
                assert known[name, level] == h
            else:
                known[name, level] = h
                save(PATH, list(known.values()))
            if not certfile(h).exists():
                discover(h)
    evaluate(list(known.values()))
    if (HERE / "o1_families.json").exists():
        groups(list(known.values()))

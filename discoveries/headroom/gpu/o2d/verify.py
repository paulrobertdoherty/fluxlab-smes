"""Regenerate evidence for a selected O2d proposal without CUDA or a cloud account."""

import argparse
from hashlib import sha256
from pathlib import Path
import csv

import numpy as np

from circles import CAMPAIGN, HERE, Circles, expand
from search import compare
from screen import geometry, rank
from common import read, save, table
from freeze import freeze
from wheel_fields import GRIDS
from wheel_fit import cache
import wheel_check
import wheel_split_routes
import wheel_takeup
import wheel_verify
import ramp
from certificate import exact


def cross_check(host, packs, k, row=None):
    """Compare all 25 source/receiver pairs with independent interval midpoints."""
    half = host([packs], k)[0]
    err = compare(expand(packs, half)[-1], cache(packs, k)[-1])
    record = dict(k=k, max_H=err[0], max_Br_T_A=err[1], max_Bz_T_A=err[2])
    if row:
        record["matches_device_bytes"] = sha256(half.tobytes()).hexdigest() == row["sha256"]
    return record


def check_results(name):
    q = read(CAMPAIGN / f"{name}.json")
    report = read(CAMPAIGN / f"{name}_certificate.json")
    routes = read(CAMPAIGN / f"{name}_routing.json")
    motion = read(CAMPAIGN / f"{name}_takeup.json")
    assert report["complete"] and report["input"] == f"{name}.json"
    assert list(map(int, report["grids"])) == list(GRIDS)
    assert list(routes) == ["free", *map(str, GRIDS)]
    assert float(motion["min_window_gap_m"][0]) > 0
    for state in routes.values():
        assert min(map(float, state["lower_gap_m"].values())) > 0
    with (CAMPAIGN / f"{name}_modes.csv").open() as stream:
        modes = list(csv.DictReader(stream))
    assert len(modes) == len(GRIDS) * (q["sectors"] + 2)
    assert all(r["positive"] == "True" and float(r["lo_N_m"]) > 0 for r in modes)
    with (CAMPAIGN / f"{name}_ramp_bounds.csv").open() as stream:
        samples = list(csv.DictReader(stream))
    assert [(int(r["k"]), r["current_fraction"]) for r in samples] == [
        (k, t) for k in GRIDS for t in ramp.FRACTIONS
    ]
    for sample in samples:
        assert int(sample["blocks"]) == q["sectors"] + 2
        assert min(float(sample[key]) for key in (
            "minimum_block_lower_N_m", "independent_lower_m",
            "V_lower_m", "incident_exposed_lower_m",
        )) > 0
    score = min(float(g["checks"]["wh_kg"][0]) for g in report["grids"].values())
    assert score == float(report["minimum_Wh_kg"][0])
    print(name, "verified minimum Wh/kg", score, "blocks", len(modes), flush=True)


def verify(result, index, name):
    choice = result["finalists"][index]
    if result["smoke"] or choice["k"] != 128:
        raise ValueError("Require a full-resolution finalist")
    design = freeze(choice["x"])
    packs = design["packs_um"]
    assert packs == geometry(choice["x"])
    host = Circles("host")
    # Stored parity hashes apply to the leading candidate of each track.
    checks = {r["k"]: r for r in choice.get("parity", [])}
    rows = [cross_check(host, packs, k, checks.get(k)) for k in GRIDS]
    replay = rank(choice["x"], host([packs], 128)[0])
    for key in ("estimate_Wh_kg", "hub_gap_m", "min_MN_m", "required_fill", "window_m"):
        np.testing.assert_allclose(replay[key], choice[key], rtol=1e-7, atol=1e-9)
    table(CAMPAIGN / f"{name}_parity.csv", rows)
    file = CAMPAIGN / f"{name}.json"
    save(file, design)
    wheel_verify.run(name, GRIDS)
    wheel_split_routes.run(name)
    wheel_check.run(name)
    motion = wheel_takeup.budget(exact(file))
    save(CAMPAIGN / f"{name}_takeup.json", wheel_verify.print_intervals(motion))
    ramp.run(name)
    check_results(name)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=HERE / "results/search.json")
    parser.add_argument("--index", type=int, default=0)
    parser.add_argument("--name", default="wheel_h100")
    args = parser.parse_args()
    verify(read(args.results), args.index, args.name)

"""Extra interval checks at the 14 nonzero wheel_check ramp currents.

Scale each grid’s magnetic force intervals by current fraction squared.
Each sample gets a fresh equilibrium enclosure, bar check, harmonic test and
capsule clearance proof. This does not interpolate or update the field shape.
"""

import argparse
import csv

from circles import CAMPAIGN
from certificate import I, V, exact, imin, pos
from common import read, table
from tangent import certify
from wheel_equilibrium import (
    bar_checks, cartesian, enclose, evaluate, inverse, loads, matvec, mirror,
    point, read_bars, reduce_points,
)
from wheel_fields import GRIDS
from wheel_joint import head_check
from wheel_routing import interval
from wheel_split_routes import scan

FRACTIONS = (".01", ".025", ".05", ".1", ".2", ".3", ".4", ".5", ".6",
             ".7", ".8", ".9", ".95", "1")


def sample(q, rest, bars, force, t, reference):
    # Propose a root using the existing reduced-coordinate equations.
    load = [V(t).sq() * f for f in force]
    center = reduce_points(rest)
    for _ in range(6):
        g, jac, _ = evaluate(center, bars, load)
        center = [point(y - d) for y, d in zip(center, matvec(inverse(jac), g))]
    # Prove contraction and self-inclusion on a 1 nm box around that proposal.
    radius = V("1e-9").hi
    outer = [x + I(-radius, radius) for x in center]
    g, jac, _ = evaluate(center, bars, load)
    _, bounds, _ = evaluate(outer, bars, load)
    box, error, lip = enclose(center, g, bounds, inverse(jac))
    if error.hi >= radius:
        raise ArithmeticError(f"Equilibrium enclosure failed at {t}")
    _, _, states = evaluate(box, bars, load, True)
    p = cartesian(box)
    if t == "1":
        # The independent full-load enclosure must overlap the fixed certificate.
        for pair, target in zip(p, reference):
            for a, b in zip(pair, target):
                delta = a - interval(b)
                assert delta.lo <= 0 <= delta.hi
    checks, _, terms, r, z = bar_checks(q, p, states)
    head, _ = head_check(q, p, states)
    pos(20 - r)
    modes = certify(p, q["sectors"], mirror, terms, subdivision=2)
    if not all(row["positive"] for row in modes):
        raise ArithmeticError(f"Nonpositive mode at {t}")
    worst = min(modes, key=lambda row: float(row["lo_N_m"]))
    gaps = scan(q, p)["lower_gap_m"]
    return dict(current_fraction=t, contraction_upper=lip.display(12)[1],
                radius_upper_m=error.display(18)[1],
                min_tension_lower_N=checks["min_tension_N"].display(6)[0],
                min_compression_lower_N=imin(*(
                    -n for i, j, h, a, e, l0, l, n in states if i < j < 5
                )).display(6)[0],
                bar_utilization_upper=max(
                    (checks[key] for key in ("tension", "compression", "euler", "gauge")),
                    key=lambda v: v.hi,
                ).display(9)[1],
                head_utilization_upper=head.display(9)[1],
                blocks=len(modes), minimum_block_lower_N_m=worst["lo_N_m"],
                harmonic=worst["harmonic"], parity=worst["parity"],
                **{f"{key}_lower_m": value for key, value in gaps.items()})


def run(name):
    q = exact(CAMPAIGN / f"{name}.json")
    cert = read(CAMPAIGN / f"{name}_certificate.json")
    assert cert["complete"] and cert["input"] == f"{name}.json"
    with (CAMPAIGN / f"{name}_ramp.csv").open() as stream:
        numerical = list(csv.DictReader(stream))[1:]
    assert [float(row["current_fraction"]) for row in numerical] == list(map(float, FRACTIONS))
    for row in numerical:
        assert min(float(row[key]) for key in (
            "minimum_eigenvalue_N_m", "min_tension_N", "min_compression_N")) > 0
    rest, bars = read_bars(q)
    rows = []
    for k in GRIDS:
        grid = cert["grids"][str(k)]
        pairs = grid["resultants_N"]
        force = loads(dict(loads=[dict(force=list(map(interval, pair))) for pair in pairs]),
                      q["sectors"])
        for t in FRACTIONS:
            rec = sample(q, rest, bars, force, t, grid["loaded_rz_m"])
            rows.append(dict(k=k, **rec))
        print(name, k, "ramp passed", flush=True)
    table(CAMPAIGN / f"{name}_ramp_bounds.csv", rows)
    print(name, len(rows), "positive loads,", sum(r["blocks"] for r in rows), "positive blocks")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    run(parser.parse_args().name)

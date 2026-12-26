"""Check the fixed-load mass bound. With --raw, rebuild the CSV on stdout."""
import argparse
import csv
from fractions import Fraction
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SWEEP = HERE.parent / "bundle_sweep"
RAW = HERE.parents[2] / "target" / "bundle_sweep"
CASES = [(name, mesh) for name in ("g2011_128", "g2043_128") for mesh in range(7, 11)]
TIE = Fraction(1570, 1_312_000_000)  # kg / (N m)
STRUT = Fraction(4420, 552_000_000)


def saved_inputs(name, level):
    """Reconstruct the load moments from station reactions and check against bars."""
    sys.path.insert(0, str(HERE.parent / "force_balance"))
    from results import member_loads, summarize

    q = json.loads((SWEEP / f"{name}.json").read_text())
    q["level"] = level
    raw = json.loads((RAW / f"{name}_{level}.json").read_text())
    r = raw["result"]
    assert q == raw["request"] and summarize(name, level, q, r)["study_pass"]
    c = q["config"]
    tie, strut = c["reinforcement"], c["support"]
    st = min(tie["tensile"] / c["safety"], tie["young"] * tie["strainLimit"])
    sc = min(strut["compressive"], strut["transverseCompressive"]) / c["safety"]
    assert tie["density"] / st == float(TIE) and strut["density"] / sc == float(STRUT)
    _, beams, local, bars = member_loads(r, 512)
    stations = {tuple(p["link"][0]) for p in beams}
    assert len(stations) == 512

    def signed_force_per_m(p):
        return p["stress_pa"] * math.pi * p["outer"] ** 2 / p["height"]

    # A local link (a,b) pulls on station a toward attachment b in tension.
    moments = []
    for k in range(3):
        moment = math.fsum(signed_force_per_m(p) * a[k] * (b[k] - a[k])
                           for p in local for a, b in [p["link"]] if tuple(a) in stations)
        internal = math.fsum(signed_force_per_m(p) * (b[k] - a[k]) ** 2
                             for p in bars for a, b in [p["link"]])
        assert math.isclose(moment, internal, rel_tol=1e-8)
        moments.append(moment)
    fixed = r["mass_kg"] - math.fsum(p["mass"] for p in bars)
    assert math.isclose(fixed, r["mass"]["conductor"] + r["mass"]["winding_matrix"]
                        + math.fsum(p["mass"] for p in beams + local), abs_tol=1e-5)
    x, y, z = moments
    return dict(design=name, level=level, energy_upper_Wh=math.ceil(1000 * r["energy_kwh"]),
                fixed_lower_kg=math.floor(fixed), horizontal_lower_MJ=math.floor((x + y) / 1e6),
                neg_vertical_lower_MJ=math.floor(-z / 1e6))


def bounds(inputs):
    """Exact arithmetic on integer hypotheses, rounding results outward for display."""
    e = int(inputs["energy_upper_Wh"])
    fixed = int(inputs["fixed_lower_kg"])
    h = max(0, int(inputs["horizontal_lower_MJ"]))
    v = max(0, int(inputs["neg_vertical_lower_MJ"]))
    truss = 1_000_000 * (TIE * h + STRUT * v)
    total = fixed + truss
    return dict(truss_lower_kg=math.floor(truss), assembly_lower_kg=math.floor(total),
                upper_mWh_per_kg=math.ceil(1000 * e / total),
                excess_at_20_lower_kg=math.floor(total - Fraction(e, 20)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run Python without -O so the audit checks execute.")
    if args.raw:
        rows = [saved_inputs(*case) for case in CASES]
        for row in rows:
            row.update(bounds(row))
        writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        return
    with (HERE / "bounds.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    with (SWEEP / "evaluations.csv").open() as stream:
        evaluations = {(r["design"], int(r["level"])): r for r in csv.DictReader(stream)}
    assert [(r["design"], int(r["level"])) for r in rows] == CASES
    for key, row in zip(CASES, rows):
        ref = evaluations[key]
        assert ref["study_pass"] == "True"
        assert int(row["energy_upper_Wh"]) == math.ceil(Fraction(ref["energy_kwh"]) * 1000)
        fixed = Fraction(ref["mass_kg"]) - Fraction(ref["global_truss_kg"])
        assert int(row["fixed_lower_kg"]) == math.floor(fixed)
        result = bounds(row)
        assert all(int(row[k]) == v for k, v in result.items())
        assert result["truss_lower_kg"] <= Fraction(ref["global_truss_kg"])
        print(*key, f'{result["upper_mWh_per_kg"]/1000:.3f} Wh/kg upper bound',
              f'{result["excess_at_20_lower_kg"]:,} kg over target')


if __name__ == "__main__":
    main()

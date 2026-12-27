"""Check one installed, static O1 member inventory against multiple numerical loads.

Keep exact endpoints, member role and material. Unloaded bars are permitted in
this force-only LP comparison. The per-case forces remain the solver's own.
"""

import base64
from collections import defaultdict
import hashlib
import json
import math
import sys
import zlib

from common import HERE, WORK, save, table
from summary import summarize
from work_bound import raw

sys.path.insert(0, str(HERE.parents[1] / "force_balance"))
from results import member_loads  # noqa: E402

TYPES = ("beam", "pickup_C", "pickup_Ti", "global_C", "global_Ti")


def families():
    yield "roundA3", [("roundA3_086_" + s, 10) for s in ["320", "640"]]
    yield "roundA4", [("roundA4_010_" + s + "_extended", 10) for s in ["256", "512"]]
    yield (
        "four_orig",
        [
            (s, 10)
            for s in (
                "four_rings-orig_x1",
                "four_ringsO1_256",
                "four_ringsO1_512_extended",
            )
        ],
    )
    yield "matched", [(s, 10) for s in ("matched_half", "matched_scaled")]
    for tag in ["four_rings-rev", "orderA4_010", "roundA3_086-rev", "roundA4_010-rev"]:
        yield (
            tag,
            [
                (tag + "_x" + str(i), 10)
                for i in ([2, 4] if tag == "roundA4_010-rev" else [1, 2, 4])
            ],
        )
    for tag in ["wrap0161n128", "W066", "W060", "W067"]:
        yield tag, [(tag, i) for i in (7, 8, 9, 10)]
    for file in sorted((WORK / "raw").glob("G??_x4_10.json")):
        tag = file.stem[:3]
        yield tag, [(tag + "_x" + str(i), 10) for i in (1, 2, 4)]
    for file in sorted((WORK / "raw").glob("H????_10.json")):
        yield file.stem[:5], [(file.stem[:5], i) for i in (7, 8, 9, 10)]


def parts(name, level):
    item = raw(name, level)
    q, r = item["request"], item["result"]
    row = summarize(name, q, r)
    assert row["scenario"] == "O1" and row["load_model"] == "truss_membrane_lp"
    assert not set(row["issues"].split(" | ")) - {
        "",
        "band",
        "current",
        "bearing",
        "strain",
    }
    cfg = q["config"]
    signature = cfg, q.get("factor", 1), q["stations"]
    nstations = cfg["count"] * q["stations"]
    _, beams, local, global_bars = member_loads(r, nstations)
    gauge = min(min(p["build"], p["height"]) for p in r["packs"]) / 2
    records = {}
    residual = defaultdict(lambda: [0.0, 0.0, 0.0])

    def put(p, kind, value):
        key = (kind, *sorted(map(tuple, p["link"])))
        assert key not in records, "duplicate member within a load case"
        assert math.isclose(math.dist(*p["link"]), p["height"], rel_tol=2e-12)
        assert p["mass"] > 0 and value > 0
        records[key] = (p["mass"], value, len(records))

    for b in beams:
        width = r["packs"][b["coil"]]["build"]
        depth = b["mass"] / (width * b["height"] * 1570)
        assert math.isclose(2 * b["outer"], math.hypot(width, depth), rel_tol=2e-12)
        assert b["stress_pa"] <= 1312e6 * (1 + 1e-10)
        put(b, "beam", depth)
    for group, items in [("pickup", local), ("global", global_bars)]:
        for p in items:
            L = p["height"]
            area = math.pi * p["outer"] ** 2
            N = p["stress_pa"] * area
            carbon = p["kind"] == "tension tie"
            assert carbon == (N > 0)
            if carbon:
                allowable = 1312e6 * area
            else:
                assert p["kind"] == "compression strut"
                allowable = min(
                    552e6 * area,
                    math.pi**2 * 107e9 * gauge**2 * area / (4 * 1.5 * L**2),
                    math.pi * 107e9 * area**2 / (4 * 1.5 * L**2),
                )
            assert abs(N) <= allowable * (1 + 1e-10)
            assert math.isclose(
                area * L * (1570 if carbon else 4420), p["mass"], rel_tol=2e-12
            )
            put(p, group + ("_C" if carbon else "_Ti"), area)
            a, b = p["link"]
            for i in range(3):
                value = N * (b[i] - a[i]) / L
                residual[tuple(a)][i] += value
                if group == "global":
                    residual[tuple(b)][i] -= value
    station_nodes = {tuple(p["link"][0]) for p in beams}
    core_and_stations = station_nodes.union(
        tuple(x) for bar in global_bars for x in bar["link"]
    )
    err = max(abs(v) for a in core_and_stations for v in residual[a])
    assert err < 1.0, err
    totals = split(records)
    winding = r["mass"]["conductor"] + r["mass"]["winding_matrix"]
    assert math.isclose(sum(totals.values()) + winding, row["mass_kg"], rel_tol=2e-11)
    out = dict(
        name=name,
        level=level,
        segments=row["segments_per_cell"],
        stations=nstations,
        spacing_m=row["mean_spacing_m"],
        issues=row["issues"],
        energy_Wh=row["energy_kwh"] * 1000,
        wh_kg=row["wh_kg"],
        kg=row["mass_kg"],
        gap_kg=row["excess_at20_kg"],
        conductor=r["mass"]["conductor"],
        matrix=r["mass"]["winding_matrix"],
        **totals,
        station_residual_N=err,
    )
    return signature, out, records


def split(records):
    return {
        k: math.fsum(v[0] for (kind, *_), v in records.items() if kind == k)
        for k in TYPES
    }


def mask(selected):
    """LSB first, keyed by original structure order in one solver response."""
    bits = bytearray((len(selected) + 7) // 8)
    for i, pick in enumerate(selected):
        if pick:
            bits[i // 8] |= 1 << (i % 8)
    return base64.b64encode(zlib.compress(bytes(bits), 9)).decode()


def combine(label, cases):
    first = cases[0][0]
    rows = [r for _, r, _ in cases]
    inventory = {}
    selections = []
    for case, (signature, row, records) in enumerate(cases):
        assert signature == first, label
        for key, (kg, size, index) in records.items():
            if key not in inventory or size > inventory[key][1]:
                inventory[key] = (kg, size, case, index)
    assert sum(k[0] == "beam" for k in inventory) == rows[0]["stations"]
    for case, (_, row, records) in enumerate(cases):
        selected = []
        for key, (kg, size, index) in records.items():
            cost, capacity, source, j = inventory[key]
            assert capacity >= size and cost >= kg * (1 - 2e-12)
            assert index == len(selected)
            selected.append((source, j) == (case, index))
        selections.append(
            dict(
                name=row["name"],
                level=row["level"],
                count=len(selected),
                selected=sum(selected),
                bits=mask(selected),
            )
        )
    assert sum(s["selected"] for s in selections) == len(inventory)
    winding = max(r["conductor"] + r["matrix"] for r in rows)
    assert all(
        math.isclose(winding, r["conductor"] + r["matrix"], rel_tol=2e-12) for r in rows
    )
    totals = split(inventory)
    installed = winding + sum(totals.values())
    optimistic = winding + sum(max(r[k] for r in rows) for k in TYPES)
    energy = min(r["energy_Wh"] for r in rows)
    checksum = hashlib.sha256()
    for key, (kg, size, *_) in sorted(inventory.items()):
        checksum.update(
            (json.dumps([key, kg, size], separators=(",", ":")) + "\n").encode()
        )
    out = dict(
        family=label,
        cases=len(rows),
        issues=" | ".join(sorted({r["issues"] for r in rows if r["issues"]})),
        min_Wh=energy,
        stations=rows[0]["stations"],
        spacing_m=rows[0]["spacing_m"],
        min_resized_wh_kg=min(r["wh_kg"] for r in rows),
        class_max_kg=optimistic,
        class_max_wh_kg=energy / optimistic,
        installed_kg=installed,
        installed_wh_kg=energy / installed,
        excess_kg=installed - energy / 20,
        winding=winding,
        **totals,
        members=len(inventory),
        sha256=checksum.hexdigest(),
    )
    return out, selections


def main():
    if not __debug__:
        raise RuntimeError("Assertions required")
    breakdown = {}
    installed = []
    choices = {}
    groups = []
    for label, keys in families():
        found = [k for k in keys if (WORK / "raw" / f"{k[0]}_{k[1]}.json").exists()]
        if not found:
            continue
        cases = [parts(*k) for k in found]
        for key, (_, row, _) in zip(found, cases):
            breakdown[key] = row
        if len(found) < len(keys):
            continue
        groups.append(dict(label=label, requests=found))
        entry, choices[label] = combine(label, cases)
        installed.append(entry)
        print(label, round(entry["installed_wh_kg"], 5), entry["issues"], flush=True)
        if len(found) == 3 and found[0][0].endswith("_x1"):
            label += "_refined"
            groups.append(dict(label=label, requests=found[1:]))
            entry, choices[label] = combine(label, cases[1:])
            installed.append(entry)
    table(HERE / "o1_components.csv", breakdown.values())
    table(HERE / "o1_installed.csv", installed)
    save(HERE / "o1_schedules.json", choices)
    save(HERE / "o1_families.json", groups)


if __name__ == "__main__":
    main()

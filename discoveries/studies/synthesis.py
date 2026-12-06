"""Render comparisons from published solver measurements."""
import json
from scan import OUT


def read(path):
    return json.loads(path.read_bytes())


def best_above_eight(rows):
    return max((r for r in rows.values() if min(r["peak_t"], r["mesh_7"]["peak_t"]) > 8),
               key=lambda r: (round(r["wh_kg"], 9), r["energy_kwh"]))


def high_field_summary(records):
    table = ["| Conductor | Accepted | Above 8 T | Highest accepted T | Wh/kg there | Scan row |",
             "|---|---:|---:|---:|---:|---:|"]
    for grade in ("nbti", "nb3sn", "rebco", "mgb2"):
        admitted = [r for r in records if r["verified"] and r["conditions"][-1][0] == grade]
        high = max(admitted, key=lambda r: (r["peak_t"], r["wh_kg"]))
        count = sum(r["peak_t"] > 8 for r in admitted)
        table.append(f"| {grade} | {len(admitted)} | {count} | {high['peak_t']:.3f} | "
                     f"{high['wh_kg']:.3f} | {high['id']} |")
    return [
        f"The high-field scan tested {len(records):,} combinations at 1 m and 3 m radius, with "
        "radial builds of 0.10–0.50R, heights of 0.5–2R and drive up to 14 MA-turn/m. "
        "The winding used a carbon band and titanium support. Both NbTi and Nb₃Sn "
        "operated above the measured REBCO 8 T cutoff in this scan. The following figures "
        "use adaptive native verification. Numbered finalists also receive a fixed level-7 check. "
        "[High-field scan](archives/high_field_scan.json)",
        "\n".join(table),
    ]


def comparison(rows):
    baseline = read(OUT / "studies/handoff_champions.json")
    table = ["| Category | Handoff Wh/kg | Completed Wh/kg | Change | Winning study |",
             "|---|---:|---:|---:|---|"]
    for key, ref in baseline["champions"].items():
        result = rows[key]
        density = result["wh_kg"]
        table.append(f"| {result['file'].removesuffix('.json')} | {ref['wh_kg']:.4f} | "
                     f"{density:.4f} | {density/ref['wh_kg'] - 1:+.2%} | `{result['source']}` |")
    return "\n".join(table)


def continuation(rows, transfer):
    parts = ["## Change from Neon’s handoff", comparison(rows),
             "## Transfer and operating-point refinements",
             f"{sum(r['verified'] for r in transfer)} of {len(transfer)} matched transfers passed. "
             "Four archived single windings were scaled to utility size or toward 96% of each mass cap. "
             "The transfer scan changed coupling, conductor, support and drive. The next six CMA-ES "
             "studies varied dimensions and current around the strongest feasible transfers. "
             "[Matched transfers](archives/transfer_scan.json)"]
    broad = []
    for mode in ("bonded", "decoupled"):
        for algorithm in ("tournament", "map_elites"):
            path = OUT / f"archives/{mode}_utility_{algorithm}.json"
            if path.is_file():
                archive = read(path)
                if not archive["cancelled"]:
                    broad.append((archive["evaluated"], archive["feasible"], set(archive["family_champions"])))
    if len(broad) == 4:
        families = ", ".join(sorted(set.union(*(entry[2] for entry in broad))))
        parts.append(f"The four utility tournaments and MAP-Elites runs admitted {sum(r[1] for r in broad):,} "
                     f"of {sum(r[0] for r in broad):,} native trials. Their family archives represented "
                     f"{families}. The architecture follow-ups used common-mesh screening across the four "
                     "journals to select starting points for Fourier contours, space curves, discrete "
                     "toroids and mirrored multicoil windings.")
    table = ["| Class | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 | Final fill |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for prefix in ("operating", "packing"):
        for path in sorted((OUT / "archives").glob(f"{prefix}_*.json")):
            arc = read(path)
            winners = [arc["trials"][i] for i in arc["round_winners"]]
            table.append(f"| [{path.stem}](archives/{path.name}) | " +
                         " | ".join(f"{r['wh_kg']:.4f}" for r in winners) +
                         f" | {winners[-1]['config']['fill']:.1%} |")
    parts.extend(["Each cell below shows the best level-7-checked Wh/kg of that round. Operating rounds "
                  "bracketed current at fixed installed wall dimensions. Packing rounds tested the "
                  "opposite coupling’s parent geometry and varied the fraction of winding pack occupied "
                  "by conductor. Compact proposals were scaled toward 99.5% of the mass cap.",
                  "\n".join(table)])
    low_fill = []
    for mode in ("bonded", "decoupled"):
        arc = read(OUT / f"archives/low_fill_{mode}.json")
        winners = [arc["trials"][i]["wh_kg"] for i in arc["round_winners"]]
        low_fill.append(f"[{mode}](archives/low_fill_{mode}.json) " +
                        ", ".join(f"{density:.4f}" for density in winners))
    parts.append("At 10 m winding radius, four final rounds jointly varied fill, winding "
                 "height, radial build, band and former thickness, with 96 proposed geometries per "
                 "round and track. Rebracketing current at fixed mesh gave these round leaders "
                 "in Wh/kg. " + ". ".join(low_fill) + ".")
    table = ["| Utility current trim | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 | Round 6 |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for mode in ("bonded", "decoupled"):
        name = f"current_trim_{mode}"
        arc = read(OUT / f"archives/{name}.json")
        winners = [arc["trials"][i] for i in arc["round_winners"]]
        table.append(f"| [{mode}](archives/{name}.json) | " +
                     " | ".join(f"{r['wh_kg']:.4f}" for r in winners) + " |")
    parts.extend(["The densest native proposals from both 10,000-trial utility packing searches "
                  "exceeded the former buckling limit on the fixed mesh. The decoupled proposal "
                  "also exceeded stress and strain limits. Six follow-up rounds adjusted current "
                  "against the fixed-mesh constraints while varying fill, winding dimensions and "
                  "wall thickness. The table gives accepted assembly Wh/kg at each round.",
                  "\n".join(table)])
    control = read(OUT / "archives/packing_decoupled_utility.json")["fixed_winding_control"]
    old = next(r for r in control if r["fill"] == .72)
    best = max((r for r in control if r["verified"]), key=lambda r:r["wh_kg"])
    parts.append(f"At fixed drive and winding dimensions, changing conductor fill from {old['fill']:.0%} "
                 f"to {best['fill']:.0%} changed magnet mass from {old['mass_kg']:,.0f} to "
                 f"{best['mass_kg']:,.0f} kg at {best['energy_kwh']:,.1f} kWh. Current margin moved "
                 f"from {old['current_margin']:.1%} to {best['current_margin']:.1%}. The utility leaders "
                 f"have {rows['A']['fill']:.1%} bonded and {rows['B']['fill']:.1%} decoupled fill. "
                 "These are homogenized pack fractions. Cooling, local load transfer and quench "
                 "protection would require engineering validation. [Fixed-winding control](archives/packing_decoupled_utility.json)")
    c = rows["contour_toroid"]
    parts.append(f"The best Fourier contour stores {c['energy_kwh']/1000:.3f} MWh at "
                 f"{c['wh_kg']:.4f} Wh/kg, with {c['peak_t']:.3f} T peak field. "
                 f"Its closest constraint is {c['diagnostics']['active_constraints'][0]['name']}. "
                 f"[Winning study](archives/{c['source']}.json)")
    high = best_above_eight(rows)
    parts.append(f"The highest verified density above 8 T is {high['wh_kg']:.4f} Wh/kg "
                 f"at {high['peak_t']:.3f} T. Restricting the conductor to Nb₃Sn gives "
                 f"{rows['high_nb3sn']['wh_kg']:.4f} Wh/kg at {rows['high_nb3sn']['peak_t']:.3f} T. "
                 "Both checks use the nominal installed current on the production and level-7 meshes. "
                 f"[Overall high-field winner]({high['file']})")
    if "high_winding" in rows:
        winding = rows["high_winding"]
        parts.append(f"The highest-density single winding above 8 T stores {winding['energy_kwh']:.2f} kWh "
                     f"at {winding['wh_kg']:.4f} Wh/kg and {winding['peak_t']:.3f} T. "
                     f"[Single-winding design]({winding['file']})")
    table = ["| Follow-up | Starting study or seed | Accepted / trials | Best retained Wh/kg |",
             "|---|---|---:|---:|"]
    for path in sorted((OUT / "studies").glob("*_origin.json")):
        name = path.name.removesuffix("_origin.json")
        arc_path = OUT / f"archives/{name}.json"
        if not arc_path.is_file():
            continue
        origin, archive = read(path), read(arc_path)
        if archive["cancelled"]:
            continue
        parent = origin.get("seed_file") or f"{origin['study']} trial {origin['trial']}"
        # The native archive uses its adaptive acceptance criterion.
        best = max((c["result"]["wh_kg"] for c in archive["candidates"]), default=None)
        value = f"{best:.4f}" if best is not None else "—"
        table.append(f"| [{name}](archives/{name}.json) | {parent} | {archive['feasible']:,} / "
                     f"{archive['evaluated']:,} | {value} |")
    parts.extend(["The following searches used saved parent operating points. The final column "
                  "uses native adaptive verification and the numbered designs also require the "
                  "independent fixed-mesh check.", "\n".join(table)])
    if (OUT / "archives/installed_drive_toroidal_r2.json").exists():
        parts.append("The first mirrored-stack refinements rejected all 640 proposals because their "
                     "per-coil currents lay outside a bound centered on the global current. In the "
                     "independently driven curve and toroid, the same global bound clipped the operating "
                     "currents. Two additional rounds per family retained the installed walls and "
                     "varied each coil’s own current about its verified parent value. The original "
                     "and corrected input bounds, seeds and full trial reports are retained. "
                     "[Mirrored input](studies/installed_drive_mirror_r1.json) · "
                     "[Original rejections](archives/utility_refine_mirror_r1.json)")
    return parts

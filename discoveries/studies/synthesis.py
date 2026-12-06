"""Render comparisons from published solver measurements."""
import json
from scan import OUT


def read(path):
    return json.loads(path.read_bytes())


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


def continuation(rows, transfer):
    parts = ["## Transfer and operating-point refinements",
             f"{sum(r['verified'] for r in transfer)} of {len(transfer)} matched transfers passed. "
             "Four archived single windings were scaled to utility size or toward 96% of each mass cap. "
             "The transfer scan changed coupling, conductor, support and drive. The next six CMA-ES "
             "studies varied dimensions and current around the strongest feasible transfers. "
             "[Matched transfers](archives/transfer_scan.json)"]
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
    parts.append(f"The highest verified density above 8 T is {rows['high_field']['wh_kg']:.4f} Wh/kg "
                 f"at {rows['high_field']['peak_t']:.3f} T. Restricting the conductor to Nb₃Sn gives "
                 f"{rows['high_nb3sn']['wh_kg']:.4f} Wh/kg at {rows['high_nb3sn']['peak_t']:.3f} T. "
                 "Both checks use the nominal installed current on the production and level-7 meshes.")
    return parts

"""Rank complete journal generations, re-evaluate the exact files and publish a snapshot."""
import argparse
import copy
import datetime
import hashlib
import json
import math
import time
from field_scan import winding
from synthesis import continuation, high_field_summary
from mesh import mesh_reader, mesh_seven, passes_refinement
from scan import BIN, Fluxlab, OUT, verified, write_json


FILES = {
    "B":"01_champion_overall_decoupled", "A":"02_champion_overall_bonded",
    "B1000":"03_champion_compact_decoupled_1000kg", "A1000":"04_champion_compact_bonded_1000kg",
    "freeform":"05_best_freeform", "contour_toroid":"06_best_contour_toroid",
    "helical":"07_best_helical", "curve_3d":"08_best_curve_3d",
    "force":"09_lowest_crushing_force_balanced", "shield":"10_best_low_stray_shielded",
    "B500":"11_best_decoupled_500kg", "A500":"12_best_bonded_500kg", "toroidal":"13_best_discrete_toroidal",
    "mirror":"14_mirrored_multicoil_niche",
    "high_nb3sn":"15_high_field_nb3sn",
    "high_field":"16_best_above_8t",
}
HIGH_WINDING = "16_high_field_single_winding"


def read(p):
    return json.loads(p.read_text())


def categories(config, r):
    track = "A" if config["coupling"] == "bonded" else "B"
    keys = [track, config["family"]]
    keys.extend(track + str(limit) for limit in (500, 1000) if r["mass_kg"] <= limit)
    if r["peak_t"] > 8:
        keys.append("high_field")
        if config["family"] == "freeform" and len(r["packs"]) == 1:
            keys.append("high_winding")
        if config["sc"]["id"] == "nb3sn":
            keys.append("high_nb3sn")
    if 0 <= r["crushing_ratio"] <= .05:
        keys.append("force")
    signs = [p["current"] * p["axis"][2] for p in r["packs"]]
    if (config["family"] == "freeform" and min(signs) < 0 < max(signs) and
            config["limits"]["probe_radius"] == 3 and r["stray_mt"] <= .1):
        keys.append("shield")
    return keys


def map_cell(result):
    chi = max(0., result["crushing_ratio"])
    return min(7, int(8 * chi / (1 + chi))), min(7, (len(result["packs"]) - 1) // 2)


def order(result):
    return round(result["wh_kg"], 9), result["energy_kwh"]


def select(best, config, native, name, index, checker):
    if not verified(native):
        return
    eligible = [key for key in categories(config, native)
                if (key in FILES or key == "high_winding")
                and (key not in best or order(native) > order(best[key][1]))]
    if not eligible:
        return
    refined = mesh_seven(checker, config, native)
    if passes_refinement(native, refined):
        for key in set(eligible).intersection(categories(config, refined)):
            best[key] = config, native, name, index, map_cell(native)


def track_mirrored(mirrored, config, native, name, index, checker):
    if config["family"] != "freeform" or not config["mirror_z"] or len(native["packs"]) < 3:
        return
    cell = map_cell(native)
    if cell in mirrored and order(native) <= order(mirrored[cell][1]):
        return
    fixed = mesh_seven(checker, config, native)
    if passes_refinement(native, fixed) and map_cell(fixed) == cell:
        mirrored[cell] = config, native, name, index, cell


def add_mirrored_niche(best, mirrored):
    occupied = {item[4] for item in best.values()}
    cells = set()
    for path in sorted((OUT / "archives").glob("*_map_elites.json")):
        cells.update((slot["x"], slot["y"]) for slot in read(path)["archive"])
    options = [mirrored[cell] for cell in sorted(cells - occupied) if cell in mirrored]
    if options:
        best["mirror"] = max(options, key=lambda candidate: order(candidate[1]))


def gather(server, checker):
    best, progress, mirrored = {}, {}, {}
    field_rows = read(OUT / "archives/high_field_scan.json")
    for kind in ("scan", "field", "high_field"):
        path = OUT / f"studies/{kind}_selections.json"
        if not path.is_file():
            continue
        for label, i in read(path).items():
            c = read(OUT / f"seeds/{kind}_{label}.json")
            native = server.call("evaluate_config", config=c)["result"]
            if kind == "high_field":
                row = field_rows[i]
                if not row["verified"] or not math.isclose(row["wh_kg"], native["wh_kg"], rel_tol=1e-9):
                    raise ValueError(f"Saved high-field seed differs from row {i}")
            select(best, c, native, kind, i, checker)
    # Recreate admitted high-field rows, including contenders omitted by the scan's seed shortlist.
    catalog = server.call("list_materials")
    materials = {m["id"]: {k: v for k, v in m.items() if k != "specificTensileJPerKg"}
                 for m in catalog["structures"] + catalog["superconductors"]}
    records = [r for r in field_rows if r["verified"]]
    for i in range(0, len(records), 24):
        batch = records[i:i+24]
        configs = [winding(catalog["default_config"], materials, r["conditions"], True) for r in batch]
        results = server.call("evaluate_batch", configs=configs, auto_size=True)["results"]
        for row, entry in zip(batch, results, strict=True):
            native = entry["result"]
            if not verified(native) or not math.isclose(native["wh_kg"], row["wh_kg"], rel_tol=1e-9):
                raise ValueError(f"High-field scan differs at row {row['id']}")
            select(best, entry["config"], native, "high_field", row["id"], checker)
    journals = sorted((OUT / "checkpoints").glob("*.jsonl"))
    if not journals:
        raise RuntimeError("Restore the native journals using discoveries/RESUME.md")
    for journal in journals:
        n = f = 0
        with journal.open() as src:
            study = json.loads(next(src))["study"]
            for line in src:
                if not line.endswith("\n"):
                    break
                for t in json.loads(line):
                    if t["trial"]["id"] != n:
                        raise ValueError(f"Out-of-order trial at {journal.name} trial {n}")
                    n += 1
                    if t["result"] and verified(t["result"]):
                        select(best, t["config"], t["result"], journal.stem, t["trial"]["id"], checker)
                        track_mirrored(mirrored, t["config"], t["result"], journal.stem, t["trial"]["id"], checker)
                        f += 1
        progress[journal.stem] = n, f, study["budget"], study["seed"]
    for prefix in ("operating", "packing", "current_trim", "low_fill"):
        for path in sorted((OUT / "archives").glob(f"{prefix}_*.json")):
            for trial in read(path)["trials"]:
                c = trial.get("config")
                if c:
                    native = server.call("evaluate_config", config=c, auto_size=False)["result"]
                    select(best, c, native, path.stem, trial["id"], checker)
    add_mirrored_niche(best, mirrored)
    return best, progress


def verify_catalog(server, config):
    db=server.call("list_materials")
    records={m["id"]:m for m in db["structures"]+db["superconductors"]}
    sc={"nbti","nb3sn","mgb2","rebco"}
    rf={"stainless","steel","titanium","carbon","aramid","uhmwpe"}
    assert config["safety"]>=1.5 and config["concentration"]>=1.25
    for obj in [config,*config["poses"]]:
        for slot in ("sc","reinforcement","support"):
            m=obj.get(slot)
            if not m:
                continue
            assert m["id"] in (sc if slot=="sc" else rf)
            ref=records[m["id"]]
            for k,v in m.items():
                if k=="temperature" and slot=="sc":
                    assert v in ({15.,20.} if m["id"]=="rebco" else {ref[k]})
                elif isinstance(v,(float,int)):
                    assert math.isclose(v,ref[k],rel_tol=1e-12), (m["id"],k)
                else:
                    assert v==ref[k], (m["id"],k)


def save(best, server, checker):
    rows={}
    names = dict(FILES)
    # A high-field family champion already has its own numbered file.
    earlier = [best[key] for key in names if key in best and key != "high_field"]
    def already_published(candidate):
        return any(candidate[2:4] == item[2:4] or candidate[0] == item[0] for item in earlier)
    if already_published(best["high_field"]):
        del names["high_field"]
        if "high_winding" in best and not already_published(best["high_winding"]):
            names["high_winding"] = HIGH_WINDING
    for key, stem in names.items():
        if key not in best:
            continue
        c, previous, source, index, cell = best[key]
        c=copy.deepcopy(c)
        if key.endswith(("500","1000")):
            c["limits"]["mass"]=int(key[1:])
        if key == "shield":
            c["limits"]["stray_mt"] = .1
        verify_catalog(server,c)
        path=OUT/(stem+".json")
        payload=json.dumps(c,indent=2,allow_nan=False)+"\n"
        r=server.call("evaluate_config",config=json.loads(payload),auto_size=False)["result"]
        assert verified(r) and math.isclose(r["wh_kg"], previous["wh_kg"], rel_tol=1e-9), (key, source, index)
        refined = checker(c)
        assert refined.get("level") == 7, (key, source, index)
        category = "freeform" if key == "mirror" else key
        assert passes_refinement(r, refined) and category in categories(c, refined), (key, source, index)
        if key == "mirror":
            assert c["mirror_z"] and len(refined["packs"]) >= 3 and map_cell(refined) == cell
        write_json(path,c)
        assert path.read_text()==payload
        material=[c["sc"]["id"]+" "+str(c["sc"]["temperature"])+" K"]
        material.extend("/".join(sorted({p[k]["id"] for p in r["packs"]})) for k in ("reinforcement","support"))
        rows[key]=dict(file=path.name,family=c["family"],coupling=c["coupling"],materials=material,
                       source=source,trial=index,config_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                       physical_coils=len(r["packs"]), fill=c["fill"], map_cell=cell,
                       mesh_7={k: refined[k] for k in ("level", "feasible", "mechanical_supported",
                           "violations", "violation_score", "mass_kg", "wh_kg", "peak_t", "energy_kwh", "energy_j", "field_energy_j",
                           "field_residual", "virial_residual")},
                       relative_energy_shift=refined["energy_j"] / r["energy_j"] - 1,
                       relative_peak_shift=refined["peak_t"] / r["peak_t"] - 1,
                       **{k:r[k] for k in ("model","level","mechanical_supported","energy_j","field_energy_j","feasible","violations","violation_score","mass_kg","wh_kg",
                         "structural_wh_kg","energy_kwh","peak_t","crushing_ratio","stray_mt",
                         "virial_residual","field_residual","diagnostics")})
    write_json(OUT/"archives/verified_selections.json",rows)
    for unused in {FILES["high_field"], HIGH_WINDING} - set(names.values()):
        (OUT / (unused + ".json")).unlink(missing_ok=True)
    return rows


def render(rows,progress):
    scan=read(OUT/"archives/material_scan.json")
    field=read(OUT/"archives/field_scan.json")
    db=read(OUT/"studies/material_catalog.json")
    parts=[]
    add=parts.append
    add("# Fluxlab SMES discovery campaign")
    complete=sum(n==b for n,_,b,_ in progress.values())
    high_field = read(OUT / "archives/high_field_scan.json")
    transfer = read(OUT / "archives/transfer_scan.json")
    scan_count = len(scan) + len(field) + len(high_field) + len(transfer)
    status = ("Completed campaign." if complete == len(progress) else
              f"Snapshot at {datetime.datetime.now().astimezone().isoformat(timespec='seconds')}.")
    add(f"{status} The journals contain **{sum(p[0] for p in progress.values()):,}** evolutionary trials and **{sum(p[1] for p in progress.values()):,}** verified feasible results. {complete} of the {len(progress)} started native studies have completed their budgets. The four structured scans add {scan_count:,} cases. Current bracketing, verification replays and MCP pilots are excluded from these counts. Rankings below use all scored designs through the last complete generation read from each journal. They are best observed within the searched envelopes.")
    counts = [("Native evolutionary trials", sum(p[0] for p in progress.values()),
               sum(p[1] for p in progress.values()))]
    for label, records in (("Material scan", scan), ("Field scan", field),
                           ("High-field scan", high_field), ("Matched transfers", transfer)):
        counts.append((label, len(records), sum(r["verified"] for r in records)))
    for prefix, label in (("operating", "Operating-point refinements"), ("packing", "Packing refinements"),
                          ("current_trim", "Current trim"), ("low_fill", "Joint low-fill refinements")):
        count = admitted = 0
        for path in (OUT / "archives").glob(f"{prefix}_*.json"):
            trials = read(path)["trials"]
            count += len(trials)
            admitted += sum("config" in trial for trial in trials)
        counts.append((label, count, admitted))
    table = ["| Search or scan | Proposals | Feasible |", "|---|---:|---:|"]
    table.extend(f"| {label} | {count:,} | {admitted:,} |" for label, count, admitted in counts)
    table.append(f"| **Total** | **{sum(n for _, n, _ in counts):,}** | "
                 f"**{sum(f for _, _, f in counts):,}** |")
    add("\n".join(table))
    add("The table counts each proposal once per study, including repeated centers. Native trials "
        "and the scans use production adaptive acceptance. A proposal in the last four rows counts "
        "as feasible when current bracketing finds an operating point passing both meshes.")
    b,a=rows["B"],rows["A"]
    add(f"The decoupled leader stores **{b['energy_kwh']:,.3f} kWh at {b['wh_kg']:.3f} Wh/kg**. The bonded leader reaches **{a['wh_kg']:.3f} Wh/kg**. These densities use the solver’s magnet assembly mass. All studies use zero added auxiliary mass. Cryogenic plant, power conversion and site infrastructure would require separate mass estimates.")
    add("The project import (`dae4d73`) and FluxLab 0.2.0 update (`e5fcf61`) precede "
        "Neon’s handoff (`add96bb`). The handoff report covered 47,848 trials, while the "
        "restart bundle contains 56,816. This reconstruction resumes those saved generations. "
        f"The journals record {sum(p[0] for p in progress.values()) - 56816:,} additional native trials. "
        "[Published handoff](https://github.com/paulrobertdoherty/fluxlab-smes/blob/add96bb/discoveries/REPORT.md)")
    add("## Verified configurations")
    table=["| Config | Family | Coupling | Conductor · band · support | Wh/kg | Structural Wh/kg | kWh | kg | Peak T | χ | Virial K | Closest constraint |",
           "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for k,r in rows.items():
        d=r["diagnostics"]; active=d["active_constraints"][0]
        table.append(f"| [{r['file']}]({r['file']}) | {r['family']} | {r['coupling']} | {' · '.join(r['materials'])} | {r['wh_kg']:.5g} | {r['structural_wh_kg']:.5g} | {r['energy_kwh']:,.5g} | {r['mass_kg']:,.6g} | {r['peak_t']:.4g} | {r['crushing_ratio']:.4g} | {d['virial_efficiency_k']:.4g} | {active['name']} ({active['utilization']:.1%}) |")
    add("\n".join(table))
    add("K divides structural Wh/kg by the selected reinforcement’s safety-adjusted specific tensile strength. χ is the compressive virial divided in magnitude by stored energy. Force-balanced eligibility uses χ ≤ 0.05, then ranks by assembly Wh/kg. Shielded eligibility requires opposing axial currents and ≤ 0.1 mT sampled on a 3 m sphere. Matching study and trial IDs identify designs that win several categories. The 500 kg and 1,000 kg files enforce their category mass limit on import.")
    add(f"All listed files passed MCP `evaluate_config` with auto-sizing off, supported mechanics, an empty solver violation list and a raw violation score of at most {max(r['violation_score'] for r in rows.values()):.2g}. Truss sizing at its allowable can contribute machine-roundoff terms to this scalar. The selection filter caps it at 1e−12. The largest virial residual is {max(r['virial_residual'] for r in rows.values()):.2%} (limit 12%). The largest independent field-energy residual is {max(r['field_residual'] for r in rows.values()):.2%} (limit 10%). File hashes and complete diagnostic breakdowns accompany the selections. [Verification records](archives/verified_selections.json)")
    add("The production MCP result supplies the ranked Wh/kg. Every selected operating point "
        "also passes at level 7 with identical installed dimensions and current. The campaign "
        "applies the solver’s 8% convergence checks for field and energy when the adaptive "
        "evaluator stops at level 5. Archive counts use native adaptive acceptance.")
    add(f"Across {len(rows)} exported files, the largest absolute energy shift was "
        f"{max(abs(r['relative_energy_shift']) for r in rows.values()):.2%} and the largest "
        f"peak-field shift was {max(abs(r['relative_peak_shift']) for r in rows.values()):.2%}. "
        f"At level 7 the maximum virial residual was {max(r['mesh_7']['virial_residual'] for r in rows.values()):.2%} "
        f"and the maximum field-energy residual was {max(r['mesh_7']['field_residual'] for r in rows.values()):.2%}. "
        "Every fixed-mesh evaluation returned an empty violation list.")
    if "mirror" in rows:
        r = rows["mirror"]
        add(f"Config 14 is a mirrored freeform stack with {r['physical_coils']} physical coils. "
            f"Its zero-based crushing and coil-count bin is {tuple(r['map_cell'])}. "
            "It is the densest verified mirrored stack with at least three coils in a populated "
            "MAP-Elites cell unrepresented by the other numbered designs. The search included "
            "all native journals and their refinements. "
            f"[Winning study](archives/{r['source']}.json)")
    add("## Materials and controlled comparisons")
    add("The primary scan holds winding build at 0.12R, height at 0.25R, turns at 1,000 and support grade at titanium. Each pair was auto-sized at four ampere-turn loadings per metre of radius, across both coupling regimes. "+f"{sum(r['verified'] for r in scan)} of {len(scan)} cases passed. The second scan used carbon bands and supports and varied build, axial aspect ratio and drive. {sum(r['verified'] for r in field)} of {len(field)} passed. Both archives include rejection causes and constraint diagnostics. [Material scan](archives/material_scan.json) · [Field scan](archives/field_scan.json)")
    table=["| Catalog grade | Tensile kJ/kg | Strain limit | Young’s GPa | Compressive MPa | Electrical model |","|---|---:|---:|---:|---:|---|"]
    for m in db["superconductors"]+db["structures"]:
        if m["id"].startswith("custom"): continue
        mode="structural grade"
        if m["tc"]:
            mode= ("measured Jₑ grid, 0–8 T, 15–80 K, angular interpolation" if m["curve"] else
                  f"Jₑ₀ {m['je0']/1e9:.3g} GA/m², Bc₂(0) {m['bc2']:g} T, B₀ {m['b0']:g} T")
        table.append(f"| {m['id']} | {m['specificTensileJPerKg']/1000:.2f} | {m['strainLimit']:.2%} | {m['young']/1e9:.3g} | {m['compressive']/1e6:.3g} | {mode} |")
    add("\n".join(table))
    initial_peak = max(r["peak_t"] for records in (scan, field) for r in records if r["verified"])
    add("REBCO was evaluated at 15 K and 20 K in the primary scan. The solver returns zero critical current above its measured 8 T endpoint. Nb₃Sn’s analytic critical-field cutoff at 4.2 K is about 26 T. Its current allowance also falls with field and strain. The highest accepted peak in the first two scans was "
        f"{initial_peak:.3f} T. Broader winding builds in the high-field extension exceeded 8 T. Material-grade fits, operating temperatures and measured angular factors are in the catalog snapshot. [Material catalog](studies/material_catalog.json)")
    parts.extend(high_field_summary(high_field))
    table=["| R (m) | Coupling | NbTi | Nb₃Sn | REBCO 15 K | REBCO 20 K | MgB₂ |",
           "|---:|---|---:|---:|---:|---:|---:|"]
    for radius in (.2,.5,1.5,5):
        for cou in ("bonded","decoupled"):
            cells=[]
            for sc,temp in [("nbti",4.2),("nb3sn",4.2),("rebco",15),("rebco",20),("mgb2",20)]:
                vals=[r["wh_kg"] for r in scan if r["verified"] and (r["radius"],r["coupling"],r["sc"],r["temperature"])==(radius,cou,sc,temp)]
                cells.append(f"{max(vals):.3f}" if vals else "—")
            table.append("| "+" | ".join([str(radius),cou,*cells])+" |")
    add("Best verified primary-scan Wh/kg by conductor and winding radius. A dash means all tested reinforcement and loading choices failed at that point.")
    add("\n".join(table))
    control=read(OUT/"archives/coupling_control.json")["results"]
    add(f"**Coupling.** With the same 5 m NbTi winding, carbon band and titanium support, re-sizing for each coupling gave {control[0]['wh_kg']:.3f} Wh/kg decoupled and {control[1]['wh_kg']:.3f} bonded. Former buckling constrained both. In this load case the bonded winding shared hoop load. The independent optimized track winners also differ in winding dimensions or materials, so their gap combines those effects. [Matched pair](archives/coupling_control.json)")
    def lookup(data,**params):
        return next(r for r in data if r['verified'] and all(r[k]==v for k,v in params.items()))
    ctrl=dict(coupling="decoupled",sc="nbti",temperature=4.2,ampere_turns_per_m=1.8e6,reinforcement="carbon")
    m1=lookup(scan,radius=.5,**ctrl); m2=lookup(scan,radius=5.,**ctrl)
    steel=lookup(scan,radius=5.,**dict(ctrl,reinforcement="steel"))
    add(f"**Scale and material.** At fixed winding proportions and ampere-turns/R, increasing R from 0.5 to 5 m changed the decoupled NbTi/carbon result from {m1['wh_kg']:.3f} to {m2['wh_kg']:.3f} Wh/kg. Switching only the 5 m band to steel, with fresh auto-sizing, gave {steel['wh_kg']:.3f} Wh/kg. A scale increase can also permit a higher loading at a feasible current density, as the 7.55 T primary-scan case demonstrates.")
    pairs={}
    for r in field:
        if r["verified"]:
            cou,rad,bu,h,amp,sc=r["conditions"]
            pairs.setdefault((cou,rad,bu,amp,*sc),{})[h]=r
    cond,pair=max(((k,v) for k,v in pairs.items() if len(v)==2),key=lambda x:x[1][.85]['wh_kg'])
    lo,hi=pair[.4],pair[.85]
    add(f"**Winding shape.** At R = {cond[1]:g} m, build/R = {cond[2]:g} and {cond[3]/1e6:g} MA-turn/m, increasing height/R from 0.40 to 0.85 moved χ from {lo['crushing_ratio']:.3f} to {hi['crushing_ratio']:.3f} and density from {lo['wh_kg']:.3f} to {hi['wh_kg']:.3f} Wh/kg. This matched {cond[0]} {cond[4]}/carbon pair holds materials and drive fixed. Changing height changes conductor mass and peak field as well as the force distribution.")
    for key in ("B","A"):
        r=rows[key];d=r["diagnostics"]
        add(f"The {r['coupling']} leader uses {d['conductor_mass_fraction']:.1%} conductor by assembly mass. Its structural density reaches {d['virial_efficiency_k']:.1%} of its {d['theoretical_material_wh_kg']:.2f} Wh/kg reinforcement reference. Its assembly reaches {r['wh_kg']/d['theoretical_material_wh_kg']:.1%}. The closest modeled limit is {d['active_constraints'][0]['name'].replace('_',' ')}.")
    if "shield" in rows and "force" in rows:
        sh,fo=rows["shield"],rows["force"]
        add(f"The opposing-current design delivers {sh['wh_kg']:.3f} Wh/kg at {sh['stray_mt']:.4f} mT on the 3 m probe sphere. The highest density at χ ≤ 0.05 is {fo['wh_kg']:.4f} Wh/kg at χ = {fo['crushing_ratio']:.4f}. The field at other probe radii is geometry dependent.")
    density_table=["| Density series | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 | Final step |",
                   "|---|---:|---:|---:|---:|---:|---:|"]
    for coupling in ("bonded","decoupled"):
        for scale in ("compact","utility"):
            values=[]
            for stage in range(1,6):
                path=OUT/f"archives/density_{coupling}_{scale}_r{stage}.json"
                if path.exists():
                    values.append(read(path)["candidates"][0]["result"]["wh_kg"])
            if len(values)==5:
                gain=values[-1]/values[-2]-1
                density_table.append("| "+" | ".join([coupling+" "+scale,*[f"{v:.3f}" for v in values],f"{gain:+.2%}"])+" |")
    add("## Refinement history")
    add("Each entry is the best feasible assembly Wh/kg in a 700-trial round. Each subsequent round starts from the preceding winner. The last column measures the marginal gain from reopening band and support material choices with explicit wall sizing.")
    add("\n".join(density_table))
    parts.extend(continuation(rows, transfer))
    add("## Studies and reproduction")
    table=["| Native study | Seed | Checkpointed / budget | Verified |","|---|---:|---:|---:|"]
    for name,(n,f,budget,seed) in progress.items():
        table.append(f"| [{name}](studies/{name}.json) | {seed} | {n:,} / {budget:,} | {f:,} |")
    add("\n".join(table))
    add("The study JSON fixes the starting config, material records, search coordinates, population, seed and budget. Tournament and MAP-Elites each have a 5,000-trial study per coupling and size regime. The architecture searches allow a 20 m radial envelope. The compact studies also enforce ≤ 1,000 kg. Dedicated shielding and helical force-balance studies use a 3 m probe. Density refinements successively vary winding geometry, material choice and operating dimensions. Bonded rounds 3–5 also vary prestress. Rounds 4–5 directly vary installed band and former thickness after compression emerged as a bottleneck. Fourier refinements search explicit curve coefficients and transport current.")
    table=["| Config | Study or scan | Zero-based trial / row |","|---|---|---:|"]
    for r in rows.values():
        table.append(f"| {r['file']} | {r['source']} | {r['trial']} |")
    add("\n".join(table))
    add("Run these commands from the repository root. Set `study` to the exact study identifier in the table. Fresh replay outputs go to a separate directory. Use the resume command with the same input and budget after an interrupted replay.")
    add('''```bash
python3 -B discoveries/studies/scan.py
python3 -B discoveries/studies/field_scan.py
python3 -B discoveries/studies/field_scan.py --high-field
python3 -B discoveries/studies/transfer.py
mkdir -p discoveries/replay
study=decoupled_compact_tournament
./bin/fluxlab-linux-x86_64 evolve "discoveries/studies/$study.json" --checkpoint "discoveries/replay/$study.jsonl" --out "discoveries/replay/$study.json"
# Resume an interrupted replay
./bin/fluxlab-linux-x86_64 evolve "discoveries/studies/$study.json" --resume "discoveries/replay/$study.jsonl" --out "discoveries/replay/$study.json"
./bin/fluxlab-linux-x86_64 diagnose discoveries/01_champion_overall_decoupled.json
cargo build --locked --release --example campaign_mesh
python3 -B discoveries/studies/snapshot.py --complete --export
```''')
    add("The density and Fourier study generator preserves the inputs for each launched run. Fourier origin files identify the parent study and trial. The shield pilot used MCP run_evolution with the shield study, budget 8, population 4 and top_k 2. The bundled executable SHA-256 is `"+hashlib.sha256(BIN.read_bytes()).hexdigest()+"`. [Restore journals and reproduce individual refinements](RESUME.md)")
    tmp=OUT/"REPORT.md.tmp"
    tmp.write_text("\n\n".join(parts)+"\n")
    tmp.replace(OUT/"REPORT.md")


def require_complete(progress):
    for path in (OUT / "studies").glob("*.json"):
        study = read(path)
        if "config" not in study or "budget" not in study:
            continue
        name = path.stem
        if name not in progress or progress[name][0] != study["budget"]:
            raise RuntimeError(f"Complete the journal for {name} before publishing")
        report = read(OUT / f"archives/{name}.json")
        if report["cancelled"] or report["evaluated"] != study["budget"] or report["feasible"] != progress[name][1]:
            raise RuntimeError(f"Complete the report for {name} before publishing")


def snapshot(export=False, complete=False):
    server=Fluxlab()
    try:
        server.call("list_materials")
        with mesh_reader() as checker:
            best, progress = gather(server, checker)
            if complete:
                require_complete(progress)
            missing = FILES.keys() - best.keys()
            if missing:
                raise RuntimeError(f"Missing verified finalists: {', '.join(sorted(missing))}")
            rows = save(best, server, checker)
        render(rows, progress)
        if export:
            config = read(OUT / rows["B"]["file"])
            result = server.call("export_to_workspace", config=config)
            from pathlib import Path
            if read(Path(result["path"])) != config:
                raise ValueError("Workspace export differs from design 01")
    finally:
        server.close()


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--export",action="store_true")
    parser.add_argument("--after-runs",action="store_true",
                        help="Publish again when all scheduled study archives have been written")
    parser.add_argument("--complete", action="store_true", help="Require every native budget")
    args=parser.parse_args()
    if args.after_runs:
        broad={f"{c}_{s}_{a}" for c in ("bonded","decoupled") for s in ("compact","utility")
               for a in ("tournament","map_elites")}
        targeted={f"density_{c}_{s}_r{i}" for c in ("bonded","decoupled")
                  for s in ("compact","utility") for i in range(1,6)}
        expected=broad|targeted|{"shield","force","polish_contour_toroid","polish_curve_3d",
                                 "curve_symmetry_rotational","curve_symmetry_mirrored"}
        def finished():
            return {n for n in expected if (OUT/f"archives/{n}.json").exists()
                    and not read(OUT/f"archives/{n}.json")["cancelled"]}
        done=finished()
        while done!=expected:
            time.sleep(45)
            now=finished()
            if now!=done and now!=expected:
                snapshot()
            done=now
    snapshot(args.export, args.complete)

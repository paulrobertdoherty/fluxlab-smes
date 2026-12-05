"""Rank complete journal generations, re-evaluate the exact files and publish a snapshot."""
import argparse
import copy
import datetime
import hashlib
import json
import math
import time
from scan import BIN, Fluxlab, OUT, verified, write_json


FILES = {
    "B":"01_champion_overall_decoupled", "A":"02_champion_overall_bonded",
    "B1000":"03_champion_compact_decoupled_1000kg", "A1000":"04_champion_compact_bonded_1000kg",
    "freeform":"05_best_freeform", "contour_toroid":"06_best_contour_toroid",
    "helical":"07_best_helical", "curve_3d":"08_best_curve_3d",
    "force":"09_lowest_crushing_force_balanced", "shield":"10_best_low_stray_shielded",
    "B500":"11_best_decoupled_500kg", "A500":"12_best_bonded_500kg", "toroidal":"13_best_discrete_toroidal",
}


def read(p):
    return json.loads(p.read_text())


def select(best, config, r, name, index):
    if not verified(r):
        return
    track = "A" if config["coupling"] == "bonded" else "B"
    keys = [track, config["family"]]
    keys.extend(track + str(lim) for lim in (500,1000) if r["mass_kg"] <= lim)
    if 0 <= r["crushing_ratio"] <= .05:
        keys.append("force")
    signs = [p["current"]*p["axis"][2] for p in r["packs"]]
    if (config["family"]=="freeform" and min(signs)<0<max(signs) and
            config["limits"]["probe_radius"]==3 and r["stray_mt"]<=.1):
        keys.append("shield")
    for key in keys:
        if key in FILES and (key not in best or r["wh_kg"] > best[key][1]):
            best[key] = config, r["wh_kg"], name, index


def gather(server):
    best, progress = {}, {}
    for kind in ("scan","field"):
        choices=read(OUT/f"studies/{kind}_selections.json")
        for label, i in choices.items():
            c=read(OUT/f"seeds/{kind}_{label}.json")
            select(best,c,server.call("evaluate_config",config=c)["result"],kind,i)
    for journal in sorted((OUT/"checkpoints").glob("*.jsonl")):
        n=f=0
        with journal.open() as src:
            study=json.loads(next(src))["study"]
            for line in src:
                if not line.endswith("\n"):
                    break
                generation=json.loads(line)
                n+=len(generation)
                for t in generation:
                    if t["result"] and verified(t["result"]):
                        select(best,t["config"],t["result"],journal.stem,t["trial"]["id"])
                        f+=1
        progress[journal.stem]=[n, f, study["budget"], study["seed"]]
    return best,progress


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


def save(best,server):
    rows={}
    for key, stem in FILES.items():
        if key not in best:
            continue
        c,expected,source,index=best[key]
        c=copy.deepcopy(c)
        if key.endswith(("500","1000")):
            c["limits"]["mass"]=int(key[1:])
        verify_catalog(server,c)
        path=OUT/(stem+".json")
        payload=json.dumps(c,indent=2,allow_nan=False)+"\n"
        r=server.call("evaluate_config",config=json.loads(payload),auto_size=False)["result"]
        assert verified(r) and math.isclose(r["wh_kg"],expected,rel_tol=1e-9), (key,source,index)
        write_json(path,c)
        assert path.read_text()==payload
        material=[c["sc"]["id"]+" "+str(c["sc"]["temperature"])+" K"]
        material.extend("/".join(sorted({p[k]["id"] for p in r["packs"]})) for k in ("reinforcement","support"))
        rows[key]=dict(file=path.name,family=c["family"],coupling=c["coupling"],materials=material,
                       source=source,trial=index,config_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                       **{k:r[k] for k in ("model","feasible","violations","violation_score","mass_kg","wh_kg",
                         "structural_wh_kg","energy_kwh","peak_t","crushing_ratio","stray_mt",
                         "virial_residual","field_residual","diagnostics")})
    write_json(OUT/"archives/verified_selections.json",rows)
    return rows


def render(rows,progress):
    scan=read(OUT/"archives/material_scan.json")
    field=read(OUT/"archives/field_scan.json")
    db=read(OUT/"studies/material_catalog.json")
    parts=[]
    add=parts.append
    add("# Fluxlab SMES discovery campaign")
    stamp=datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    complete=sum(n==b for n,_,b,_ in progress.values())
    add(f"Snapshot at {stamp}. The journals contain **{sum(p[0] for p in progress.values()):,}** evolutionary trials and **{sum(p[1] for p in progress.values()):,}** verified feasible results. {complete} of the {len(progress)} started native studies have completed their budgets. The material and field scans add 1,344 evaluations. Rankings below use all scored designs through the last complete generation read from each journal. They are best observed within the searched envelopes.")
    b,a=rows["B"],rows["A"]
    add(f"The decoupled leader stores **{b['energy_kwh']:,.3f} kWh at {b['wh_kg']:.3f} Wh/kg**. The bonded leader reaches **{a['wh_kg']:.3f} Wh/kg**. These densities use the solver’s magnet assembly mass. All studies use zero added auxiliary mass. Cryogenic plant, power conversion and site infrastructure would require separate mass estimates.")
    add("## Verified configurations")
    table=["| Config | Family | Coupling | Conductor · band · support | Wh/kg | Structural Wh/kg | kWh | kg | Peak T | χ | Virial K | Closest constraint |",
           "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for k,r in rows.items():
        d=r["diagnostics"]; active=d["active_constraints"][0]
        table.append(f"| [{r['file']}]({r['file']}) | {r['family']} | {r['coupling']} | {' · '.join(r['materials'])} | {r['wh_kg']:.5g} | {r['structural_wh_kg']:.5g} | {r['energy_kwh']:,.5g} | {r['mass_kg']:,.6g} | {r['peak_t']:.4g} | {r['crushing_ratio']:.4g} | {d['virial_efficiency_k']:.4g} | {active['name']} ({active['utilization']:.1%}) |")
    add("\n".join(table))
    add("K divides structural Wh/kg by the selected reinforcement’s safety-adjusted specific tensile strength. χ is the compressive virial divided in magnitude by stored energy. Force-balanced eligibility uses χ ≤ 0.05, then ranks by assembly Wh/kg. Shielded eligibility requires opposing axial currents and ≤ 0.1 mT sampled on a 3 m sphere. Matching study and trial IDs identify designs that win several categories. The 500 kg and 1,000 kg files enforce their category mass limit on import.")
    add(f"All listed files passed MCP `evaluate_config` with auto-sizing off, supported mechanics, an empty solver violation list and a raw violation score of at most {max(r['violation_score'] for r in rows.values()):.2g}. Truss sizing at its allowable can contribute machine-roundoff terms to this scalar. The selection filter caps it at 1e−12. The largest virial residual is {max(r['virial_residual'] for r in rows.values()):.2%} (limit 12%). The largest independent field-energy residual is {max(r['field_residual'] for r in rows.values()):.2%} (limit 10%). File hashes and complete diagnostic breakdowns accompany the selections. [Verification records](archives/verified_selections.json)")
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
    add("REBCO was evaluated at 15 K and 20 K in the primary scan. The solver returns zero critical current above its measured 8 T endpoint. Nb₃Sn’s analytic critical-field cutoff at 4.2 K is about 26 T. Its current allowance also falls with field and strain. Neither material scan admitted a design above 8 T. Material-grade fits, operating temperatures and measured angular factors are in the catalog snapshot. [Material catalog](studies/material_catalog.json)")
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
mkdir -p discoveries/replay
study=decoupled_compact_tournament
./bin/fluxlab-linux-x86_64 evolve "discoveries/studies/$study.json" --checkpoint "discoveries/replay/$study.jsonl" --out "discoveries/replay/$study.json"
# Resume an interrupted replay
./bin/fluxlab-linux-x86_64 evolve "discoveries/studies/$study.json" --resume "discoveries/replay/$study.jsonl" --out "discoveries/replay/$study.json"
./bin/fluxlab-linux-x86_64 diagnose discoveries/01_champion_overall_decoupled.json
python3 -B discoveries/studies/snapshot.py
```''')
    add("The density and Fourier study generator preserves the inputs for each launched run. Fourier origin files identify the parent study and trial. The shield pilot used MCP run_evolution with the shield study, budget 8, population 4 and top_k 2. The bundled executable SHA-256 is `"+hashlib.sha256(BIN.read_bytes()).hexdigest()+"`.")
    tmp=OUT/"REPORT.md.tmp"
    tmp.write_text("\n\n".join(parts)+"\n")
    tmp.replace(OUT/"REPORT.md")


def snapshot(export=False):
    server=Fluxlab()
    try:
        best,progress=gather(server)
        rows=save(best,server)
        render(rows,progress)
        if export:
            server.call("export_to_workspace",config=read(OUT/rows["B"]["file"]))
    finally:
        server.close()


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--export",action="store_true")
    parser.add_argument("--after-runs",action="store_true",
                        help="Publish again when all scheduled study archives have been written")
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
    snapshot(args.export)

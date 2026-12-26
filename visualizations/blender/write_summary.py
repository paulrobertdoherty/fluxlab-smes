"""Compose the engineering note and full test tables from the checked ledger."""
from pathlib import Path
from collections import Counter
from extract_data import C,BASE,load
from verify_numbers import verify

data=load(C/'summary_data.json')
verify(data)
r=data['results']
t=data['tables']
records=data['records']
stems=['01_hero_champion_480','02_cutaway_anatomy_macro','03_virial_stress_paradigm_shift','04_architecture_zoo_gallery','05_480_vs_512_cochampions','06_milestone_evolution_sculpture']

def table(header,rows):
    def line(cols): return '| '+' | '.join(str(x).replace('|',' / ') for x in cols)+' |'
    return '\n'.join([line(header),line(['---']*len(header)),*(line(row) for row in rows)])

def num(x,n=2,d=1):
    return f'{float(x)/d:,.{n}f}' if x!='' else '—'

def plate(i,alt):
    s=stems[i-1]
    return f'![{alt}](renders/annotated/{s}.png)\n\n[Clean render](renders/raw/{s}.png) · [Blender scene](scenes/{s}.blend)'

def screen_rows():
    for key,n in [('0',468),('6',480),('61',512)]:
        rows=[q for q in t['screen'] if q['geometry']==key and q['stations_total']==str(n)]
        yield [n,*(num(q['bearing_mpa'],1) for q in sorted(rows,key=lambda v:int(v['level']))),'Withhold' if n==468 else 'Retain']

def categories():
    for key,v in records.items():
        cfg='[{}](../../discoveries/{})'.format(key,v['file'])
        yield [cfg,v['family'].replace('_',' '),v['coupling'],' · '.join(v['materials']),num(v['wh_kg'],4),
               num(v['mesh_7']['wh_kg'],4),num(v['energy_kwh'],4),num(v['mass_kg'],1),num(v['peak_t'],3),num(v['crushing_ratio'],4)]

def tests(rows,tag):
    for row in t[rows]:
        line=[row[tag].replace('_',' '),row.get('mode',row.get('source','')).replace('_',' '),row['level']]
        if rows=='support': line.append(row['total_stations'])
        line.extend([num(row['wh_kg'],3),num(row['energy_kwh'],1),num(row['mass_kg'],1,1000),num(row['peak_t'],3),num(row['current_margin'],1,.01)])
        if rows=='mesh':
            line.extend([num(row['buckling_utilization'],3),num(row['inward_n_axial_pack'],1,1e6)])
        else: line.append(num(row['bearing_mpa'],1))
        line.append('Pass' if row.get('study_pass',row.get('feasible'))=='True' else 'Fail')
        yield line

def mass_rows():
    for v,m in zip(t['timeline'][4:],t['limits']):
        yield [v['stations'],num(v['energy_kwh'],4,1000),*(num(x,1,1000) for x in (v['conductor_kg'],v['matrix_kg'],m['beam_kg'],m['ties_kg'],m['struts_kg'],v['mass_kg'])),num(v['wh_kg'])]

def timeline_rows():
    for v in t['timeline']:
        yield [v['recorded_pacific'][5:10],v['stage'],v['material'],v['mesh'] or '—',v['stations'] or '—',num(v['wh_kg']),num(v['energy_kwh'],3,1000),num(v['mass_kg'],1,1000),num(v['peak_t'])]

def test_table(name):
    head=['Design','Run','Level']
    if name=='support': head.append('Stations')
    head+=['Wh/kg','kWh','Mass t','Peak T','Margin %']
    head+=['Buckling ×','Inward MN'] if name=='mesh' else ['Bearing MPa']
    return table(head+['Check'],tests(name,'case' if name=='mesh' else 'design'))

def small(name,columns):
    return table([v[0] for v in columns],[[num(row[k],*args) if args else row[k] for _,k,*args in columns] for row in t[name]])

doc=f"""# FluxLab | Superconducting magnetic energy storage

**Keep both finalists.** At mesh level 10, the 480-station toroid stores **36.68 MWh at 17.73 Wh/kg**. The 512-station design gives up 0.13 Wh/kg and reduces peak bearing stress by **16.4 MPa**. It leads at level 7. For the next mechanical study, start with 512 stations and keep 480 as the control. Neither result establishes a practical installation or a global optimum.

[Narrated film](renders/fluxlab_showcase_narrated.mp4) · [Narrated film at 24 fps](renders/fluxlab_showcase_narrated_24fps.mp4) · [Silent film](renders/fluxlab_showcase.mp4)

[Executive poster](renders/fluxlab_executive_poster.png) · [Open the hero scene](scenes/01_hero_champion_480.blend) · [Full test tables](#test-tables) · [Reproduction](#reproduction)

**Model boundary.** Magnet assembly mass only. Auxiliary mass is zero. The calculations exclude the cryostat, refrigeration, shielding, leads, quench protection and power conversion. Stored magnetic energy in MWh divided by assembly mass gives specific energy after conversion to Wh and kg. Converter rating and ramp rate set discharge power in MW externally. These simulations give neither delivered energy nor an installed system rating.

## 1. What changed at full scale

{plate(1,'Three bronze winding packs, carbon ties and titanium struts with computed field lines, floor rings and a 1.80 m figure')}

The 480-station magnet fits a modeled 39.84 m envelope. Three series bundles each make ten poloidal revolutions and contain 1,000 electrical turns. The result uses Nb₃Sn at 4.2 K, carbon beams and ties, solid titanium struts and a 21.486 kA series current. No external-field constraint was imposed. The sampled maximum on a 35 m sphere is 228.9 mT for 480 and 231.4 mT for 512.

The [campaign](../../discoveries/REPORT.md) counted **135,400 proposals and 51,378 feasible results** across 62 native studies, four structured scans and four refinement categories. Repeated centers count once per study. Verification replays and bracketing do not add proposals. The later independent-support study is separate.

### The eight toroid milestones

{table(['Dec. 2026','Stage','Conductor','Level','Stations','Wh/kg','MWh','Mass t','Peak T'],timeline_rows())}

The [milestone record](../../discoveries/headroom/progress/milestones.csv) orders selected results by date. The early 1.65 Wh/kg REBCO toroid differs from campaign 08, a Fourier curve that rounds to the same value. The [reduced-fill note](../../ENERGY_DENSITY_HEADROOM_ANALYSIS.txt) sets NbTi fill to 12.5% and current to 85%. Its 10.808 MWh entry is an estimate using unchanged inductance and the square of the current ratio. No assembly mass was recorded there. A dash indicates an unavailable value or an inapplicable measure.

At matched 14.959 MWh the [Nb₃Sn design](../../discoveries/headroom/README.md) fell from 2,302.0 to 1,141.3 t, **50.4% lighter**. The conductor, pack dimensions, current and fill changed together. FluxLab's measured REBCO table ends at 8 T. Its analytical Nb₃Sn cutoff is 26.1 T at 4.2 K. Those are model boundaries. Field and strain reduce the usable current before cutoff.

## 2. Reading the winding section

{plate(2,'Cutaway exposing the computed winding envelope and illustrative bronze cable, carbon beam, epoxy and titanium saddle')}

A 60° azimuthal inspection window opens the first bundle. The front of the section shows equal-area cable groups, a recessed matrix and a carbon cover. The 1.38 × 0.68 m pack, 21.8% conductor fill and solver links constrain the drawing. The 512-station pack is 1.17 × 0.57 m with 17.7% fill. The [model](../../docs/MODEL.md) homogenizes conductor and matrix. The strand pattern, layers, casing, saddle, bolts and clevis details illustrate one possible arrangement. Their depiction supplies no verified joint design, clearance or extra mass. The cutaway isolates nearby members for visibility.

At level 10 the 480-station assembly includes 723.8 t of stabilized conductor and 458.2 t of matrix. FluxLab charges 1,500 kg/m³ for all nonconductor volume in the pack. The cooling channels, insulation, load transfer and quench behavior of a realizable pack remain open questions.

## 3. The mesh audit and the virial balance

{plate(3,'Bonded solenoid cut open to show the inner former, next to a tension and compression map for the toroid')}

Campaign 02 reached 10.471 Wh/kg on the production mesh. Changing radial resolution from one cell to two resolves inward forces that the coarse mesh missed. At level 10 the energy changes by just 0.054%, yet 663.8 MN acts inward and the 42.6 cm carbon former reaches **110.5 times** its external-pressure buckling limit. Levels 8–10 also fail critical current. Level 10 adds a material stress or interface shear violation. The two images use separate scale bars. The left-hand edge marks the former, not a predicted collapse shape.

{table(['Level','Radial cells','Total cells','Stored kWh','Peak T','Inward MN','Buckling ×','Current margin %'],[[v['level'],1 if v['level']=='7' else 2,v['mesh_cells'],num(v['energy_kwh']),num(v['peak_t'],3),num(v['inward_n_axial_pack'],1,1e6),num(v['buckling_utilization'],2),num(v['current_margin'],1,.01)] for v in t['mesh'] if v['case']=='original_02'])}

For an isolated magnet, the magnetic virial relation links the internal stress integral to stored energy. For the 480-station truss, the tensile and compressive force × length sums are **T = 187.26 GN·m** and **C = 47.70 GN·m**. Their difference is **V = 139.56 GJ**, compared with **E = 132.04 GJ**. The 5.69% residual and the independent 3.42% field-energy discrepancy are numerical checks. Neither establishes local strength.

At the 15.34 T peak, the magnetic pressure scale B²/(2μ₀) is 93.6 MPa. The solver obtains the 92.3 MPa bearing stress separately from concentrated force divided by contact area. Net force near zero on a complete bundle can hide high contact loads. Carbon ties are strain limited to 1,312 MPa, with density 1,570 kg/m³. Titanium struts use 552 MPa and 4,420 kg/m³. The ratio (4,420/552)/(1,570/1,312) is about **6.7** in mass per unit force × span, even before Euler buckling.

## 4. Architecture comparison

{plate(4,'Eight normalized displays with engraved physical diameters and campaign-specific materials')}

These models share a display diameter. Read the actual dimensions on the plinths. Campaign 04 weighs 995 kg within its 1,000 kg category. The shielded REBCO stack uses opposing currents at 15 K and reaches 0.0689 mT on the 3 m probe sphere. The helical torus achieves χ ≈ 0.0014 with only 0.0533 Wh/kg. Low self-compression alone does not select a lightweight magnet. The discrete toroid retains its bucking vault and sectioned diaphragms.

## 5. The support-spacing experiment

{plate(5,'Same-scale comparison of three bundles at 480 stations and four bundles at 512 stations')}

{table(['Mesh 10','480 stations','512 stations'],[
['Study input','[g6](../../discoveries/headroom/independent_supports/study_480.json)','[g61](../../discoveries/headroom/independent_supports/study_512.json)'],
['Bundles × stations per bundle','3 × 160','4 × 128'],['Specific energy at level 7','17.71 Wh/kg','17.74 Wh/kg'],
['Specific energy at level 10','17.73 Wh/kg','17.60 Wh/kg'],['Peak winding field','15.34 T','14.74 T'],
['Current margin','22.6%','20.5%'],['Bearing stress','92.3 MPa','75.9 MPa'],['Max screened bearing stress','99.0 MPa','81.7 MPa'],
['Compression C/E','0.361','0.431'],['Beams / struts / ties','480 / 12,932 / 8,671','512 / 15,742 / 12,671']])}

The [pitch-only control](../../discoveries/headroom/variable_pitch/README.md) lowered peak winding field from 13.60 to 13.35 T. Compression struts gained 52.8 t. Specific energy dropped from 14.01 to 13.60 Wh/kg at level 7. The ten-turn design changed several variables together and saved 527.2 t compared with six turns at level 10. Moving from 216 to 360 stations saves about 194 t of winding beams on either winding when the loads are held fixed. A separate hollow-strut calculation suggests 41.8 t of savings on the earlier ten-turn layout with a radius cap of 1.25× and one solid diameter at each end. The scores here retain solid struts.

The [independent-support study](../../discoveries/headroom/independent_supports/README.md) separated support count from pitch. On the newer three-bundle winding, the 360-station load replay weighs 2,176.1 t and gives 16.86 Wh/kg. **Moving to 480 stations saves 106.8 t on that same winding.** Against the earlier ten-turn solution at 360 stations, the net saving is 56.4 t. Extra unmodeled connection mass of about 470 kg per added station would consume that advantage. The 512-station design saves 164.5 t of conductor relative to 480, but its additional structure takes the overall mass 15.2 t higher.

### Bearing stress screens in MPa

{table(['Stations','Level 7','Level 8','Level 9','Level 10','Decision'],screen_rows())}

The [screening file](../../discoveries/headroom/independent_supports/screening.csv) has 1,176 rows covering 894 layouts at level 7, 52 at each intermediate level and 178 at level 10. The initial screen passed 477 of 894. It used a 99.65 MPa cutoff and fill below 94.8% at 16% current margin. The factored bearing limit is 100 MPa. The earlier 468-station winding scored 17.93 Wh/kg on a level-10 load replay, but exceeded 100 MPa at levels 8 and 9. Those are approximate screens. The finalists have complete solves only at 7 and 10. The full calculations resize members at each mesh. Neither finalist represents a single fixed structure verified on all four levels.

## 6. The mass budget for 20 Wh/kg

{plate(6,'Eight milestones and four stacks whose heights encode the modeled component masses')}

{table(['Stations','MWh','Conductor t','Matrix t','Carbon beams t','Carbon ties t','Ti struts t','Mass t','Wh/kg'],mass_rows())}

The four level-10 cases store approximately 36.68 MWh each. Totals use unrounded components. Comparing the 216- and 480-station rows gives **583.6 t** less assembly mass. The monoliths on the left use 0.5 display metres per Wh/kg. The right-hand stack uses one display metre per 300 t. The luminous plane applies to specific energy only.

At constant energy, dividing joules by 72,000 gives the allowed kilograms for 20 Wh/kg. For 480 stations, the budget is 1,833.9 t, leaving a **235.3 t** gap. For 512 the gap is **250.6 t**. The [fixed-force estimate](../../discoveries/headroom/progress/mass_limits.csv) sets the minimum strut mass to ρC/σ. Even eliminating all buckling overhead on the 480 design saves only 47.2 t, reaching 18.14 Wh/kg. The remaining gap is 188.1 t. Holding the winding, beams and V fixed and assuming ideal members, C/E would have to fall to at most 0.207 for 480 or 0.288 for 512.

Simply raising current fails the [fixed-geometry sensitivity](../../discoveries/headroom/progress/current_limits.csv). A 6.22% or 6.61% increase would drive modeled current margin to −9.0% or −6.1%, respectively. Some members already reach their factored limits. Next, integrate the distributed loads over each span, recheck one fixed structure across meshes and include joints and bracing. Vary contour shape to reduce compression at matched energy, then verify cable behavior under field, strain and temperature before taking credit for further savings.

## Test tables

### Campaign counts

{table(['Search','Proposals','Feasible'],[[k,f'{a:,}',f'{b:,}'] for k,a,b in t['campaign']]+[['Total','135,400','51,378']])}

### All 16 campaign exports

All sixteen files were replayed against the native CLI and matched the [verification archive](../../discoveries/archives/verified_selections.json) at production resolution. The archive supplies the independent level-7 scores. Some categories share a design. The subsequent level-8–10 failures of 02 qualify the earlier campaign ranking.

{table(['File','Family','Coupling','Conductor · band · support','Wh/kg','L7 Wh/kg','kWh','kg','Peak T','χ'],categories())}

### Headroom and mesh tests

{test_table('mesh')}

[Full mesh diagnostics and violation text](../../discoveries/headroom/mesh_checks.csv)

### Pitch comparisons

{test_table('pitch')}

[Full pitch evaluations](../../discoveries/headroom/variable_pitch/evaluations.csv)

### Independent supports

{test_table('support')}

The [support evaluations](../../discoveries/headroom/independent_supports/evaluations.csv) distinguish complete solutions from reconstructed-load comparisons. Pass includes the 15% current-margin floor. The 448-station g62 design failed the truss equilibrium check. Its residual was 2.40 × 10⁻⁵ against 10⁻⁶. Rejected scores remain visible for the audit.

### Beam-only spacing controls

{small('beam',[('Design','design'),('Level','level'),('Original stations','original_stations'),('Repriced stations','stations'),('Beam t','beam_kg',2,1000),('Bearing MPa','bearing_mpa',2)])}

### Hollow-strut sensitivities

These are estimates at unchanged loads. The radius cap is relative to the original solid strut. The end allowance is measured in diameters per end.

{small('tubes',[('Design','design'),('Level','level'),('Radius cap','radius_cap'),('Ends','end_diameters'),('Converted','converted'),('Original struts t','strut_kg',1,1000),('Saving t','saved_kg',1,1000),('Est. Wh/kg','estimated_wh_kg',3)])}

### Force-length and current sensitivities

{small('limits',[('Stations','stations'),('T GN·m','tension_force_length_j',2,1e9),('C GN·m','compression_force_length_j',2,1e9),('C/E','compression_over_energy',3),('Min struts t','min_struts_at_fixed_forces_kg',1,1000),('Max saving t','optimistic_saving_kg',1,1000),('Est. Wh/kg','wh_kg_at_min_struts',2),('Gap t','cut_needed_for_20_wh_kg',1,1000),('C/E ceiling','max_compression_over_energy_at_20',3)])}

{small('current',[('Stations','stations'),('Current factor at 15% margin','current_factor_at_15pct_margin',4),('At zero margin','current_factor_at_zero_margin',4),('At 100 MPa','current_factor_at_bearing_limit',4),('At target','current_factor_for_20',4),('Target margin %','margin_at_20',1,.01),('Bearing MPa','bearing_mpa_at_20',1),('Peak T','peak_t_at_20',2)])}

A negative compression ceiling means fixed masses and ideal ties alone exceed the budget. See the [full data ledger](cache/summary_data.json) for every screening row, solver result path, SHA-256 digest and original precision. [Study context](../../discoveries/headroom/optimality/campaign/README.md) · [Source model](../../docs/MODEL.md) · [Progress and assumptions](../../discoveries/headroom/progress/README.md)
"""
doc+=r"""
## How the images were made

* The [geometry builder](geometry.py) reads the closed SI centerlines from each ResultSet. A rotation-minimizing frame follows the transport and loop-closure convention in [em.rs](../../src/em.rs). Chamfered rectangular sections use the supplied build and height. UV distances follow perimeter and arc length. Axisymmetric sections use actual radii, pack centers, axes and installed shell thicknesses. Shell openings, beveled edges, normalized gallery sizes, cradles and lighting are display choices.
* Each full truss has one mesh per role. Endpoints come from the solver. Rectangular beam depth follows mass divided by density, width and span. The saved beam radius encloses its cross section. Circular links use their actual radii. The 2 mm display threshold removes 4.82 kg at 480 and 7.57 kg at 512, retaining over 99.999% of either assembly. The rendered counts are 480 beams, 7,512 ties and 12,926 struts for 480, and 512 beams, 10,706 ties and 15,731 struts for 512. All quoted mass totals include the filtered members.
* The face attributes stress_mpa, radius_m and length_m come from each member. The utilization attribute is absolute stress divided by the corresponding strength or strain limit. It excludes the independent buckling check. The derived is_primary flag identifies winding beams. The dimensions, stresses and masses remain in solver units after exhibit scaling. In Scene Properties → Custom Properties, set **Virial stress** from 0 to 1 and use Cycles rendered view to change materials. Cyan means tension and vermilion means compression. The muted winding is transparent in this view. See [scene audit](cache/scene_audit.json).
* The [field tracer](field.rs) calls the original FluxLab Mesh::new and Mesh::field_at directly, avoiding an HTTP server. The level-10 mesh uses four offset subfilaments per bundle, 560 segments each and a finite quadrature core. RK4 advances in both directions along the normalized field with a 0.105 m arc step. All 42 traces and 47,096 sampled positions and magnitudes are in [flux.json](cache/flux.json). The hero shows 18 traces, with selected outer lines shortened to avoid repeated loops. The per-vertex b_tesla attribute drives the cobalt-to-cyan ramp. The displayed lines sample part of the field. The winding peak comes from the solver's winding evaluation. Tube width, glow, bounded haze and the film's pulse are visual cues. The steady-state solve supplies no time-varying field.
* The [procedural library](shaders.py) provides directional carbon and aramid weave, brushed titanium, bronze strands, copper, silver tape, teal resin and slate. Cycles uses area lights, AgX Medium High Contrast, a thresholded Fog Glow compositor and subtle edge darkening. The assemblies are staged for display in a virtual test bay. The set and figure have no role in the mechanical calculation.
* Blender 5.2.2 LTS used the RTX 3050 Laptop GPU via OptiX. The production plates use 192 maximum adaptive samples at 0.012 and Open Image Denoise with color, albedo and normal. Plates 1–2 have 3840×2160 masters and additional [2560×1440 clean](renders/2560/raw/) and [annotated versions](renders/2560/annotated/). Plates 3–6 use 2560×1440. The 4K hero took 183 seconds, three seconds beyond the nominal 4K cutoff. The macro took 97 seconds. The preview pass used 960×540 and 32 maximum samples at 0.04.
* The [camera script](motion.py) renders an orbit with pulsing field lines, a guided cutaway shot, a continuous transition to stress colors and a staged eight-bar climb. The six saved scenes are editable still compositions. The script sets the camera and materials on each frame. The 528 Cycles source frames use 1920×1080, up to 96 samples, threshold 0.02, persistent data and Open Image Denoise. Chapters start at 0, 5, 11 and 17 seconds. [Pycairo](annotate_and_compile.py) draws titles and graphics with Lato and DejaVu Sans Mono and extends the closing card to 5.25 seconds, including 4.375 seconds at full opacity. FFmpeg encodes 612 frames at 24 fps in silent H.264 with libx264, CRF 18 and yuv420p.
* For the moving cutaway, the [carbon top panel](shaders.py) uses a satin coating and a continuous reflection direction. The woven pattern remains in the base color. This reduces shimmer where the camera sees the weave at a shallow angle. The separate 4K still and its editable scene retain their original materials.
* The [narration script](add_narration.py) copies all 612 compressed video frames without re-encoding them. The 28.5-second edition keeps the recorded speaking pace and varies frame timing to align the chapter changes with pauses in the [recording](audio/openrouter-audio-output.mp3). The 25.5-second edition retains the original 24 fps timing and adjusts the narration tempo by section while preserving pitch. Both include English AAC audio at 48 kHz.

## Pausing and resuming

Run these controls in a normal Linux terminal from the repository root. Status counts complete frames across all scenes. The pause command waits up to five minutes for the current frame to finish, then asks this directory’s headless film renderer to exit. If the wait expires, it interrupts the unfinished frame. Wait for confirmation before shutting down. The command preserves saved frames and leaves GUI sessions alone. Resume skips complete 1080p PNGs, renders the rest, encodes the film and checks it. Leave the terminal open while it runs.

~~~bash
python3 visualizations/blender/render_control.py status
python3 visualizations/blender/render_control.py pause
python3 visualizations/blender/render_control.py resume
~~~

## Reproduction

Run in a shell from the repository root. The six scenes are self-contained. To inspect the hero, use the following commands. Middle-drag orbits the scene. Numpad 0 returns to the camera.

~~~bash
cd visualizations/blender
export BLENDER="$HOME/.local/bin/blender"
"$BLENDER" scenes/01_hero_champion_480.blend
~~~

For a rebuild, use a shell in the same visualization directory. The scripts use system Python 3 with Pycairo, Blender's bundled NumPy, Rust, the existing release FluxLab library and CLI, FFmpeg, FFprobe and the fonts above. The cached ledger and field lines are sufficient to rebuild scenes without repeating the Rust step. The extractor validates the 16 config hashes, runs missing campaign evaluations and checks the seven saved results. If a generated target file is absent, [compressed snapshots](cache/solves/) supply the exact archived bytes. The experimental station counts are part of the saved study results. Importing the bare windings into the stock app would change the 480 and 512 layouts to 360 and 480 stations respectively.

~~~bash
cd visualizations/blender
export BLENDER="$HOME/.local/bin/blender"
python3 -B extract_data.py
python3 -B verify_numbers.py
bash preview.sh
python3 -B annotate_and_compile.py --proof
~~~

Review the previews and typography proofs in renders/preview and renders/proofs. To render and check the production set, continue in the same directory.

~~~bash
bash render.sh
"$BLENDER" --background --factory-startup --python-exit-code 1 --python audit_scenes.py
python3 -B annotate_and_compile.py
python3 -B add_narration.py
python3 -B write_summary.py
python3 -B verify_delivery.py
sha256sum -c SHA256SUMS.narration
~~~

For just the hero or selected film frames, use the following examples. The animation renderer skips existing complete frames. Move the previous frame directory aside before changing camera paths or shading for a fresh render. Use the animation argument to resume an interrupted batch.

~~~bash
"$BLENDER" -b --factory-startup --python-exit-code 1 --python build_scenes.py -- --mode final --plate 1 --uhd
"$BLENDER" -b --factory-startup --python-exit-code 1 --python build_scenes.py -- --mode preview --plate 2 --anim --frames 121 192 264
"$BLENDER" -b --factory-startup --python-exit-code 1 --python build_scenes.py -- --mode final --plate 2 --anim --frame-dir renders/qa/cutaway-check --frames 191 192 193
bash render.sh animation
python3 -B annotate_and_compile.py --stills
python3 -B annotate_and_compile.py --video
~~~

[Data extraction](extract_data.py) · [Independent checks](verify_numbers.py) · [Headless driver](build_scenes.py) · [Exhibit staging](exhibits.py) · [Scene audit](audit_scenes.py) · [Delivery checks](verify_delivery.py)
"""
(BASE/'SUMMARY.md').write_text(doc)

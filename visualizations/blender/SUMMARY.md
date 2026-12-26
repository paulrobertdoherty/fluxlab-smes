# FluxLab | Superconducting magnetic energy storage

**Keep both finalists.** At mesh level 10, the 480-station toroid stores **36.68 MWh at 17.73 Wh/kg**. The 512-station design gives up 0.13 Wh/kg and reduces peak bearing stress by **16.4 MPa**. It leads at level 7. For the next mechanical study, start with 512 stations and keep 480 as the control. Neither result establishes a practical installation or a global optimum.

[Narrated film](renders/fluxlab_showcase_narrated.mp4) · [Narrated film at 24 fps](renders/fluxlab_showcase_narrated_24fps.mp4) · [Silent film](renders/fluxlab_showcase.mp4)

[Executive poster](renders/fluxlab_executive_poster.png) · [Open the hero scene](scenes/01_hero_champion_480.blend) · [Full test tables](#test-tables) · [Reproduction](#reproduction)

**Model boundary.** Magnet assembly mass only. Auxiliary mass is zero. The calculations exclude the cryostat, refrigeration, shielding, leads, quench protection and power conversion. Stored magnetic energy in MWh divided by assembly mass gives specific energy after conversion to Wh and kg. Converter rating and ramp rate set discharge power in MW externally. These simulations give neither delivered energy nor an installed system rating.

## 1. What changed at full scale

![Three bronze winding packs, carbon ties and titanium struts with computed field lines, floor rings and a 1.80 m figure](renders/annotated/01_hero_champion_480.png)

[Clean render](renders/raw/01_hero_champion_480.png) · [Blender scene](scenes/01_hero_champion_480.blend)

The 480-station magnet fits a modeled 39.84 m envelope. Three series bundles each make ten poloidal revolutions and contain 1,000 electrical turns. The result uses Nb₃Sn at 4.2 K, carbon beams and ties, solid titanium struts and a 21.486 kA series current. No external-field constraint was imposed. The sampled maximum on a 35 m sphere is 228.9 mT for 480 and 231.4 mT for 512.

The [campaign](../../discoveries/REPORT.md) counted **135,400 proposals and 51,378 feasible results** across 62 native studies, four structured scans and four refinement categories. Repeated centers count once per study. Verification replays and bracketing do not add proposals. The later independent-support study is separate.

### The eight toroid milestones

| Dec. 2026 | Stage | Conductor | Level | Stations | Wh/kg | MWh | Mass t | Peak T |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 12-04 | First campaign | REBCO | — | — | 1.65 | 2.252 | 1,363.5 | 5.95 |
| 12-05 | Refined contour | NbTi | 7 | — | 6.50 | 14.959 | 2,302.0 | 10.97 |
| 12-11 | Reduced fill | NbTi | — | — | 9.39 | 10.808 | — | 9.33 |
| 12-11 | Matched capacity | Nb3Sn | 7 | 216 | 13.11 | 14.959 | 1,141.3 | 13.60 |
| 12-11 | Six turns | Nb3Sn | 10 | 216 | 13.82 | 36.674 | 2,652.8 | 13.60 |
| 12-11 | Ten turns | Nb3Sn | 10 | 360 | 17.26 | 36.679 | 2,125.6 | 14.76 |
| 12-11 | Three bundles | Nb3Sn | 10 | 480 | 17.73 | 36.679 | 2,069.2 | 15.34 |
| 12-11 | Four bundles | Nb3Sn | 10 | 512 | 17.60 | 36.677 | 2,084.4 | 14.74 |

The [milestone record](../../discoveries/headroom/progress/milestones.csv) orders selected results by date. The early 1.65 Wh/kg REBCO toroid differs from campaign 08, a Fourier curve that rounds to the same value. The [reduced-fill note](../../ENERGY_DENSITY_HEADROOM_ANALYSIS.txt) sets NbTi fill to 12.5% and current to 85%. Its 10.808 MWh entry is an estimate using unchanged inductance and the square of the current ratio. No assembly mass was recorded there. A dash indicates an unavailable value or an inapplicable measure.

At matched 14.959 MWh the [Nb₃Sn design](../../discoveries/headroom/README.md) fell from 2,302.0 to 1,141.3 t, **50.4% lighter**. The conductor, pack dimensions, current and fill changed together. FluxLab's measured REBCO table ends at 8 T. Its analytical Nb₃Sn cutoff is 26.1 T at 4.2 K. Those are model boundaries. Field and strain reduce the usable current before cutoff.

## 2. Reading the winding section

![Cutaway exposing the computed winding envelope and illustrative bronze cable, carbon beam, epoxy and titanium saddle](renders/annotated/02_cutaway_anatomy_macro.png)

[Clean render](renders/raw/02_cutaway_anatomy_macro.png) · [Blender scene](scenes/02_cutaway_anatomy_macro.blend)

A 60° azimuthal inspection window opens the first bundle. The front of the section shows equal-area cable groups, a recessed matrix and a carbon cover. The 1.38 × 0.68 m pack, 21.8% conductor fill and solver links constrain the drawing. The 512-station pack is 1.17 × 0.57 m with 17.7% fill. The [model](../../docs/MODEL.md) homogenizes conductor and matrix. The strand pattern, layers, casing, saddle, bolts and clevis details illustrate one possible arrangement. Their depiction supplies no verified joint design, clearance or extra mass. The cutaway isolates nearby members for visibility.

At level 10 the 480-station assembly includes 723.8 t of stabilized conductor and 458.2 t of matrix. FluxLab charges 1,500 kg/m³ for all nonconductor volume in the pack. The cooling channels, insulation, load transfer and quench behavior of a realizable pack remain open questions.

## 3. The mesh audit and the virial balance

![Bonded solenoid cut open to show the inner former, next to a tension and compression map for the toroid](renders/annotated/03_virial_stress_paradigm_shift.png)

[Clean render](renders/raw/03_virial_stress_paradigm_shift.png) · [Blender scene](scenes/03_virial_stress_paradigm_shift.blend)

Campaign 02 reached 10.471 Wh/kg on the production mesh. Changing radial resolution from one cell to two resolves inward forces that the coarse mesh missed. At level 10 the energy changes by just 0.054%, yet 663.8 MN acts inward and the 42.6 cm carbon former reaches **110.5 times** its external-pressure buckling limit. Levels 8–10 also fail critical current. Level 10 adds a material stress or interface shear violation. The two images use separate scale bars. The left-hand edge marks the former, not a predicted collapse shape.

| Level | Radial cells | Total cells | Stored kWh | Peak T | Inward MN | Buckling × | Current margin % |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 7 | 1 | 33 | 1,786.64 | 5.771 | 0.0 | 0.99 | 1.8 |
| 8 | 2 | 74 | 1,784.37 | 5.912 | 645.0 | 107.38 | -4.3 |
| 9 | 2 | 84 | 1,785.09 | 5.951 | 655.2 | 109.07 | -5.6 |
| 10 | 2 | 94 | 1,785.67 | 5.988 | 663.8 | 110.51 | -6.8 |

For an isolated magnet, the magnetic virial relation links the internal stress integral to stored energy. For the 480-station truss, the tensile and compressive force × length sums are **T = 187.26 GN·m** and **C = 47.70 GN·m**. Their difference is **V = 139.56 GJ**, compared with **E = 132.04 GJ**. The 5.69% residual and the independent 3.42% field-energy discrepancy are numerical checks. Neither establishes local strength.

At the 15.34 T peak, the magnetic pressure scale B²/(2μ₀) is 93.6 MPa. The solver obtains the 92.3 MPa bearing stress separately from concentrated force divided by contact area. Net force near zero on a complete bundle can hide high contact loads. Carbon ties are strain limited to 1,312 MPa, with density 1,570 kg/m³. Titanium struts use 552 MPa and 4,420 kg/m³. The ratio (4,420/552)/(1,570/1,312) is about **6.7** in mass per unit force × span, even before Euler buckling.

## 4. Architecture comparison

![Eight normalized displays with engraved physical diameters and campaign-specific materials](renders/annotated/04_architecture_zoo_gallery.png)

[Clean render](renders/raw/04_architecture_zoo_gallery.png) · [Blender scene](scenes/04_architecture_zoo_gallery.blend)

These models share a display diameter. Read the actual dimensions on the plinths. Campaign 04 weighs 995 kg within its 1,000 kg category. The shielded REBCO stack uses opposing currents at 15 K and reaches 0.0689 mT on the 3 m probe sphere. The helical torus achieves χ ≈ 0.0014 with only 0.0533 Wh/kg. Low self-compression alone does not select a lightweight magnet. The discrete toroid retains its bucking vault and sectioned diaphragms.

## 5. The support-spacing experiment

![Same-scale comparison of three bundles at 480 stations and four bundles at 512 stations](renders/annotated/05_480_vs_512_cochampions.png)

[Clean render](renders/raw/05_480_vs_512_cochampions.png) · [Blender scene](scenes/05_480_vs_512_cochampions.blend)

| Mesh 10 | 480 stations | 512 stations |
| --- | --- | --- |
| Study input | [g6](../../discoveries/headroom/independent_supports/study_480.json) | [g61](../../discoveries/headroom/independent_supports/study_512.json) |
| Bundles × stations per bundle | 3 × 160 | 4 × 128 |
| Specific energy at level 7 | 17.71 Wh/kg | 17.74 Wh/kg |
| Specific energy at level 10 | 17.73 Wh/kg | 17.60 Wh/kg |
| Peak winding field | 15.34 T | 14.74 T |
| Current margin | 22.6% | 20.5% |
| Bearing stress | 92.3 MPa | 75.9 MPa |
| Max screened bearing stress | 99.0 MPa | 81.7 MPa |
| Compression C/E | 0.361 | 0.431 |
| Beams / struts / ties | 480 / 12,932 / 8,671 | 512 / 15,742 / 12,671 |

The [pitch-only control](../../discoveries/headroom/variable_pitch/README.md) lowered peak winding field from 13.60 to 13.35 T. Compression struts gained 52.8 t. Specific energy dropped from 14.01 to 13.60 Wh/kg at level 7. The ten-turn design changed several variables together and saved 527.2 t compared with six turns at level 10. Moving from 216 to 360 stations saves about 194 t of winding beams on either winding when the loads are held fixed. A separate hollow-strut calculation suggests 41.8 t of savings on the earlier ten-turn layout with a radius cap of 1.25× and one solid diameter at each end. The scores here retain solid struts.

The [independent-support study](../../discoveries/headroom/independent_supports/README.md) separated support count from pitch. On the newer three-bundle winding, the 360-station load replay weighs 2,176.1 t and gives 16.86 Wh/kg. **Moving to 480 stations saves 106.8 t on that same winding.** Against the earlier ten-turn solution at 360 stations, the net saving is 56.4 t. Extra unmodeled connection mass of about 470 kg per added station would consume that advantage. The 512-station design saves 164.5 t of conductor relative to 480, but its additional structure takes the overall mass 15.2 t higher.

### Bearing stress screens in MPa

| Stations | Level 7 | Level 8 | Level 9 | Level 10 | Decision |
| --- | --- | --- | --- | --- | --- |
| 468 | 89.9 | 109.3 | 101.4 | 94.0 | Withhold |
| 480 | 88.0 | 80.8 | 99.0 | 92.3 | Retain |
| 512 | 77.4 | 71.1 | 81.7 | 75.9 | Retain |

The [screening file](../../discoveries/headroom/independent_supports/screening.csv) has 1,176 rows covering 894 layouts at level 7, 52 at each intermediate level and 178 at level 10. The initial screen passed 477 of 894. It used a 99.65 MPa cutoff and fill below 94.8% at 16% current margin. The factored bearing limit is 100 MPa. The earlier 468-station winding scored 17.93 Wh/kg on a level-10 load replay, but exceeded 100 MPa at levels 8 and 9. Those are approximate screens. The finalists have complete solves only at 7 and 10. The full calculations resize members at each mesh. Neither finalist represents a single fixed structure verified on all four levels.

## 6. The mass budget for 20 Wh/kg

![Eight milestones and four stacks whose heights encode the modeled component masses](renders/annotated/06_milestone_evolution_sculpture.png)

[Clean render](renders/raw/06_milestone_evolution_sculpture.png) · [Blender scene](scenes/06_milestone_evolution_sculpture.blend)

| Stations | MWh | Conductor t | Matrix t | Carbon beams t | Carbon ties t | Ti struts t | Mass t | Wh/kg |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 216 | 36.6738 | 612.4 | 723.2 | 486.9 | 235.3 | 595.0 | 2,652.8 | 13.82 |
| 360 | 36.6786 | 624.6 | 583.0 | 297.0 | 217.6 | 403.3 | 2,125.6 | 17.26 |
| 480 | 36.6785 | 723.8 | 458.2 | 234.0 | 224.1 | 429.2 | 2,069.2 | 17.73 |
| 512 | 36.6771 | 559.3 | 458.9 | 300.2 | 233.0 | 533.1 | 2,084.4 | 17.60 |

The four level-10 cases store approximately 36.68 MWh each. Totals use unrounded components. Comparing the 216- and 480-station rows gives **583.6 t** less assembly mass. The monoliths on the left use 0.5 display metres per Wh/kg. The right-hand stack uses one display metre per 300 t. The luminous plane applies to specific energy only.

At constant energy, dividing joules by 72,000 gives the allowed kilograms for 20 Wh/kg. For 480 stations, the budget is 1,833.9 t, leaving a **235.3 t** gap. For 512 the gap is **250.6 t**. The [fixed-force estimate](../../discoveries/headroom/progress/mass_limits.csv) sets the minimum strut mass to ρC/σ. Even eliminating all buckling overhead on the 480 design saves only 47.2 t, reaching 18.14 Wh/kg. The remaining gap is 188.1 t. Holding the winding, beams and V fixed and assuming ideal members, C/E would have to fall to at most 0.207 for 480 or 0.288 for 512.

Simply raising current fails the [fixed-geometry sensitivity](../../discoveries/headroom/progress/current_limits.csv). A 6.22% or 6.61% increase would drive modeled current margin to −9.0% or −6.1%, respectively. Some members already reach their factored limits. Next, integrate the distributed loads over each span, recheck one fixed structure across meshes and include joints and bracing. Vary contour shape to reduce compression at matched energy, then verify cable behavior under field, strain and temperature before taking credit for further savings.

## Test tables

### Campaign counts

| Search | Proposals | Feasible |
| --- | --- | --- |
| Native evolutionary trials | 130,216 | 48,829 |
| Material scan | 960 | 451 |
| Field scan | 384 | 160 |
| High-field scan | 1,008 | 577 |
| Matched transfers | 720 | 31 |
| Operating-point refinements | 576 | 360 |
| Packing refinements | 492 | 350 |
| Current trim | 276 | 169 |
| Joint low-fill refinements | 768 | 451 |
| Total | 135,400 | 51,378 |

### All 16 campaign exports

All sixteen files were replayed against the native CLI and matched the [verification archive](../../discoveries/archives/verified_selections.json) at production resolution. The archive supplies the independent level-7 scores. Some categories share a design. The subsequent level-8–10 failures of 02 qualify the earlier campaign ranking.

| File | Family | Coupling | Conductor · band · support | Wh/kg | L7 Wh/kg | kWh | kg | Peak T | χ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [01](../../discoveries/01_champion_overall_decoupled.json) | freeform | decoupled | nbti 4.2 K · carbon · carbon | 10.1035 | 10.1035 | 1,810.0388 | 179,149.0 | 5.767 | 0.3307 |
| [02](../../discoveries/02_champion_overall_bonded.json) | freeform | bonded | nbti 4.2 K · carbon · carbon | 10.4710 | 10.4710 | 1,786.6404 | 170,627.5 | 5.771 | 0.3299 |
| [03](../../discoveries/03_champion_compact_decoupled_1000kg.json) | freeform | decoupled | nbti 4.2 K · carbon · carbon | 6.8524 | 6.8524 | 6.8181 | 995.0 | 5.714 | 0.3314 |
| [04](../../discoveries/04_champion_compact_bonded_1000kg.json) | freeform | bonded | nbti 4.2 K · aramid · titanium | 7.1639 | 7.1639 | 7.1281 | 995.0 | 5.760 | 0.3336 |
| [05](../../discoveries/05_best_freeform.json) | freeform | bonded | nbti 4.2 K · carbon · carbon | 10.4710 | 10.4710 | 1,786.6404 | 170,627.5 | 5.771 | 0.3299 |
| [06](../../discoveries/06_best_contour_toroid.json) | contour toroid | decoupled | nbti 4.2 K · carbon · titanium | 6.4982 | 6.4982 | 14,958.5758 | 2,301,950.3 | 10.971 | 0.5384 |
| [07](../../discoveries/07_best_helical.json) | helical | decoupled | nbti 4.2 K · titanium · titanium | 0.0533 | 0.0533 | 0.0558 | 1,046.0 | 3.728 | 0.0014 |
| [08](../../discoveries/08_best_curve_3d.json) | curve 3d | decoupled | nb3sn 4.2 K · carbon · stainless | 1.6452 | 1.6452 | 6.7084 | 4,077.6 | 9.869 | 1.3963 |
| [09](../../discoveries/09_lowest_crushing_force_balanced.json) | helical | decoupled | nbti 4.2 K · titanium · titanium | 0.0533 | 0.0533 | 0.0558 | 1,046.0 | 3.728 | 0.0014 |
| [10](../../discoveries/10_best_low_stray_shielded.json) | freeform | decoupled | rebco 15.0 K · carbon · titanium | 1.0869 | 1.0869 | 0.0525 | 48.3 | 5.227 | 1.5266 |
| [11](../../discoveries/11_best_decoupled_500kg.json) | freeform | decoupled | nbti 4.2 K · carbon · carbon | 6.3309 | 6.3309 | 3.1496 | 497.5 | 5.715 | 0.3726 |
| [12](../../discoveries/12_best_bonded_500kg.json) | freeform | bonded | nbti 4.2 K · aramid · titanium | 6.5213 | 6.5213 | 3.2444 | 497.5 | 5.568 | 0.3764 |
| [13](../../discoveries/13_best_discrete_toroidal.json) | toroidal | bonded | nbti 4.2 K · carbon · titanium | 0.0365 | 0.0365 | 17.3141 | 473,733.6 | 4.667 | 12.0279 |
| [14](../../discoveries/14_mirrored_multicoil_niche.json) | freeform | bonded | nbti 4.2 K · titanium · carbon | 2.5485 | 2.5485 | 66.6877 | 26,167.7 | 3.535 | 0.3169 |
| [15](../../discoveries/15_high_field_nb3sn.json) | freeform | bonded | nb3sn 4.2 K · carbon · titanium | 3.3361 | 3.3361 | 31.9016 | 9,562.6 | 8.023 | 0.6982 |
| [16](../../discoveries/16_high_field_single_winding.json) | freeform | bonded | nbti 4.2 K · carbon · titanium | 6.3567 | 6.3567 | 614.7738 | 96,713.4 | 8.986 | 0.8477 |

### Headroom and mesh tests

| Design | Run | Level | Wh/kg | kWh | Mass t | Peak T | Margin % | Buckling × | Inward MN | Check |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nb3sn peak | fixed | 5 | 14.532 | 36,674.8 | 2,523.7 | 13.601 | 9.9 | 1.000 | — | Pass |
| nb3sn peak | production | 7 | 14.440 | 36,674.2 | 2,539.7 | 13.599 | 2.1 | 1.000 | — | Pass |
| nb3sn peak | fixed | 10 | 14.241 | 36,673.8 | 2,575.2 | 13.601 | 4.4 | 1.000 | — | Pass |
| nb3sn margin | production | 7 | 14.012 | 36,674.2 | 2,617.3 | 13.599 | 17.2 | 1.000 | — | Pass |
| nb3sn margin | fixed | 10 | 13.825 | 36,673.8 | 2,652.8 | 13.601 | 19.1 | 1.000 | — | Pass |
| nb3sn match 02 | production | 7 | 10.482 | 1,786.6 | 170.4 | 13.599 | 14.5 | 1.000 | — | Pass |
| nb3sn match 02 | fixed | 10 | 10.427 | 1,786.6 | 171.4 | 13.601 | 16.6 | 1.000 | — | Pass |
| nb3sn match 06 | production | 7 | 13.106 | 14,958.6 | 1,141.3 | 13.599 | 16.1 | 1.000 | — | Pass |
| nb3sn match 06 | fixed | 10 | 13.002 | 14,958.4 | 1,150.5 | 13.601 | 18.1 | 1.000 | — | Pass |
| nbti cold | production | 7 | 11.777 | 14,875.2 | 1,263.1 | 10.941 | 6.4 | 1.000 | — | Pass |
| nbti cold | fixed | 10 | 11.540 | 14,875.2 | 1,289.0 | 10.942 | 6.7 | 1.000 | — | Pass |
| original 02 | production | 7 | 10.471 | 1,786.6 | 170.6 | 5.771 | 1.8 | 0.986 | 0.0 | Pass |
| original 02 | fixed | 8 | 10.458 | 1,784.4 | 170.6 | 5.912 | -4.3 | 107.380 | 645.0 | Fail |
| original 02 | fixed | 9 | 10.462 | 1,785.1 | 170.6 | 5.951 | -5.6 | 109.068 | 655.2 | Fail |
| original 02 | fixed | 10 | 10.465 | 1,785.7 | 170.6 | 5.988 | -6.8 | 110.505 | 663.8 | Fail |
| 02 band 2mm | production | 7 | 10.883 | 1,786.6 | 164.2 | 5.771 | 1.8 | 0.986 | 0.0 | Pass |
| 02 band 2mm | fixed | 10 | 10.877 | 1,785.7 | 164.2 | 5.988 | -6.8 | 110.505 | 663.8 | Fail |

[Full mesh diagnostics and violation text](../../discoveries/headroom/mesh_checks.csv)

### Pitch comparisons

| Design | Run | Level | Wh/kg | kWh | Mass t | Peak T | Margin % | Bearing MPa | Check |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nb3sn margin | production | 7 | 14.012 | 36,674.2 | 2,617.3 | 13.599 | 17.2 | 98.7 | Pass |
| nb3sn margin | fixed | 10 | 13.825 | 36,673.8 | 2,652.8 | 13.601 | 19.1 | 96.6 | Pass |
| pitch only | fixed | 7 | 13.597 | 36,673.2 | 2,697.1 | 13.352 | 21.9 | 96.9 | Pass |
| three bundles | fixed | 7 | 14.281 | 36,676.5 | 2,568.1 | 14.886 | 16.8 | 93.5 | Pass |
| four bundles | fixed | 7 | 14.359 | 36,670.7 | 2,553.9 | 14.162 | 16.5 | 87.6 | Pass |
| ten turns | fixed | 7 | 17.304 | 36,680.7 | 2,119.8 | 14.758 | 16.8 | 92.2 | Pass |
| ten turns | fixed | 10 | 17.256 | 36,678.6 | 2,125.6 | 14.758 | 18.2 | 90.6 | Pass |

[Full pitch evaluations](../../discoveries/headroom/variable_pitch/evaluations.csv)

### Independent supports

| Design | Run | Level | Stations | Wh/kg | kWh | Mass t | Peak T | Margin % | Bearing MPa | Check |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| six turns | full | 7 | 216 | 14.012 | 36,674.2 | 2,617.3 | 13.599 | 17.2 | 98.7 | Pass |
| six turns | replayed loads | 7 | 360 | 15.956 | 36,674.2 | 2,298.5 | 13.599 | -23.8 | 123.1 | Fail |
| six turns | replayed loads | 7 | 216 | 14.011 | 36,674.2 | 2,617.6 | 13.599 | 17.2 | 98.7 | Pass |
| six turns | full | 10 | 216 | 13.825 | 36,673.8 | 2,652.8 | 13.601 | 19.1 | 96.6 | Pass |
| ten turns | full | 7 | 360 | 17.304 | 36,680.7 | 2,119.8 | 14.758 | 16.8 | 92.2 | Pass |
| ten turns | replayed loads | 7 | 360 | 17.306 | 36,680.7 | 2,119.5 | 14.758 | 16.8 | 92.2 | Pass |
| ten turns | replayed loads | 7 | 468 | 17.947 | 36,680.7 | 2,043.9 | 14.758 | 18.7 | 90.0 | Pass |
| ten turns | replayed loads | 7 | 216 | 14.512 | 36,680.7 | 2,527.7 | 14.758 | 13.5 | 95.8 | Fail |
| ten turns | full | 10 | 360 | 17.256 | 36,678.6 | 2,125.6 | 14.758 | 18.2 | 90.6 | Pass |
| ten turns | replayed loads | 10 | 468 | 17.933 | 36,678.6 | 2,045.3 | 14.758 | 15.1 | 94.0 | Pass |
| g61 | full | 10 | 512 | 17.596 | 36,677.1 | 2,084.4 | 14.738 | 20.5 | 75.9 | Pass |
| g61 | full | 7 | 512 | 17.738 | 36,679.5 | 2,067.8 | 14.738 | 19.6 | 77.4 | Pass |
| g62 | full | 7 | 448 | 17.345 | 36,674.4 | 2,114.4 | 14.337 | 25.0 | 84.6 | Fail |
| g6 | full | 10 | 480 | 17.726 | 36,678.5 | 2,069.2 | 15.338 | 22.6 | 92.3 | Pass |
| g6 | replayed loads | 10 | 360 | 16.856 | 36,678.5 | 2,176.1 | 15.338 | 27.0 | 86.3 | Pass |
| g6 | full | 7 | 480 | 17.707 | 36,680.4 | 2,071.6 | 15.337 | 25.9 | 88.0 | Pass |
| g6 | replayed loads | 7 | 360 | 16.970 | 36,680.4 | 2,161.5 | 15.337 | 25.9 | 87.9 | Pass |

The [support evaluations](../../discoveries/headroom/independent_supports/evaluations.csv) distinguish complete solutions from reconstructed-load comparisons. Pass includes the 15% current-margin floor. The 448-station g62 design failed the truss equilibrium check. Its residual was 2.40 × 10⁻⁵ against 10⁻⁶. Rejected scores remain visible for the audit.

### Beam-only spacing controls

| Design | Level | Original stations | Repriced stations | Beam t | Bearing MPa |
| --- | --- | --- | --- | --- | --- |
| nb3sn_margin | 7 | 216 | 216 | 486.34 | 98.65 |
| nb3sn_margin | 7 | 216 | 360 | 292.55 | 123.09 |
| nb3sn_margin | 10 | 216 | 216 | 486.85 | 96.65 |
| nb3sn_margin | 10 | 216 | 360 | 292.84 | 97.20 |
| ten_turns | 7 | 360 | 216 | 490.76 | 95.78 |
| ten_turns | 7 | 360 | 360 | 296.71 | 92.22 |
| ten_turns | 10 | 360 | 216 | 490.78 | 87.15 |
| ten_turns | 10 | 360 | 360 | 297.00 | 90.56 |

### Hollow-strut sensitivities

These are estimates at unchanged loads. The radius cap is relative to the original solid strut. The end allowance is measured in diameters per end.

| Design | Level | Radius cap | Ends | Converted | Original struts t | Saving t | Est. Wh/kg |
| --- | --- | --- | --- | --- | --- | --- | --- |
| nb3sn_margin | 7 | 1 | 1 | 0 | 561.5 | 0.0 | 14.012 |
| nb3sn_margin | 7 | 1.25 | 0 | 2771 | 561.5 | 108.0 | 14.615 |
| nb3sn_margin | 7 | 1.25 | 1 | 1482 | 561.5 | 79.2 | 14.449 |
| nb3sn_margin | 7 | 1.25 | 2 | 1473 | 561.5 | 54.3 | 14.309 |
| nb3sn_margin | 10 | 1 | 1 | 0 | 595.0 | 0.0 | 13.825 |
| nb3sn_margin | 10 | 1.25 | 0 | 3622 | 595.0 | 125.7 | 14.512 |
| nb3sn_margin | 10 | 1.25 | 1 | 2108 | 595.0 | 93.5 | 14.330 |
| nb3sn_margin | 10 | 1.25 | 2 | 2089 | 595.0 | 64.8 | 14.171 |
| pitch_only | 7 | 1 | 1 | 0 | 614.3 | 0.0 | 13.597 |
| pitch_only | 7 | 1.25 | 0 | 2715 | 614.3 | 108.2 | 14.166 |
| pitch_only | 7 | 1.25 | 1 | 1433 | 614.3 | 79.6 | 14.011 |
| pitch_only | 7 | 1.25 | 2 | 1428 | 614.3 | 54.7 | 13.879 |
| three_bundles | 7 | 1 | 1 | 0 | 756.8 | 0.0 | 14.281 |
| three_bundles | 7 | 1.25 | 0 | 2519 | 756.8 | 52.8 | 14.581 |
| three_bundles | 7 | 1.25 | 1 | 1243 | 756.8 | 39.1 | 14.502 |
| three_bundles | 7 | 1.25 | 2 | 1228 | 756.8 | 27.0 | 14.433 |
| four_bundles | 7 | 1 | 1 | 0 | 817.9 | 0.0 | 14.359 |
| four_bundles | 7 | 1.25 | 0 | 3335 | 817.9 | 94.9 | 14.913 |
| four_bundles | 7 | 1.25 | 1 | 1667 | 817.9 | 69.9 | 14.763 |
| four_bundles | 7 | 1.25 | 2 | 1648 | 817.9 | 47.9 | 14.634 |
| ten_turns | 7 | 1 | 1 | 0 | 397.1 | 0.0 | 17.304 |
| ten_turns | 7 | 1.25 | 0 | 5244 | 397.1 | 46.8 | 17.694 |
| ten_turns | 7 | 1.25 | 1 | 3196 | 397.1 | 34.5 | 17.589 |
| ten_turns | 7 | 1.25 | 2 | 3174 | 397.1 | 23.7 | 17.499 |
| ten_turns | 10 | 1 | 1 | 0 | 403.3 | 0.0 | 17.256 |
| ten_turns | 10 | 1.25 | 0 | 6972 | 403.3 | 56.3 | 17.725 |
| ten_turns | 10 | 1.25 | 1 | 4505 | 403.3 | 41.8 | 17.602 |
| ten_turns | 10 | 1.25 | 2 | 4440 | 403.3 | 28.9 | 17.494 |

### Force-length and current sensitivities

| Stations | T GN·m | C GN·m | C/E | Min struts t | Max saving t | Est. Wh/kg | Gap t | C/E ceiling |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 216 | 196.65 | 56.38 | 0.427 | 451.5 | 143.6 | 14.62 | 819.1 | -0.129 |
| 360 | 181.85 | 42.41 | 0.321 | 339.5 | 63.8 | 17.79 | 291.7 | 0.134 |
| 480 | 187.26 | 47.70 | 0.361 | 382.0 | 47.2 | 18.14 | 235.3 | 0.207 |
| 512 | 194.69 | 56.85 | 0.431 | 455.2 | 77.9 | 18.28 | 250.6 | 0.288 |

| Stations | Current factor at 15% margin | At zero margin | At 100 MPa | At target | Target margin % | Bearing MPa | Peak T |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 216 | 1.0096 | 1.0398 | 1.0172 | 1.2028 | -271.8 | 139.8 | 16.36 |
| 360 | 1.0078 | 1.0393 | 1.0509 | 1.0766 | -23.0 | 105.0 | 15.89 |
| 480 | 1.0179 | 1.0474 | 1.0410 | 1.0622 | -9.0 | 104.1 | 16.29 |
| 512 | 1.0157 | 1.0529 | 1.1480 | 1.0661 | -6.1 | 86.2 | 15.71 |

A negative compression ceiling means fixed masses and ideal ties alone exceed the budget. See the [full data ledger](cache/summary_data.json) for every screening row, solver result path, SHA-256 digest and original precision. [Study context](../../discoveries/headroom/optimality/campaign/README.md) · [Source model](../../docs/MODEL.md) · [Progress and assumptions](../../discoveries/headroom/progress/README.md)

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

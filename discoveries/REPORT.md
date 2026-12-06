# Fluxlab SMES discovery campaign

Completed campaign. The journals contain **130,216** evolutionary trials and **48,829** verified feasible results. 62 of the 62 started native studies have completed their budgets. The four structured scans add 3,072 cases. Current bracketing, verification replays and MCP pilots are excluded from these counts. Rankings below use all scored designs through the last complete generation read from each journal. They are best observed within the searched envelopes.

| Search or scan | Proposals | Feasible |
|---|---:|---:|
| Native evolutionary trials | 130,216 | 48,829 |
| Material scan | 960 | 451 |
| Field scan | 384 | 160 |
| High-field scan | 1,008 | 577 |
| Matched transfers | 720 | 31 |
| Operating-point refinements | 576 | 360 |
| Packing refinements | 492 | 350 |
| Current trim | 276 | 169 |
| Joint low-fill refinements | 768 | 451 |
| **Total** | **135,400** | **51,378** |

The table counts each proposal once per study, including repeated centers. Native trials and the scans use production adaptive acceptance. A proposal in the last four rows counts as feasible when current bracketing finds an operating point passing both meshes.

The decoupled leader stores **1,810.039 kWh at 10.104 Wh/kg**. The bonded leader reaches **10.471 Wh/kg**. These densities use the solver’s magnet assembly mass. All studies use zero added auxiliary mass. Cryogenic plant, power conversion and site infrastructure would require separate mass estimates.

The project import (`dae4d73`) and FluxLab 0.2.0 update (`e5fcf61`) precede Neon’s handoff (`add96bb`). The handoff report covered 47,848 trials, while the restart bundle contains 56,816. This reconstruction resumes those saved generations. The journals record 73,400 additional native trials. [Published handoff](https://github.com/paulrobertdoherty/fluxlab-smes/blob/add96bb/discoveries/REPORT.md)

## Verified configurations

| Config | Family | Coupling | Conductor · band · support | Wh/kg | Structural Wh/kg | kWh | kg | Peak T | χ | Virial K | Closest constraint |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| [01_champion_overall_decoupled.json](01_champion_overall_decoupled.json) | freeform | decoupled | nbti 4.2 K · carbon · carbon | 10.104 | 14.114 | 1,810 | 179,149 | 5.767 | 0.3307 | 0.04393 | former_buckling (100.0%) |
| [02_champion_overall_bonded.json](02_champion_overall_bonded.json) | freeform | bonded | nbti 4.2 K · carbon · carbon | 10.471 | 14.718 | 1,786.6 | 170,628 | 5.771 | 0.3299 | 0.04581 | compression (100.0%) |
| [03_champion_compact_decoupled_1000kg.json](03_champion_compact_decoupled_1000kg.json) | freeform | decoupled | nbti 4.2 K · carbon · carbon | 6.8524 | 13.772 | 6.8181 | 995 | 5.714 | 0.3314 | 0.04286 | critical_current (100.0%) |
| [04_champion_compact_bonded_1000kg.json](04_champion_compact_bonded_1000kg.json) | freeform | bonded | nbti 4.2 K · aramid · titanium | 7.1639 | 16.481 | 7.1281 | 995 | 5.76 | 0.3336 | 0.09004 | critical_current (100.0%) |
| [05_best_freeform.json](05_best_freeform.json) | freeform | bonded | nbti 4.2 K · carbon · carbon | 10.471 | 14.718 | 1,786.6 | 170,628 | 5.771 | 0.3299 | 0.04581 | compression (100.0%) |
| [06_best_contour_toroid.json](06_best_contour_toroid.json) | contour_toroid | decoupled | nbti 4.2 K · carbon · titanium | 6.4982 | 22.3 | 14,959 | 2.30195e+06 | 10.97 | 0.5384 | 0.0694 | former_buckling (100.0%) |
| [07_best_helical.json](07_best_helical.json) | helical | decoupled | nbti 4.2 K · titanium · titanium | 0.053317 | 0.054802 | 0.05577 | 1,046.01 | 3.728 | 0.001412 | 0.00158 | former_buckling (96.4%) |
| [08_best_curve_3d.json](08_best_curve_3d.json) | curve_3d | decoupled | nb3sn 4.2 K · carbon · stainless | 1.6452 | 2.3334 | 6.7084 | 4,077.64 | 9.869 | 1.396 | 0.007262 | former_buckling (100.0%) |
| [09_lowest_crushing_force_balanced.json](09_lowest_crushing_force_balanced.json) | helical | decoupled | nbti 4.2 K · titanium · titanium | 0.053317 | 0.054802 | 0.05577 | 1,046.01 | 3.728 | 0.001412 | 0.00158 | former_buckling (96.4%) |
| [10_best_low_stray_shielded.json](10_best_low_stray_shielded.json) | freeform | decoupled | rebco 15.0 K · carbon · titanium | 1.0869 | 1.7596 | 0.052451 | 48.2559 | 5.227 | 1.527 | 0.005476 | structural_stress (92.1%) |
| [11_best_decoupled_500kg.json](11_best_decoupled_500kg.json) | freeform | decoupled | nbti 4.2 K · carbon · carbon | 6.3309 | 14.662 | 3.1496 | 497.5 | 5.715 | 0.3726 | 0.04563 | critical_current (100.0%) |
| [12_best_bonded_500kg.json](12_best_bonded_500kg.json) | freeform | bonded | nbti 4.2 K · aramid · titanium | 6.5213 | 16.807 | 3.2444 | 497.5 | 5.568 | 0.3764 | 0.09182 | critical_current (100.0%) |
| [13_best_discrete_toroidal.json](13_best_discrete_toroidal.json) | toroidal | bonded | nbti 4.2 K · carbon · titanium | 0.036548 | 0.036727 | 17.314 | 473,734 | 4.667 | 12.03 | 0.0001143 | structural_stress (99.9%) |
| [14_mirrored_multicoil_niche.json](14_mirrored_multicoil_niche.json) | freeform | bonded | nbti 4.2 K · titanium · carbon | 2.5485 | 3.6692 | 66.688 | 26,167.7 | 3.535 | 0.3169 | 0.1058 | former_buckling (93.6%) |
| [15_high_field_nb3sn.json](15_high_field_nb3sn.json) | freeform | bonded | nb3sn 4.2 K · carbon · titanium | 3.3361 | 9.062 | 31.902 | 9,562.62 | 8.023 | 0.6982 | 0.0282 | structural_stress (99.1%) |
| [16_high_field_single_winding.json](16_high_field_single_winding.json) | freeform | bonded | nbti 4.2 K · carbon · titanium | 6.3567 | 10.787 | 614.77 | 96,713.4 | 8.986 | 0.8477 | 0.03357 | former_buckling (97.4%) |

K divides structural Wh/kg by the selected reinforcement’s safety-adjusted specific tensile strength. χ is the compressive virial divided in magnitude by stored energy. Force-balanced eligibility uses χ ≤ 0.05, then ranks by assembly Wh/kg. Shielded eligibility requires opposing axial currents and ≤ 0.1 mT sampled on a 3 m sphere. Matching study and trial IDs identify designs that win several categories. The 500 kg and 1,000 kg files enforce their category mass limit on import.

All listed files passed MCP `evaluate_config` with auto-sizing off, supported mechanics, an empty solver violation list and a raw violation score of at most 2e-15. Truss sizing at its allowable can contribute machine-roundoff terms to this scalar. The selection filter caps it at 1e−12. The largest virial residual is 11.93% (limit 12%). The largest independent field-energy residual is 6.82% (limit 10%). File hashes and complete diagnostic breakdowns accompany the selections. [Verification records](archives/verified_selections.json)

The production MCP result supplies the ranked Wh/kg. Every selected operating point also passes at level 7 with identical installed dimensions and current. The campaign applies the solver’s 8% convergence checks for field and energy when the adaptive evaluator stops at level 5. Archive counts use native adaptive acceptance.

Across 16 exported files, the largest absolute energy shift was 0.00% and the largest peak-field shift was 0.00%. At level 7 the maximum virial residual was 11.93% and the maximum field-energy residual was 6.82%. Every fixed-mesh evaluation returned an empty violation list.

Config 14 is a mirrored freeform stack with 4 physical coils. Its zero-based crushing and coil-count bin is (1, 1). It is the densest verified mirrored stack with at least three coils in a populated MAP-Elites cell unrepresented by the other numbered designs. The search included all native journals and their refinements. [Winning study](archives/bonded_utility_map_elites.json)

## Materials and controlled comparisons

The primary scan holds winding build at 0.12R, height at 0.25R, turns at 1,000 and support grade at titanium. Each pair was auto-sized at four ampere-turn loadings per metre of radius, across both coupling regimes. 451 of 960 cases passed. The second scan used carbon bands and supports and varied build, axial aspect ratio and drive. 160 of 384 passed. Both archives include rejection causes and constraint diagnostics. [Material scan](archives/material_scan.json) · [Field scan](archives/field_scan.json)

| Catalog grade | Tensile kJ/kg | Strain limit | Young’s GPa | Compressive MPa | Electrical model |
|---|---:|---:|---:|---:|---|
| nbti | 53.42 | 0.50% | 105 | 370 | Jₑ₀ 3 GA/m², Bc₂(0) 14.5 T, B₀ 4 T |
| nb3sn | 25.29 | 0.25% | 100 | 185 | Jₑ₀ 2 GA/m², Bc₂(0) 27.6 T, B₀ 5 T |
| rebco | 63.58 | 0.40% | 140 | 170 | measured Jₑ grid, 0–8 T, 15–80 K, angular interpolation |
| mgb2 | 38.89 | 0.25% | 95 | 220 | Jₑ₀ 0.29 GA/m², Bc₂(0) 15 T, B₀ 1 T |
| stainless | 30.00 | 0.30% | 200 | 240 | structural grade |
| steel | 91.88 | 0.40% | 196 | 724 | structural grade |
| titanium | 187.33 | 0.50% | 107 | 828 | structural grade |
| carbon | 1735.03 | 0.80% | 164 | 1.69e+03 | structural grade |
| aramid | 988.41 | 0.80% | 69 | 180 | structural grade |
| uhmwpe | 824.74 | 1.00% | 34.3 | 12 | structural grade |

REBCO was evaluated at 15 K and 20 K in the primary scan. The solver returns zero critical current above its measured 8 T endpoint. Nb₃Sn’s analytic critical-field cutoff at 4.2 K is about 26 T. Its current allowance also falls with field and strain. The highest accepted peak in the first two scans was 7.550 T. Broader winding builds in the high-field extension exceeded 8 T. Material-grade fits, operating temperatures and measured angular factors are in the catalog snapshot. [Material catalog](studies/material_catalog.json)

The high-field scan tested 1,008 combinations at 1 m and 3 m radius, with radial builds of 0.10–0.50R, heights of 0.5–2R and drive up to 14 MA-turn/m. The winding used a carbon band and titanium support. Both NbTi and Nb₃Sn operated above the measured REBCO 8 T cutoff in this scan. The following figures use adaptive native verification. Numbered finalists also receive a fixed level-7 check. [High-field scan](archives/high_field_scan.json)

| Conductor | Accepted | Above 8 T | Highest accepted T | Wh/kg there | Scan row |
|---|---:|---:|---:|---:|---:|
| nbti | 188 | 16 | 10.307 | 4.086 | 388 |
| nb3sn | 156 | 4 | 8.099 | 2.498 | 381 |
| rebco | 124 | 0 | 6.095 | 1.560 | 166 |
| mgb2 | 109 | 0 | 7.297 | 1.531 | 467 |

Best verified primary-scan Wh/kg by conductor and winding radius. A dash means all tested reinforcement and loading choices failed at that point.

| R (m) | Coupling | NbTi | Nb₃Sn | REBCO 15 K | REBCO 20 K | MgB₂ |
|---:|---|---:|---:|---:|---:|---:|
| 0.2 | bonded | 0.829 | 0.802 | 0.793 | 0.793 | — |
| 0.2 | decoupled | 0.821 | 0.794 | 0.785 | 0.785 | — |
| 0.5 | bonded | 0.838 | 0.810 | 0.801 | 0.801 | 0.159 |
| 0.5 | decoupled | 0.829 | 0.802 | 0.793 | 0.793 | 0.159 |
| 1.5 | bonded | 2.822 | 0.812 | 0.803 | 0.803 | 0.160 |
| 1.5 | decoupled | 2.717 | 0.803 | 0.794 | 0.794 | 0.159 |
| 5 | bonded | 2.904 | 0.807 | 0.798 | 0.798 | 0.893 |
| 5 | decoupled | 2.795 | 0.798 | 0.790 | 0.790 | 0.882 |

**Coupling.** With the same 5 m NbTi winding, carbon band and titanium support, re-sizing for each coupling gave 2.795 Wh/kg decoupled and 2.904 bonded. Former buckling constrained both. In this load case the bonded winding shared hoop load. The independent optimized track winners also differ in winding dimensions or materials, so their gap combines those effects. [Matched pair](archives/coupling_control.json)

**Scale and material.** At fixed winding proportions and ampere-turns/R, increasing R from 0.5 to 5 m changed the decoupled NbTi/carbon result from 0.829 to 0.825 Wh/kg. Switching only the 5 m band to steel, with fresh auto-sizing, gave 0.720 Wh/kg. A scale increase can also permit a higher loading at a feasible current density, as the 7.55 T primary-scan case demonstrates.

**Winding shape.** At R = 2 m, build/R = 0.04 and 4 MA-turn/m, increasing height/R from 0.40 to 0.85 moved χ from 0.979 to 0.482 and density from 4.642 to 2.266 Wh/kg. This matched bonded nbti/carbon pair holds materials and drive fixed. Changing height changes conductor mass and peak field as well as the force distribution.

The decoupled leader uses 11.5% conductor by assembly mass. Its structural density reaches 4.4% of its 321.30 Wh/kg reinforcement reference. Its assembly reaches 3.1%. The closest modeled limit is former buckling.

The bonded leader uses 11.3% conductor by assembly mass. Its structural density reaches 4.6% of its 321.30 Wh/kg reinforcement reference. Its assembly reaches 3.3%. The closest modeled limit is compression.

The opposing-current design delivers 1.087 Wh/kg at 0.0689 mT on the 3 m probe sphere. The highest density at χ ≤ 0.05 is 0.0533 Wh/kg at χ = 0.0014. The field at other probe radii is geometry dependent.

## Refinement history

Each entry is the best feasible assembly Wh/kg in a 700-trial round. Each subsequent round starts from the preceding winner. The last column measures the marginal gain from reopening band and support material choices with explicit wall sizing.

| Density series | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 | Final step |
|---|---:|---:|---:|---:|---:|---:|
| bonded compact | 5.721 | 6.442 | 6.662 | 6.686 | 6.716 | +0.44% |
| bonded utility | 6.329 | 6.791 | 6.916 | 6.954 | 6.954 | +0.00% |
| decoupled compact | 5.188 | 5.545 | 5.832 | 5.832 | 5.832 | +0.00% |
| decoupled utility | 6.189 | 6.249 | 6.647 | 6.647 | 6.647 | +0.00% |

## Change from Neon’s handoff

| Category | Handoff Wh/kg | Completed Wh/kg | Change | Winning study |
|---|---:|---:|---:|---|
| 01_champion_overall_decoupled | 6.6473 | 10.1035 | +52.00% | `low_fill_decoupled` |
| 02_champion_overall_bonded | 6.9539 | 10.4710 | +50.58% | `low_fill_bonded` |
| 03_champion_compact_decoupled_1000kg | 5.8317 | 6.8524 | +17.50% | `packing_decoupled_1000` |
| 04_champion_compact_bonded_1000kg | 6.7157 | 7.1639 | +6.67% | `packing_bonded_1000` |
| 05_best_freeform | 6.9539 | 10.4710 | +50.58% | `low_fill_bonded` |
| 06_best_contour_toroid | 1.6519 | 6.4982 | +293.38% | `utility_refine_contour_toroid_r2` |
| 07_best_helical | 0.0151 | 0.0533 | +252.44% | `helical_balance` |
| 08_best_curve_3d | 1.0994 | 1.6452 | +49.64% | `installed_drive_curve_3d_r2` |
| 09_lowest_crushing_force_balanced | 0.0151 | 0.0533 | +252.44% | `helical_balance` |
| 10_best_low_stray_shielded | 0.9195 | 1.0869 | +18.20% | `shield_trim` |
| 11_best_decoupled_500kg | 5.4247 | 6.3309 | +16.71% | `packing_decoupled_500` |
| 12_best_bonded_500kg | 6.3620 | 6.5213 | +2.50% | `packing_bonded_500` |
| 13_best_discrete_toroidal | 0.0020 | 0.0365 | +1692.93% | `installed_drive_toroidal_r2` |

## Transfer and operating-point refinements

31 of 720 matched transfers passed. Four archived single windings were scaled to utility size or toward 96% of each mass cap. The transfer scan changed coupling, conductor, support and drive. The next six CMA-ES studies varied dimensions and current around the strongest feasible transfers. [Matched transfers](archives/transfer_scan.json)

The four utility tournaments and MAP-Elites runs admitted 2,633 of 20,000 native trials. Their family archives represented contour_toroid, curve_3d, freeform, toroidal. The architecture follow-ups used common-mesh screening across the four journals to select starting points for Fourier contours, space curves, discrete toroids and mirrored multicoil windings.

Each cell below shows the best level-7-checked Wh/kg of that round. Operating rounds bracketed current at fixed installed wall dimensions. Packing rounds tested the opposite coupling’s parent geometry and varied the fraction of winding pack occupied by conductor. Compact proposals were scaled toward 99.5% of the mass cap.

| Class | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 | Final fill |
|---|---:|---:|---:|---:|---:|---:|
| [operating_bonded_1000](archives/operating_bonded_1000.json) | 7.1622 | 7.1634 | 7.1634 | 7.1634 | 7.1634 | 72.0% |
| [operating_bonded_500](archives/operating_bonded_500.json) | 6.5176 | 6.5208 | 6.5208 | 6.5208 | 6.5213 | 72.0% |
| [operating_bonded_utility](archives/operating_bonded_utility.json) | 6.9675 | 6.9678 | 6.9678 | 6.9678 | 6.9678 | 72.0% |
| [operating_decoupled_1000](archives/operating_decoupled_1000.json) | 6.6603 | 6.6603 | 6.6603 | 6.6871 | 6.6871 | 72.0% |
| [operating_decoupled_500](archives/operating_decoupled_500.json) | 6.3309 | 6.3309 | 6.3309 | 6.3309 | 6.3309 | 72.0% |
| [operating_decoupled_utility](archives/operating_decoupled_utility.json) | 6.7031 | 6.7031 | 6.7031 | 6.7331 | 6.7331 | 72.0% |
| [packing_bonded_1000](archives/packing_bonded_1000.json) | 7.1634 | 7.1639 | 7.1639 | 7.1639 | 7.1639 | 72.0% |
| [packing_bonded_500](archives/packing_bonded_500.json) | 6.5213 | 6.5213 | 6.5213 | 6.5213 | 6.5213 | 72.0% |
| [packing_bonded_utility](archives/packing_bonded_utility.json) | 9.7677 | 9.9812 | 10.0779 | 10.1320 | 10.1809 | 11.7% |
| [packing_decoupled_1000](archives/packing_decoupled_1000.json) | 6.6871 | 6.7427 | 6.8420 | 6.8420 | 6.8524 | 64.6% |
| [packing_decoupled_500](archives/packing_decoupled_500.json) | 6.3309 | 6.3309 | 6.3309 | 6.3309 | 6.3309 | 72.0% |
| [packing_decoupled_utility](archives/packing_decoupled_utility.json) | 9.7677 | 9.9812 | 9.9812 | 9.9812 | 10.0286 | 11.7% |

At 10 m winding radius, four final rounds jointly varied fill, winding height, radial build, band and former thickness, with 96 proposed geometries per round and track. Rebracketing current at fixed mesh gave these round leaders in Wh/kg. [bonded](archives/low_fill_bonded.json) 10.3668, 10.3668, 10.3668, 10.4710. [decoupled](archives/low_fill_decoupled.json) 10.0463, 10.0463, 10.0895, 10.1035.

The densest native proposals from both 10,000-trial utility packing searches exceeded the former buckling limit on the fixed mesh. The decoupled proposal also exceeded stress and strain limits. Six follow-up rounds adjusted current against the fixed-mesh constraints while varying fill, winding dimensions and wall thickness. The table gives accepted assembly Wh/kg at each round.

| Utility current trim | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 | Round 6 |
|---|---:|---:|---:|---:|---:|---:|
| [bonded](archives/current_trim_bonded.json) | 10.1809 | 10.2656 | 10.3144 | 10.3422 | 10.3580 | 10.3668 |
| [decoupled](archives/current_trim_decoupled.json) | 10.0286 | 10.0286 | 10.0286 | 10.0286 | 10.0286 | 10.0316 |

At fixed drive and winding dimensions, changing conductor fill from 72% to 15% changed magnet mass from 213,591 to 147,233 kg at 1,438.1 kWh. Current margin moved from 84.0% to 23.3%. The utility leaders have 10.7% bonded and 11.2% decoupled fill. These are homogenized pack fractions. Cooling, local load transfer and quench protection would require engineering validation. [Fixed-winding control](archives/packing_decoupled_utility.json)

The best Fourier contour stores 14.959 MWh at 6.4982 Wh/kg, with 10.971 T peak field. Its closest constraint is former_buckling. [Winning study](archives/utility_refine_contour_toroid_r2.json)

The highest verified density above 8 T is 6.4982 Wh/kg at 10.971 T. Restricting the conductor to Nb₃Sn gives 3.3361 Wh/kg at 8.023 T. Both checks use the nominal installed current on the production and level-7 meshes. [Overall high-field winner](06_best_contour_toroid.json)

The highest-density single winding above 8 T stores 614.77 kWh at 6.3567 Wh/kg and 8.986 T. [Single-winding design](16_high_field_single_winding.json)

The following searches used saved parent operating points. The final column uses native adaptive verification and the numbered designs also require the independent fixed-mesh check.

| Follow-up | Starting study or seed | Accepted / trials | Best retained Wh/kg |
|---|---|---:|---:|
| [high_field_refine_nb3sn](archives/high_field_refine_nb3sn.json) | high_field_bonded_nb3sn_above8t.json | 1,101 / 1,600 | 3.4480 |
| [high_field_refine_nbti](archives/high_field_refine_nbti.json) | high_field_bonded_above8t.json | 1,040 / 1,600 | 6.7380 |
| [installed_drive_curve_3d_r1](archives/installed_drive_curve_3d_r1.json) | decoupled_utility_map_elites trial 1299 | 29 / 32 | 1.6009 |
| [installed_drive_curve_3d_r2](archives/installed_drive_curve_3d_r2.json) | installed_drive_curve_3d_r1 trial 29 | 28 / 32 | 1.6452 |
| [installed_drive_mirror_r1](archives/installed_drive_mirror_r1.json) | bonded_utility_map_elites trial 3525 | 1 / 320 | 2.6772 |
| [installed_drive_mirror_r2](archives/installed_drive_mirror_r2.json) | bonded_utility_map_elites trial 3525 | 1 / 320 | 2.6772 |
| [installed_drive_toroidal_r1](archives/installed_drive_toroidal_r1.json) | bonded_utility_tournament trial 3876 | 175 / 320 | 0.0358 |
| [installed_drive_toroidal_r2](archives/installed_drive_toroidal_r2.json) | installed_drive_toroidal_r1 trial 264 | 174 / 320 | 0.0365 |
| [polish_contour_toroid](archives/polish_contour_toroid.json) | bonded_utility_map_elites trial 263 | 1 / 10,000 | 1.6519 |
| [polish_curve_3d](archives/polish_curve_3d.json) | decoupled_utility_map_elites trial 9 | 1 / 10,000 | 1.0994 |
| [utility_refine_contour_toroid_r1](archives/utility_refine_contour_toroid_r1.json) | decoupled_utility_map_elites trial 4993 | 22 / 24 | 6.4360 |
| [utility_refine_contour_toroid_r2](archives/utility_refine_contour_toroid_r2.json) | utility_refine_contour_toroid_r1 trial 21 | 19 / 24 | 6.4982 |
| [utility_refine_curve_3d_r1](archives/utility_refine_curve_3d_r1.json) | decoupled_utility_map_elites trial 1299 | 24 / 24 | 0.0297 |
| [utility_refine_curve_3d_r2](archives/utility_refine_curve_3d_r2.json) | decoupled_utility_map_elites trial 1299 | 24 / 24 | 0.0272 |
| [utility_refine_mirror_r1](archives/utility_refine_mirror_r1.json) | bonded_utility_map_elites trial 3525 | 0 / 320 | — |
| [utility_refine_mirror_r2](archives/utility_refine_mirror_r2.json) | bonded_utility_map_elites trial 3525 | 0 / 320 | — |
| [utility_refine_toroidal_r1](archives/utility_refine_toroidal_r1.json) | bonded_utility_tournament trial 3876 | 271 / 320 | 0.0026 |
| [utility_refine_toroidal_r2](archives/utility_refine_toroidal_r2.json) | bonded_utility_tournament trial 3876 | 289 / 320 | 0.0022 |

The first mirrored-stack refinements rejected all 640 proposals because their per-coil currents lay outside a bound centered on the global current. In the independently driven curve and toroid, the same global bound clipped the operating currents. Two additional rounds per family retained the installed walls and varied each coil’s own current about its verified parent value. The original and corrected input bounds, seeds and full trial reports are retained. [Mirrored input](studies/installed_drive_mirror_r1.json) · [Original rejections](archives/utility_refine_mirror_r1.json)

## Studies and reproduction

| Native study | Seed | Checkpointed / budget | Verified |
|---|---:|---:|---:|
| [bonded_compact_map_elites](studies/bonded_compact_map_elites.json) | 61101 | 5,000 / 5,000 | 671 |
| [bonded_compact_tournament](studies/bonded_compact_tournament.json) | 61001 | 5,000 / 5,000 | 515 |
| [bonded_utility_map_elites](studies/bonded_utility_map_elites.json) | 61102 | 5,000 / 5,000 | 768 |
| [bonded_utility_tournament](studies/bonded_utility_tournament.json) | 61002 | 5,000 / 5,000 | 612 |
| [contour_symmetric](studies/contour_symmetric.json) | 64004 | 240 / 240 | 181 |
| [curve_symmetry_mirrored](studies/curve_symmetry_mirrored.json) | 65002 | 128 / 128 | 13 |
| [curve_symmetry_rotational](studies/curve_symmetry_rotational.json) | 65001 | 128 / 128 | 15 |
| [decoupled_compact_map_elites](studies/decoupled_compact_map_elites.json) | 61101 | 5,000 / 5,000 | 621 |
| [decoupled_compact_tournament](studies/decoupled_compact_tournament.json) | 61001 | 5,000 / 5,000 | 610 |
| [decoupled_utility_map_elites](studies/decoupled_utility_map_elites.json) | 61102 | 5,000 / 5,000 | 763 |
| [decoupled_utility_tournament](studies/decoupled_utility_tournament.json) | 61002 | 5,000 / 5,000 | 490 |
| [density_bonded_compact_r1](studies/density_bonded_compact_r1.json) | 63021 | 700 / 700 | 449 |
| [density_bonded_compact_r2](studies/density_bonded_compact_r2.json) | 63022 | 700 / 700 | 447 |
| [density_bonded_compact_r3](studies/density_bonded_compact_r3.json) | 63023 | 700 / 700 | 400 |
| [density_bonded_compact_r4](studies/density_bonded_compact_r4.json) | 63024 | 700 / 700 | 407 |
| [density_bonded_compact_r5](studies/density_bonded_compact_r5.json) | 63025 | 700 / 700 | 335 |
| [density_bonded_utility_r1](studies/density_bonded_utility_r1.json) | 63001 | 700 / 700 | 472 |
| [density_bonded_utility_r2](studies/density_bonded_utility_r2.json) | 63002 | 700 / 700 | 501 |
| [density_bonded_utility_r3](studies/density_bonded_utility_r3.json) | 63003 | 700 / 700 | 538 |
| [density_bonded_utility_r4](studies/density_bonded_utility_r4.json) | 63004 | 700 / 700 | 406 |
| [density_bonded_utility_r5](studies/density_bonded_utility_r5.json) | 63005 | 700 / 700 | 398 |
| [density_decoupled_compact_r1](studies/density_decoupled_compact_r1.json) | 63021 | 700 / 700 | 471 |
| [density_decoupled_compact_r2](studies/density_decoupled_compact_r2.json) | 63022 | 700 / 700 | 415 |
| [density_decoupled_compact_r3](studies/density_decoupled_compact_r3.json) | 63023 | 700 / 700 | 498 |
| [density_decoupled_compact_r4](studies/density_decoupled_compact_r4.json) | 63024 | 700 / 700 | 417 |
| [density_decoupled_compact_r5](studies/density_decoupled_compact_r5.json) | 63025 | 700 / 700 | 309 |
| [density_decoupled_utility_r1](studies/density_decoupled_utility_r1.json) | 63001 | 700 / 700 | 468 |
| [density_decoupled_utility_r2](studies/density_decoupled_utility_r2.json) | 63002 | 700 / 700 | 461 |
| [density_decoupled_utility_r3](studies/density_decoupled_utility_r3.json) | 63003 | 700 / 700 | 469 |
| [density_decoupled_utility_r4](studies/density_decoupled_utility_r4.json) | 63004 | 700 / 700 | 427 |
| [density_decoupled_utility_r5](studies/density_decoupled_utility_r5.json) | 63005 | 700 / 700 | 392 |
| [force](studies/force.json) | 62002 | 1,000 / 1,000 | 314 |
| [helical_balance](studies/helical_balance.json) | 67002 | 1,200 / 1,200 | 1,027 |
| [high_field_refine_nb3sn](studies/high_field_refine_nb3sn.json) | 69002 | 1,600 / 1,600 | 1,101 |
| [high_field_refine_nbti](studies/high_field_refine_nbti.json) | 69001 | 1,600 / 1,600 | 1,040 |
| [installed_drive_curve_3d_r1](studies/installed_drive_curve_3d_r1.json) | 70401 | 32 / 32 | 29 |
| [installed_drive_curve_3d_r2](studies/installed_drive_curve_3d_r2.json) | 70402 | 32 / 32 | 28 |
| [installed_drive_mirror_r1](studies/installed_drive_mirror_r1.json) | 70411 | 320 / 320 | 1 |
| [installed_drive_mirror_r2](studies/installed_drive_mirror_r2.json) | 70412 | 320 / 320 | 1 |
| [installed_drive_toroidal_r1](studies/installed_drive_toroidal_r1.json) | 70421 | 320 / 320 | 175 |
| [installed_drive_toroidal_r2](studies/installed_drive_toroidal_r2.json) | 70422 | 320 / 320 | 174 |
| [polish_contour_toroid](studies/polish_contour_toroid.json) | 64001 | 10,000 / 10,000 | 1 |
| [polish_curve_3d](studies/polish_curve_3d.json) | 64002 | 10,000 / 10,000 | 1 |
| [polish_curve_symmetric](studies/polish_curve_symmetric.json) | 64003 | 10,000 / 10,000 | 8,451 |
| [shield](studies/shield.json) | 62001 | 2,000 / 2,000 | 1,063 |
| [shield_trim](studies/shield_trim.json) | 67001 | 1,200 / 1,200 | 596 |
| [transfer_bonded_1000](studies/transfer_bonded_1000.json) | 66001 | 2,400 / 2,400 | 1,360 |
| [transfer_bonded_500](studies/transfer_bonded_500.json) | 66002 | 2,400 / 2,400 | 1,345 |
| [transfer_bonded_utility](studies/transfer_bonded_utility.json) | 66000 | 2,400 / 2,400 | 1,532 |
| [transfer_decoupled_1000](studies/transfer_decoupled_1000.json) | 66011 | 2,400 / 2,400 | 1,310 |
| [transfer_decoupled_500](studies/transfer_decoupled_500.json) | 66012 | 2,400 / 2,400 | 1,335 |
| [transfer_decoupled_utility](studies/transfer_decoupled_utility.json) | 66010 | 2,400 / 2,400 | 1,409 |
| [utility_packing_bonded](studies/utility_packing_bonded.json) | 68001 | 10,000 / 10,000 | 5,928 |
| [utility_packing_decoupled](studies/utility_packing_decoupled.json) | 68002 | 10,000 / 10,000 | 6,020 |
| [utility_refine_contour_toroid_r1](studies/utility_refine_contour_toroid_r1.json) | 70001 | 24 / 24 | 22 |
| [utility_refine_contour_toroid_r2](studies/utility_refine_contour_toroid_r2.json) | 70002 | 24 / 24 | 19 |
| [utility_refine_curve_3d_r1](studies/utility_refine_curve_3d_r1.json) | 70011 | 24 / 24 | 24 |
| [utility_refine_curve_3d_r2](studies/utility_refine_curve_3d_r2.json) | 70012 | 24 / 24 | 24 |
| [utility_refine_mirror_r1](studies/utility_refine_mirror_r1.json) | 70021 | 320 / 320 | 0 |
| [utility_refine_mirror_r2](studies/utility_refine_mirror_r2.json) | 70022 | 320 / 320 | 0 |
| [utility_refine_toroidal_r1](studies/utility_refine_toroidal_r1.json) | 70031 | 320 / 320 | 271 |
| [utility_refine_toroidal_r2](studies/utility_refine_toroidal_r2.json) | 70032 | 320 / 320 | 289 |

The study JSON fixes the starting config, material records, search coordinates, population, seed and budget. Tournament and MAP-Elites each have a 5,000-trial study per coupling and size regime. The architecture searches allow a 20 m radial envelope. The compact studies also enforce ≤ 1,000 kg. Dedicated shielding and helical force-balance studies use a 3 m probe. Density refinements successively vary winding geometry, material choice and operating dimensions. Bonded rounds 3–5 also vary prestress. Rounds 4–5 directly vary installed band and former thickness after compression emerged as a bottleneck. Fourier refinements search explicit curve coefficients and transport current.

| Config | Study or scan | Zero-based trial / row |
|---|---|---:|
| 01_champion_overall_decoupled.json | low_fill_decoupled | 298 |
| 02_champion_overall_bonded.json | low_fill_bonded | 381 |
| 03_champion_compact_decoupled_1000kg.json | packing_decoupled_1000 | 68 |
| 04_champion_compact_bonded_1000kg.json | packing_bonded_1000 | 78 |
| 05_best_freeform.json | low_fill_bonded | 381 |
| 06_best_contour_toroid.json | utility_refine_contour_toroid_r2 | 10 |
| 07_best_helical.json | helical_balance | 993 |
| 08_best_curve_3d.json | installed_drive_curve_3d_r2 | 26 |
| 09_lowest_crushing_force_balanced.json | helical_balance | 993 |
| 10_best_low_stray_shielded.json | shield_trim | 1158 |
| 11_best_decoupled_500kg.json | packing_decoupled_500 | 57 |
| 12_best_bonded_500kg.json | packing_bonded_500 | 12 |
| 13_best_discrete_toroidal.json | installed_drive_toroidal_r2 | 267 |
| 14_mirrored_multicoil_niche.json | bonded_utility_map_elites | 4650 |
| 15_high_field_nb3sn.json | high_field_refine_nb3sn | 605 |
| 16_high_field_single_winding.json | high_field_refine_nbti | 853 |

Run these commands from the repository root. Set `study` to the exact study identifier in the table. Fresh replay outputs go to a separate directory. Use the resume command with the same input and budget after an interrupted replay.

```bash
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
```

The density and Fourier study generator preserves the inputs for each launched run. Fourier origin files identify the parent study and trial. The shield pilot used MCP run_evolution with the shield study, budget 8, population 4 and top_k 2. The bundled executable SHA-256 is `c840897a59642180edffc6b37d38e15b63d579696ff6ebe1380fe856f7e395fb`. [Restore journals and reproduce individual refinements](RESUME.md)

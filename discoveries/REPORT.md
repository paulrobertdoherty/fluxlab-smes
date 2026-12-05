# Fluxlab SMES discovery campaign

Snapshot at 2026-12-04T21:47:35-08:00. The journals contain **47,848** evolutionary trials and **12,634** verified feasible results. 26 of the 32 started native studies have completed their budgets. The material and field scans add 1,344 evaluations. Rankings below use all scored designs through the last complete generation read from each journal. They are best observed within the searched envelopes.

The decoupled leader stores **1,564.494 kWh at 6.647 Wh/kg**. The bonded leader reaches **6.954 Wh/kg**. These densities use the solver’s magnet assembly mass. All studies use zero added auxiliary mass. Cryogenic plant, power conversion and site infrastructure would require separate mass estimates.

## Verified configurations

| Config | Family | Coupling | Conductor · band · support | Wh/kg | Structural Wh/kg | kWh | kg | Peak T | χ | Virial K | Closest constraint |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| [01_champion_overall_decoupled.json](01_champion_overall_decoupled.json) | freeform | decoupled | nbti 4.2 K · carbon · carbon | 6.6473 | 13.857 | 1,564.5 | 235,359 | 5.758 | 0.3314 | 0.04313 | compression (99.8%) |
| [02_champion_overall_bonded.json](02_champion_overall_bonded.json) | freeform | bonded | nbti 4.2 K · carbon · titanium | 6.9539 | 17.215 | 2,269.6 | 326,384 | 5.76 | 0.3591 | 0.05358 | former_buckling (99.8%) |
| [03_champion_compact_decoupled_1000kg.json](03_champion_compact_decoupled_1000kg.json) | freeform | decoupled | nbti 4.2 K · carbon · titanium | 5.8317 | 21.399 | 5.253 | 900.763 | 7.507 | 0.5338 | 0.0666 | compression (98.3%) |
| [04_champion_compact_bonded_1000kg.json](04_champion_compact_bonded_1000kg.json) | freeform | bonded | nbti 4.2 K · aramid · titanium | 6.7157 | 15.565 | 5.3799 | 801.086 | 5.602 | 0.3472 | 0.08504 | compression (96.6%) |
| [05_best_freeform.json](05_best_freeform.json) | freeform | bonded | nbti 4.2 K · carbon · titanium | 6.9539 | 17.215 | 2,269.6 | 326,384 | 5.76 | 0.3591 | 0.05358 | former_buckling (99.8%) |
| [06_best_contour_toroid.json](06_best_contour_toroid.json) | contour_toroid | bonded | rebco 15.0 K · carbon · titanium | 1.6519 | 7.2902 | 2,252.4 | 1.36351e+06 | 5.948 | 0.8207 | 0.02269 | former_buckling (100.0%) |
| [07_best_helical.json](07_best_helical.json) | helical | decoupled | nbti 4.2 K · titanium · titanium | 0.015128 | 0.01601 | 0.017924 | 1,184.83 | 1.368 | 0.002763 | 0.0004615 | structural_stress (96.5%) |
| [08_best_curve_3d.json](08_best_curve_3d.json) | curve_3d | decoupled | rebco 15.0 K · aramid · steel | 1.0994 | 2.9339 | 6.7651 | 6,153.26 | 6.503 | 1.113 | 0.01603 | former_buckling (100.0%) |
| [09_lowest_crushing_force_balanced.json](09_lowest_crushing_force_balanced.json) | helical | decoupled | nbti 4.2 K · titanium · titanium | 0.015128 | 0.01601 | 0.017924 | 1,184.83 | 1.368 | 0.002763 | 0.0004615 | structural_stress (96.5%) |
| [10_best_low_stray_shielded.json](10_best_low_stray_shielded.json) | freeform | decoupled | rebco 15.0 K · carbon · titanium | 0.91955 | 1.2928 | 0.071031 | 77.2456 | 5.27 | 2.363 | 0.004024 | structural_stress (98.1%) |
| [11_best_decoupled_500kg.json](11_best_decoupled_500kg.json) | freeform | decoupled | nbti 4.2 K · carbon · titanium | 5.4247 | 18.562 | 2.5959 | 478.54 | 6.704 | 0.5405 | 0.05777 | mass (95.7%) |
| [12_best_bonded_500kg.json](12_best_bonded_500kg.json) | freeform | bonded | nbti 4.2 K · titanium · titanium | 6.362 | 16.184 | 3.0971 | 486.816 | 5.564 | 0.3887 | 0.4665 | critical_current (98.5%) |
| [13_best_discrete_toroidal.json](13_best_discrete_toroidal.json) | toroidal | bonded | nb3sn 4.2 K · stainless · titanium | 0.0020385 | 0.0021988 | 0.96511 | 473,449 | 1.477 | 10.18 | 0.0003958 | former_buckling (96.4%) |

K divides structural Wh/kg by the selected reinforcement’s safety-adjusted specific tensile strength. χ is the compressive virial divided in magnitude by stored energy. Force-balanced eligibility uses χ ≤ 0.05, then ranks by assembly Wh/kg. Shielded eligibility requires opposing axial currents and ≤ 0.1 mT sampled on a 3 m sphere. Matching study and trial IDs identify designs that win several categories. The 500 kg and 1,000 kg files enforce their category mass limit on import.

All listed files passed MCP `evaluate_config` with auto-sizing off, supported mechanics, an empty solver violation list and a raw violation score of at most 1.3e-15. Truss sizing at its allowable can contribute machine-roundoff terms to this scalar. The selection filter caps it at 1e−12. The largest virial residual is 11.19% (limit 12%). The largest independent field-energy residual is 6.50% (limit 10%). File hashes and complete diagnostic breakdowns accompany the selections. [Verification records](archives/verified_selections.json)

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

REBCO was evaluated at 15 K and 20 K in the primary scan. The solver returns zero critical current above its measured 8 T endpoint. Nb₃Sn’s analytic critical-field cutoff at 4.2 K is about 26 T. Its current allowance also falls with field and strain. Neither material scan admitted a design above 8 T. Material-grade fits, operating temperatures and measured angular factors are in the catalog snapshot. [Material catalog](studies/material_catalog.json)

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

The decoupled leader uses 48.5% conductor by assembly mass. Its structural density reaches 4.3% of its 321.30 Wh/kg reinforcement reference. Its assembly reaches 2.1%. The closest modeled limit is compression.

The bonded leader uses 55.6% conductor by assembly mass. Its structural density reaches 5.4% of its 321.30 Wh/kg reinforcement reference. Its assembly reaches 2.2%. The closest modeled limit is former buckling.

The opposing-current design delivers 0.920 Wh/kg at 0.0170 mT on the 3 m probe sphere. The highest density at χ ≤ 0.05 is 0.0151 Wh/kg at χ = 0.0028. The field at other probe radii is geometry dependent.

## Refinement history

Each entry is the best feasible assembly Wh/kg in a 700-trial round. Each subsequent round starts from the preceding winner. The last column measures the marginal gain from reopening band and support material choices with explicit wall sizing.

| Density series | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 | Final step |
|---|---:|---:|---:|---:|---:|---:|
| bonded compact | 5.721 | 6.442 | 6.662 | 6.686 | 6.716 | +0.44% |
| bonded utility | 6.329 | 6.791 | 6.916 | 6.954 | 6.954 | +0.00% |
| decoupled compact | 5.188 | 5.545 | 5.832 | 5.832 | 5.832 | +0.00% |
| decoupled utility | 6.189 | 6.249 | 6.647 | 6.647 | 6.647 | +0.00% |

## Studies and reproduction

| Native study | Seed | Checkpointed / budget | Verified |
|---|---:|---:|---:|
| [bonded_compact_map_elites](studies/bonded_compact_map_elites.json) | 61101 | 5,000 / 5,000 | 671 |
| [bonded_compact_tournament](studies/bonded_compact_tournament.json) | 61001 | 5,000 / 5,000 | 515 |
| [bonded_utility_map_elites](studies/bonded_utility_map_elites.json) | 61102 | 1,800 / 5,000 | 278 |
| [curve_symmetry_mirrored](studies/curve_symmetry_mirrored.json) | 65002 | 32 / 128 | 0 |
| [curve_symmetry_rotational](studies/curve_symmetry_rotational.json) | 65001 | 96 / 128 | 10 |
| [decoupled_compact_map_elites](studies/decoupled_compact_map_elites.json) | 61101 | 2,880 / 5,000 | 387 |
| [decoupled_compact_tournament](studies/decoupled_compact_tournament.json) | 61001 | 5,000 / 5,000 | 610 |
| [decoupled_utility_map_elites](studies/decoupled_utility_map_elites.json) | 61102 | 760 / 5,000 | 104 |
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
| [polish_contour_toroid](studies/polish_contour_toroid.json) | 64001 | 280 / 10,000 | 1 |
| [polish_curve_3d](studies/polish_curve_3d.json) | 64002 | 10,000 / 10,000 | 1 |
| [shield](studies/shield.json) | 62001 | 2,000 / 2,000 | 1,063 |

The study JSON fixes the starting config, material records, search coordinates, population, seed and budget. Tournament and MAP-Elites each have a 5,000-trial study per coupling and size regime. The architecture searches allow a 20 m radial envelope. The compact studies also enforce ≤ 1,000 kg. Dedicated shielding and helical force-balance studies use a 3 m probe. Density refinements successively vary winding geometry, material choice and operating dimensions. Bonded rounds 3–5 also vary prestress. Rounds 4–5 directly vary installed band and former thickness after compression emerged as a bottleneck. Fourier refinements search explicit curve coefficients and transport current.

| Config | Study or scan | Zero-based trial / row |
|---|---|---:|
| 01_champion_overall_decoupled.json | density_decoupled_utility_r3 | 313 |
| 02_champion_overall_bonded.json | density_bonded_utility_r4 | 555 |
| 03_champion_compact_decoupled_1000kg.json | density_decoupled_compact_r3 | 563 |
| 04_champion_compact_bonded_1000kg.json | density_bonded_compact_r5 | 690 |
| 05_best_freeform.json | density_bonded_utility_r4 | 555 |
| 06_best_contour_toroid.json | bonded_utility_map_elites | 263 |
| 07_best_helical.json | force | 985 |
| 08_best_curve_3d.json | decoupled_utility_map_elites | 9 |
| 09_lowest_crushing_force_balanced.json | force | 985 |
| 10_best_low_stray_shielded.json | shield | 1978 |
| 11_best_decoupled_500kg.json | density_decoupled_compact_r3 | 161 |
| 12_best_bonded_500kg.json | density_bonded_compact_r3 | 240 |
| 13_best_discrete_toroidal.json | bonded_utility_map_elites | 1661 |

Run these commands from the repository root. Set `study` to the exact study identifier in the table. Fresh replay outputs go to a separate directory. Use the resume command with the same input and budget after an interrupted replay.

```bash
python3 -B discoveries/studies/scan.py
python3 -B discoveries/studies/field_scan.py
mkdir -p discoveries/replay
study=decoupled_compact_tournament
./bin/fluxlab-linux-x86_64 evolve "discoveries/studies/$study.json" --checkpoint "discoveries/replay/$study.jsonl" --out "discoveries/replay/$study.json"
# Resume an interrupted replay
./bin/fluxlab-linux-x86_64 evolve "discoveries/studies/$study.json" --resume "discoveries/replay/$study.jsonl" --out "discoveries/replay/$study.json"
./bin/fluxlab-linux-x86_64 diagnose discoveries/01_champion_overall_decoupled.json
python3 -B discoveries/studies/snapshot.py
```

The density and Fourier study generator preserves the inputs for each launched run. Fourier origin files identify the parent study and trial. The shield pilot used MCP run_evolution with the shield study, budget 8, population 4 and top_k 2. The bundled executable SHA-256 is `c840897a59642180edffc6b37d38e15b63d579696ff6ebe1380fe856f7e395fb`.

# Optimizing support spacing independently of winding geometry

**The 480-station design reached 17.73 Wh/kg at mesh level 10** with 36.679 MWh stored, a modeled current margin of 22.6%, and 2,069.2 t of magnet assembly mass. That improves on the earlier [ten-turn winding](../variable_pitch/ten_turns.json) by 2.7% at almost identical energy. It fits within 39.84 m and uses solid struts. The 20 Wh/kg target would require **235.3 t** of further net savings at the same energy.

**For a structural follow-up, carry both candidates forward.** The [four-bundle layout](study_512.json) reached 17.60 Wh/kg at 512 stations, within 0.8% of the three-bundle result. Its worst screening estimate was 81.7 MPa versus 99.0 MPa for the three-bundle layout. The two designs switch rank between meshes, so the small difference in specific energy alone is a weak reason to select one.

**Use the [480-station study input](study_480.json) with the study runner below.** The unmodified app can import the [winding alone](winding_480.json). It will automatically assign 360 stations, so it will evaluate a different structure. The independent support count is an experimental parameter in this study only.

## Which change helped on the three-bundle winding?

| Winding | Total support stations | Level 7 Wh/kg | Level 10 Wh/kg | Level 10 mass, t | Level 10 current margin |
|---|---:|---:|---:|---:|---:|
| Earlier ten-turn reference | 360 | 17.30 | 17.26 | 2,125.6 | 18.2% |
| Earlier winding, closer spacing | 468 | 17.95 | 17.93 | 2,045.3 | 15.1% |
| New winding, original station count | 360 | 16.97 | 16.86 | 2,176.1 | 27.0% |
| **New winding, closer spacing** | **480** | **17.71** | **17.73** | **2,069.2** | **22.6%** |

All four rows meet the study requirements on levels 7 and 10. **The 468-station row has a warning on other meshes.** Its approximate bearing stress rises to 109.3 MPa at level 8 and 101.4 MPa at level 9, exceeding the 100 MPa limit. I would withhold that design from selection. The 480-station row passes the pressure screen on all four levels. Only levels 7 and 10 received full evaluations of this winding. The two middle rows use full truss solves with the original loads reconstructed from the same winding on each mesh.

The change from 360 to 480 supports, holding the new winding fixed at level 10, saves **106.8 t**. Shorter winding beams account for 77.0 t, compression struts for 28.0 t and tension ties for 1.9 t. The new winding alone performs worse than the previous reference at 360 stations. The support layout is what makes this combination competitive.

Relative to the previous reference the overall saving is 56.4 t across 120 additional stations. That is **470 kg per added station** for any extra unmodeled connection hardware if all other omitted mass is unchanged. At level 7 the corresponding allowance is 402 kg. More than that would consume the mass advantage. The model already counts the local attachment members.

### What changed in the winding?

The new winding is geometry 6 in the [screening table](screening.csv) and `g6` in the [evaluation table](evaluations.csv). Both it and the previous ten-turn design have three series bundles, ten poloidal revolutions per circuit and the same contour harmonics in the radial and vertical directions. The new design removes the pitch modulation.

| Parameter | Previous | New |
|---|---:|---:|
| Stations per bundle | 120 | 160 |
| Major radius | 17.8282 m | 17.8398 m |
| Winding build × height | 1.31 × 0.85 m | 1.38 × 0.68 m |
| Conductor fill | 15.9% | 21.8% |
| Series current | 21.619 kA | 21.486 kA |
| Peak field at level 10 | 14.76 T | 15.34 T |
| Sampled field at 35 m, level 10 | 228.2 mT | 228.9 mT |

### Why the intermediate meshes matter

The solver assigns discrete force samples to spans. If a span receives an extra sample, local bearing can rise even when total stored energy barely changes. At 480 stations the maximum bearing for the new winding was 88.0 MPa and 92.3 MPa in the full level-7 and level-10 runs. The approximate value reached **99.0 MPa on level 9**. That leaves little mechanical margin.

![Peak bearing stress by mesh level. The 468-station layout exceeds the 100 MPa limit at intermediate levels, while the new layouts stay below that limit.](bearing.png)

The higher fill was chosen to accommodate the least favorable screened strain. A separate check of the previous 360-station winding on level 9 also suggests that its current margin could fall below 15%.

The next test should distribute loads by integrating over each span and examine a fixed set of sized members across meshes. Establish joint and bracing mass before taking credit for higher station counts. At level 10 the new design has field energy and virial discrepancies of 3.42% and 5.69%. Its modeled current margin is separate from structural reserve. Some members reach their factored stress or buckling limits.

### Four bundles and the cost of support

The [four-bundle study input](study_512.json) uses 128 stations per bundle, reaching the solver limit of 512. This is geometry 61 (`g61`). Its [winding file](winding_512.json) uses ten poloidal turns per circuit, 1.17 × 0.57 m packs, 17.7% fill, a 17.958 m major radius and 16.066 kA. Imported on its own, the winding receives 480 stations. This is a different configuration from the three-bundle 480-station design.

At level 7 the four-bundle case reached **17.74 Wh/kg** with 19.6% modeled current margin. Compared with the three-bundle candidate, it saved 164.5 t of conductor, offset almost entirely by additional structure. The largest screened bearing stress on meshes 7 through 10 was 81.7 MPa, well below the 99.0 MPa estimate for three bundles.

At level 10 it reached **17.60 Wh/kg** with 20.5% current margin and 75.9 MPa bearing stress. It stored 36.677 MWh in 2,084.4 tonnes. The peak winding field was 14.74 T and the sampled maximum at 35 m was 231.4 mT. Reaching 20 Wh/kg at this energy would require a further 250.6 t reduction.

A separate four-bundle, seven-turn winding with 448 stations (`g62`) failed the level-7 truss equilibrium check. Its normalized residual was 2.40 × 10⁻⁵ against a limit of 10⁻⁶. Its score is excluded from the recommendations.

## How the comparison works

I used a 36.674233 MWh energy target, a 40 m maximum diameter and a 15% minimum modeled current margin. The search aimed for a little extra current margin and treated energy within 0.02% of the target as matched. Each winding uses 1,000 electrical turns per bundle, series current, Nb₃Sn at 4.2 K, decoupled mechanics, carbon composite reinforcement and titanium struts. The safety factor is 1.5, the stress concentration factor is 1.25 and the factored bearing limit is 100 MPa. These are magnet assembly calculations with zero auxiliary mass. None uses credit for hollow struts.

In the app, a continuous toroid's pitch number determines both the magnetic path and the support count. Each bundle gets [12 support stations per poloidal turn](../../../src/truss.rs#L224). The [study builder](build.py) makes a separate copy of that structural model under `target/support`. It supplies an independent integer number of stations per bundle, retains the 512-station limit and leaves the magnetic discretization tied to the winding. It makes no edits to FluxLab's application or solver files.

1. **Screen the windings.** The [search](search.py) tries two to four bundles, pitch numbers from 7 to 18 plus the six-turn reference, different pack widths, heights, radii and independent station counts. A [two-point quadrature](fields.cpp) estimates energy and Lorentz forces using the FluxLab mesh. The screen sizes beams and local attachments using the truss code. It excludes the global truss, so a low mass at this stage cannot establish feasibility or specific energy.
2. **Check mesh sensitivity.** Of 894 winding and support combinations on 74 geometries, 477 passed the initial screen at level 7. The screen used a 99.65 MPa bearing cutoff and a maximum fill below 94.8% at 16% modeled current margin. I checked 178 combinations on 14 selected windings at level 10. Three new geometries, covering 39 layouts, also received levels 8 and 9. I used both intermediate levels for 13 layouts on the earlier winding as a separate check. The screening objective adds the largest estimated pack mass to the largest combined beam and local attachment mass over the meshes considered. These samples are a finite search with no global optimality claim.
3. **Retune each candidate once.** Multiply the level-7 estimate of series current by 1.0001 and round to 0.001 A. Add 0.0006 to the largest estimated fill fraction across the screened levels and round upward to 0.001. Hold both values fixed across the full calculations. For comparisons of station count alone, hold the entire winding configuration fixed.
4. **Recompute the whole truss.** The [runner](study.rs) calls FluxLab's [evaluate_with](../../../src/solver.rs#L356) with field integration enabled. A [sparse solver](lp.rs) uses the [COIN-OR CLP C interface](https://github.com/coin-or/Clp/blob/master/src/Clp_C_Interface.h) to solve the same ground-structure linear program. It drops six dependent rigid-body equations at the tetrahedral core and checks **all** equilibrium equations afterwards, including the omitted six. The original checks on strength, buckling, virial, peak strain and envelope remain active. The linear objective uses a reference gauge. FluxLab charges any extra Euler buckling area after the solve. Different optimal bar selections can therefore give slightly different installed masses.
5. **Isolate station count.** For the fixed-load rows in [evaluations.csv](evaluations.csv), [controls.py](controls.py) reconstructs each nodal electromagnetic force from signed tripod reactions and verifies the solver's saved force samples. It then solves the complete truss again for the new stations. Energy and magnetic fields carry over from the unchanged winding. Bearing, strain, current margin, truss mass, envelope and equilibrium are recalculated. The six-turn and ten-turn level-7 control masses at their original station counts agreed with the original solver within 0.02%. In a smaller 60-station test with the same six-turn loads, CLP and the native solver agreed on total mass to within one gram.

The [screening table](screening.csv) contains estimates, with one row per geometry, station count and mesh. The [evaluation table](evaluations.csv) distinguishes full runs from fixed-load comparisons and retains failed cases. The `study_pass` column includes the chosen current-margin requirement. Current margin, fill and residuals are fractions. Levels 7 and 10 refine along the winding path while retaining four subfilaments across the pack. Each solve resizes its members. Agreement across meshes cannot certify the same physical structure, joint mass, global stability, winding clearance under load or conductor performance at temperature.

The simulations impose no external-field limit. They omit shielding, cryostat, refrigeration, leads, protection and conversion equipment. Delivered energy per installed kilogram still requires a separate calculation.

## Reproduction

The driver targets Linux with Rust, Python 3, g++, jq and the Debian 32-bit-index CLP 1.17 ABI (`libClp.so.1`). I used FluxLab at `58ca86f` with CLP 1.17.10. The study builds in `target/support`. Run from the repository root. Full solves may take several minutes each.

```sh
study=discoveries/headroom/independent_supports
cargo build --locked --release --lib --jobs 1
python3 -B "$study/build.py"
target/support/study < "$study/study_480.json" > target/support/new_10.json
jq '{feasible, wh_kg, energy_kwh, mass_kg, current_margin, violations}' target/support/new_10.json
```

Use `study_512.json` in the same command to run the four-bundle case. For level 7, change the request's `level` to 7. For either ten-turn winding at the default station count, use `counts: [120]` in the request. To reprice only the truss using the stored loads, run the following.

```sh
python3 -B "$study/controls.py" "$study/winding_480.json" target/support/new_10.json g6x10 120
```

To repeat the search, generate the screen and select a geometry, stations per bundle and mesh level. The rank command prints partial mass in kilograms, geometry ID, stations per bundle, maximum estimated pressure in MPa and required fill. The screening estimates can vary slightly with hardware and floating-point arithmetic.

```sh
python3 -B "$study/search.py" coarse
python3 -B "$study/search.py" fine
python3 -B "$study/search.py" rank
python3 -B "$study/search.py" clp 6,160,7 6,160,10
python3 -B "$study/search.py" clp 61,128,7 61,128,10 62,112,7
```

The `native` mode uses FluxLab's original dense simplex algorithm for a cross-check at the requested support count. It can be much slower. The reported new full results use CLP. A stock application run of the winding file cannot apply an independent support count.

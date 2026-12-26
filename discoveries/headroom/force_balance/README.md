# Can the winding unload the titanium struts?

**Three of 18 winding changes reduced compression on all four meshes. Only one also improved Wh/kg on every mesh.** Reducing the third radial harmonic `a[2]` from +10.84 to −4.16 mm saved 1.16–5.48 t at matched energy. At level 10 the 512-station assembly gained **0.0218 Wh/kg (0.12%)**. The gain was smaller than the reference’s own 0.1425 Wh/kg spread across meshes.

The three-bundle 480-station control still leads at level 10. Its bearing stress reached 99.004 MPa at level 9, leaving less than 1 MPa below the limit. The third radial variant stayed below 82 MPa. The last two columns give the worst values across levels 7–10. C/E is compressive force times member length summed over all struts, divided by stored energy.

| Full solve | Wh/kg at 7 | At 8 | At 9 | At 10 | C/E at 10 | Peak T at 10 | Worst bearing, MPa | Lowest current margin |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [512 reference](../independent_supports/study_512.json) | 17.7381 | 17.6593 | 17.6540 | 17.5956 | 0.43056 | 14.738 | 81.74 | 16.71% |
| [Third radial −15 mm](study_radial3_minus.json) | 17.7481 | 17.7060 | 17.6851 | 17.6175 | 0.42685 | 14.756 | 81.63 | 16.69% |
| [Third vertical +15 mm](study_vertical3_plus.json) | 17.6677 | 17.6815 | 17.6731 | 17.6883 | 0.42552 | 14.724 | 81.24 | 16.37% |
| [First radial +40 mm](study_radial1_plus.json) | 17.6997 | 17.6714 | 17.6481 | 17.6031 | 0.42348 | 14.702 | 81.70 | 16.60% |
| [480 control](../independent_supports/study_480.json) | 17.7067 | 17.6494 | 17.7250 | 17.7259 | 0.36126 | 15.338 | 99.00 | 16.23% |

![Same-mesh differences in compression force times length per joule and specific energy for all 18 winding changes.](comparison.png)

## Where the mass went

| Level 10, tonnes | Nb₃Sn | Matrix | Beams | Struts | Ties | Assembly |
|---|---:|---:|---:|---:|---:|---:|
| 512 reference | 559.28 | 458.91 | 300.21 | 533.08 | 232.97 | 2,084.45 |
| Third radial −15 mm | 559.25 | 458.89 | 300.20 | 531.13 | 232.39 | 2,081.86 |
| Third vertical +15 mm | 552.88 | 459.96 | 300.05 | 528.45 | 232.18 | 2,073.52 |
| First radial +40 mm | 559.09 | 461.93 | 303.03 | 527.63 | 231.89 | 2,083.56 |
| 480 control | 723.80 | 458.19 | 233.95 | 429.18 | 224.09 | 2,069.21 |

**Consistent gain.** Reducing `a[2]` saved 1.16, 5.48, 3.65 and 2.58 t at levels 7 through 10 with the same 17.7% fill as the reference. At level 10 the sum of nodal force magnitudes fell only 0.03%, from 31.885 to 31.875 GN. The largest net force on a bundle actually rose from 4.52 to 4.60 kN. The global truss accounted for 0.00344 of the 0.00370 fall in C/E. Sizing for compressive strength alone would have saved 3.91 t in struts. The extra titanium for buckling rose by 1.97 t, leaving 1.95 t in modeled strut savings.

**Best level-10 score among the changes.** Raising `c[2]` from −20 to −5 mm saved 10.92 t versus the 512-station reference. Lowering the tuned fill from 17.7% to 17.5% helped save 5.35 t in the winding. Global truss C/E fell by 0.00663, while the local attachments added 0.00160. At level 7, global C/E rose by 0.00961 and the assembly gained 8.24 t. The gross sum of magnetic force magnitudes changed by less than 0.01% at both levels. The load distribution changed enough to reverse the ranking.

**Lowest four-bundle compression at level 10.** Increasing `a[0]` from 1.30 to 1.34 m reduced C/E on every mesh. At level 10, the inward load along the minor-radius direction fell from 18.156 to 17.769 GN, while the outward component rose from 5.410 to 5.729 GN. Struts and ties saved 6.54 t, but the winding and beams added 5.65 t. The net saving was 0.89 t. On levels 7 and 9 the change cost mass.

**Pitch and the 20 Wh/kg target.** None of the six pitch changes improved both metrics at levels 7 and 10. The best pitch result at level 10 (`alpha[1] = −0.0025` rad) reached 17.6436 Wh/kg with slightly higher C/E at 0.43083. The lowest level-10 C/E among the four-bundle designs was 0.42348, well above the [idealized 0.288 estimate](../progress/README.md) for fixed winding mass, beam mass and stress integral. Even the best four-bundle score would need another 239.7 t removed at its level-10 energy to reach 20 Wh/kg.

## Checks and limits

Both references reproduced the [published full results](../independent_supports/evaluations.csv) at levels 7 and 10. All 80 full solves passed with zero solver violations.

- Stored energy ranged from 36,677.05 to 36,680.43 kWh against a target of 36,674.233 kWh ±0.02%. Maximum diameter was 39.920 m against 40 m, minimum current margin 16.23% against 15%, and peak bearing stress 99.004 MPa against 100 MPa.
- Maximum field-energy and virial residuals were 3.42% and 5.69%, within 10% and 12%. The largest normalized equilibrium residual was 5.36e-10 against 1e−6. Peak strength and buckling utilizations reached 1 within rounding.
- Sampled field at 35 m on level 10 was 231.380 mT for the 512 reference, 231.375 mT for the third radial change, 231.377 mT for the third vertical change, 231.606 mT for the wider radial contour and 228.857 mT for the 480 control. No external-field limit was imposed.

Each mesh resizes the members. For the third radial variant and its reference, the next test should integrate loads over physical spans and verify each fixed structure across meshes. The 512-station variants have equal station counts but different span lengths. An extra 100 kg of unmodeled joints and bracing per station would add 51.2 t to each four-bundle design and 48.0 t to the control. All quoted densities use modeled magnet mass and zero auxiliary mass. They exclude the cryostat, refrigeration, shielding, protection and conversion equipment.

## Reproduce the study

The [frozen inputs](inputs.json) give the parent study, exact configuration overrides and mesh levels. All variants start from four series bundles, ten poloidal revolutions, 128 stations per bundle and 17.95827 m major radius. The control uses three bundles and 160 stations each. All use 1,000 electrical turns per bundle, Nb₃Sn at 4.2 K, decoupled mechanics, carbon beams and ties, solid titanium struts, safety factor 1.5 and stress concentration factor 1.25.

The [sweep](run.py) changes one [Fourier coefficient](../../../src/shapes.rs) at a time. Pitch steps vary the local azimuthal advance rate by ±5%. I tested the first two contour harmonics, then added the third after seeing reductions in compression. The [screens](screening.csv) omit the global truss and estimate pack mass at 16% current margin. For each variation I multiplied the level-7 screen current by 1.0001 and rounded to 0.001 A. I added 0.0006 to the largest estimated fill across meshes and rounded up to 0.001. Current and fill stayed fixed during verification.

The [full solves](evaluations.csv) recompute fields and loads with the [independent-support runner](../independent_supports/README.md). C/E is `−compression_virial_j / energy_j`. The [analysis script](results.py) verifies C/E from individual members. It groups local links by endpoint because the solver omits zero-force links (one each in three runs). It checks the reconstructed forces against solver samples, bundle resultants and force balance indices.

Run from the repository root with Rust 1.88+, Cargo, Python 3, g++, jq and COIN-OR CLP with 32-bit indices (`libClp.so.1`). Use the default Cargo target directory. I used FluxLab at `0824dc0`, Rust 1.91.1 and Debian CLP 1.17.10 with 32-bit indices.

```sh
cargo build --locked --release --lib --jobs 1
python3 -B discoveries/headroom/independent_supports/build.py
study=discoveries/headroom/force_balance
python3 -B "$study/run.py" screen --jobs 4
python3 -B "$study/run.py" full --jobs 4
python3 -B "$study/results.py"
python3 -B "$study/plot.py"  # optional, needs Matplotlib
```

The full batch reads the frozen setpoints. To retune a single variation from the screens, run `python3 -B "$study/run.py" full radial3_minus:10`. Detailed outputs go to `target/force_balance/`. To use a linked study directly, run `target/support/study < "$study/study_radial3_minus.json" > target/support/recheck.json`. The stock app assigns different support counts. CLP can choose different optimal bars with slightly different buckling masses.

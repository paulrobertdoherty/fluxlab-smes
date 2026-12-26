# Do more bundles and fewer wraps improve specific energy?

**Four bundles were competitive. Fewer wraps alone did not explain the improvement.** At about 36.67 MWh, the eight-wrap design reached 17.897 Wh/kg and saved 19.9 tonnes against the previous three-bundle leader on mesh 10. The ten-wrap version with the same pack dimensions reached 17.891 Wh/kg. Both beat the previous leader on each of the four meshes.

**For the next mechanical study, use [four bundles with ten wraps](g2043_128.json) and keep [four with eight](g2011_128.json) as the comparison.** Their ranking changes with resolution. The ten-wrap candidate has lower bearing stress on every mesh. Its maximum across meshes was 87.16 MPa versus 96.54 MPa against a 100 MPa limit. If bearing stress alone governs selection, the original four-bundle reference still has more headroom at 81.74 MPa.

[Full results](evaluations.csv) · [Exact input parameters](inputs.csv) · [Screening results](screening.csv) · [Study code](study.py)

## What changed

A wrap is one revolution of a bundle around the small cross-section of the torus during one circuit around the central hole. Each bundle contains 1,000 electrical turns. All bundles are in series. The new pair has 128 support stations on each of four bundles, a 17.7708 m major radius, a nominal 1.5 m minor radius and a 1.04 × 0.74 m pack. Both fit a 39.84 m diameter. They differ in wrap count, current and conductor fill.

| Design | Wh/kg at mesh 7 | At 8 | At 9 | At 10 | Highest bearing, MPa | Lowest current margin |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Original 3 × 10](../independent_supports/study_480.json) | 17.707 | 17.649 | 17.725 | 17.726 | 99.00 | 16.23% |
| [Original 4 × 10](../independent_supports/study_512.json) | 17.738 | 17.659 | 17.654 | 17.596 | 81.74 | 16.71% |
| [New 4 × 8](g2011_128.json) | 17.915 | 18.068 | 17.873 | 17.897 | 96.54 | 16.72% |
| [New 4 × 10](g2043_128.json) | 17.977 | 17.930 | 17.898 | 17.891 | 87.16 | 16.75% |

At level 10, the new eight-wrap design requires 16.564 kA at 16.8% fill. The new ten-wrap design requires 16.282 kA at 14.3% fill. It uses 547.0 t of stabilized conductor, down from 592.5 t. The additional winding matrix outweighs that saving, while lighter supports bring the assembly masses within 0.63 t. The ten-wrap version also reduces peak winding field from 14.12 to 13.77 T and sampled field at 35 m from 233.54 to 229.55 mT. No external-field limit was applied.

### Separating the effects

- **Wrap count at fixed conductor fill.** On a second 1.05 × 0.65 m section at 512 stations and 20.5% fill, [eight wraps](g155_128.json) gave 17.863 Wh/kg at level 10. Ten wraps gave 17.153 Wh/kg (`g2027_128_fixed`). The shorter eight-wrap path saved 85.2 t overall. Only wrap count and the current needed to match energy changed.
- **Conductor fill.** The ten-wrap winding had spare current margin. Reducing its fill to 17.4% raised it to [17.878 Wh/kg](g2027_128.json) and retained at least 16.54% current margin across meshes. This closes the apparent advantage of fewer wraps on that section.
- **Support spacing.** Keeping the new 1.04 × 0.74 m eight-wrap winding and current fixed, moving from 480 to 512 stations saved 37.5 t at level 10 and raised specific energy from 17.575 to 17.897 Wh/kg. The 480-station result (`g2011_120_fixed`) falls below the old three-bundle leader. The support layout matters to the gain.
- **Additional bundles.** The leading five-bundle winding saved 100.9 t of pack mass relative to the new eight-wrap candidate. Its structure added 265.2 t, including an extra 184.8 t of compression struts. The same 512-station limit leaves fewer stations per bundle as the bundle count rises.

## Which layouts were competitive?

These are the strongest passing level-10 results tested at each bundle count, including the previous three-bundle reference and the new ten-wrap comparison. Five through eight bundles received fewer full solves. Their entries are single-mesh results. The winding pack includes conductor and matrix. The structure includes beams, compression struts and tension ties.

| Bundles × wraps | Stations | Pack, t | Structure, t | Assembly, t | Wh/kg | Run |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 3 × 10 | 480 | 1,182.0 | 887.2 | 2,069.2 | 17.726 | base480 |
| 4 × 8 | 512 | 1,110.3 | 939.0 | 2,049.3 | 17.897 | g2011_128 |
| 4 × 10 | 512 | 1,125.5 | 924.4 | 2,049.9 | 17.891 | g2043_128 |
| 5 × 8 | 510 | 1,009.4 | 1,204.2 | 2,213.6 | 16.565 | g317_102 |
| 6 × 6 | 510 | 965.1 | 1,559.8 | 2,524.9 | 14.524 | g1211_85 |
| 7 × 6 | 504 | 944.4 | 1,821.4 | 2,765.8 | 13.260 | g506_72 |
| 8 × 5 | 512 | 944.1 | 2,682.0 | 3,626.1 | 10.114 | g590_64b |

**The 20 Wh/kg goal still requires about 216 t of net savings** on either new finalist at its level-10 energy. The eight-wrap improvement is 0.96% relative to the original 480-station magnet. Extra connection hardware of roughly 620 kg per additional station would consume its 19.9 t mass advantage if all other omitted masses stayed the same.

## How to interpret the runs

- **Comparison rules.** The [independent-support study](../independent_supports/README.md) supplies the original geometry, materials and checks. Target energy was 36.674233 MWh ±0.02%, diameter at most 40 m, current margin at least 15%, and bearing stress at most 100 MPa. All configurations use Nb₃Sn at 4.2 K, carbon beams and ties, solid titanium struts, decoupled mechanics, a 1.5 safety factor and a 1.25 stress concentration factor.
- **Search.** The initial grid tested 594 geometries. A second grid added 222 and the focused checks used 44, with one repeat (keys 209 and 2027). Of 859 distinct geometries, 61 had intersecting winding envelopes. The grids vary bundle count, wraps, pack width and height, minor radius and station spacing. The major radius adjusts to keep the winding envelope near 39.84 m. The number of wraps times the bundle count ranged from 24 to 42. This finite search does not establish an optimum.
- **Shortlisting.** Mesh 7 estimates excluded the global truss. We ranked by maximum estimated winding mass plus maximum combined beam and local attachment mass, with a 99.65 MPa bearing cutoff and a fill ceiling of 94.8%. Up to four distinct geometries per bundle and wrap pair from the initial grid, five per pair from the second grid and all focused cases received mesh 7–10 screening. The 187 geometries checked on all meshes included 753 winding and spacing combinations. A screening pass is provisional.
- **Full evaluations.** We selected promising layouts across bundle counts and added controls for fill and station count. We set fill from the highest screen requirement for 16% current margin, added 0.0006 and rounded upward to the nearest 0.001, except for fixed-fill controls. The first candidates used 1.00006 times the level-7 current estimate. Later candidates used the level-10 estimate plus 45% of its change from level 7 to account for integration error. Two energy misses were rerun with current scaled by the square root of 36,673 kWh divided by the first full energy (suffix `b`). The frozen current and fill stay unchanged across meshes for each input.
- **Audit.** The 48 new full solves covered 33 input configurations. Of those solves, 42 passed. Six missed one or more requirements for energy, equilibrium or diameter and remain in the table. The eight reference rows come from the [previous four-mesh evaluations](../force_balance/evaluations.csv). The [audit](../force_balance/results.py) checks the path, force samples, mass components, equilibrium, strength, buckling, field integral and virial residual. For the two new finalists the maximum field-energy discrepancy was 2.69% or less and the maximum virial discrepancy was 4.50% or less.
- **Limits.** The model sizes structural members separately on each mesh. Path resolution changes while the cross-section retains four subfilaments. Joint mass, fixed-structure behavior under different load resolutions, cryogenic material properties and fabrication tolerances need further validation. The study covers stored magnetic energy per modeled assembly mass with zero auxiliary mass. Cooling, cryostat, shielding, quench protection, leads and power conversion are excluded. These results do not measure electrical round-trip efficiency.

## Reproduce the comparison

Use the study runner. The standard app automatically assigns 12 supports per wrap and would change the structure. On Linux, use the [build prerequisites](../independent_supports/README.md#reproduction) and run from the repository root.

```sh
study=discoveries/headroom/bundle_sweep
cargo build --locked --release --lib --jobs 1
python3 -B discoveries/headroom/independent_supports/build.py
target/support/study < "$study/g2043_128.json" > target/four-ten.json
target/support/study < "$study/g2011_128.json" > target/four-eight.json
jq '{feasible, wh_kg, energy_kwh, mass_kg, current_margin, violations}' target/four-{ten,eight}.json
```

The full replay below uses the frozen inputs. Screening can also run independently. Raw output goes under `target/bundle_sweep/`. The screen and analysis commands regenerate the corresponding CSV tables in the study directory. Hardware and linear solver differences can change the selected truss members slightly.

```sh
python3 -B "$study/study.py" screen --workers 4
python3 -B "$study/study.py" solve --workers 4
python3 -B "$study/study.py" analyze
```

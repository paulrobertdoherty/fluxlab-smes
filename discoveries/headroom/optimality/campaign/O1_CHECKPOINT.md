# Reference truss checkpoint

The O1 calculations stopped on 26 December 2026 local time. **No 20 Wh/kg O1 design survived refinement with common hardware.** Some coarse single-mesh solutions clear the threshold. The [full evaluation ledger](evaluations.csv) separates numerical passes from unsuccessful solves. All numbers on this page concern O1 unless explicitly labeled.

## Which mass changes on refinement?

These are [per-mesh installed components](o1_components.csv) in tonnes. The winding and its drives stay fixed within each sequence. The columns for pickup and global bars each include both signs of member force in the source data, separated here by material.

| Winding and mesh | Conductor | Matrix | Beam | Pickup carbon | Pickup Ti | Global carbon | Global Ti | Wh/kg |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Four rings, original, 128 | 357.6 | 579.5 | 226.2 | 9.5 | 140.6 | 215.0 | 287.2 | 20.195 |
| Four rings, original, 512 | 357.6 | 579.5 | 227.1 | 36.7 | 256.5 | 205.2 | 326.8 | 18.437 |
| Four rings, reversed, 128 | 357.6 | 579.5 | 226.2 | 8.0 | 133.0 | 215.0 | 299.2 | 20.163 |
| Four rings, reversed, 256 | 357.6 | 579.5 | 226.9 | 29.8 | 243.5 | 212.0 | 360.4 | 18.249 |
| Four rings, reversed, 512 | 357.6 | 579.5 | 227.1 | 36.7 | 241.4 | 201.7 | 320.2 | 18.672 |
| roundA3_086, 640 | 498.5 | 431.6 | 180.6 | 27.4 | 277.2 | 215.6 | 347.8 | 18.536 |
| wrap0161n128, L10 | 615.2 | 501.4 | 272.7 | 32.4 | 245.4 | 181.0 | 177.4 | 18.108 |
| W066, L10 | 564.7 | 505.0 | 286.3 | 36.3 | 262.5 | 180.6 | 191.9 | 18.089 |

The four-ring geometry uses 128 mechanical stations per pack. Reversing both the parameter and current preserves physical circulation. Changing the direction can change the order of the directed tripod eliminations and the candidate graph's index matching. The larger effect is changing the force sampling from one to two or four points per station. The reversed representation adds 132.30 tonnes of pickup at 256 segments and 137.14 tonnes at 512 relative to 128. Both refined runs would need to shed more than 130 tonnes overall to reach 20 Wh/kg.

W066, a four-bundle eight-wrap contour with 128 stations per bundle, passed all four integrated evaluations at one drive and fill. At levels 7, 8, 9 and 10 it scored 18.190987, 18.186599, 18.174846 and 18.089482 Wh/kg respectively with separately sized trusses. Its lowest current margin was 15.5146%, maximum sampled field at 35 m was 231.854 mT or less, and the largest reported height was below 6.942 m. The older wrap0161n128 missed the energy band at level 7.

## Common inventory

[The static replay](o1_inventory.py) checks body samples, bundle resultants, member strength, gauge, Euler capacity, beam dimensions and station equilibrium. For the [listed families](o1_families.json) it keeps one beam at each span and one bar for each exact unordered pair of endpoints, role and material. It takes the largest required section at each address. Inactive bars carry zero force when replaying another case. The original forces remain admissible in this static model. The [selection masks](o1_schedules.json) index the original structure arrays in solver order, with low bit first in each byte, compressed with zlib and base64 encoded. [The table](o1_installed.csv) includes a digest of the sorted installed records.

This conservative construction charges distinct endpoints even if they differ only numerically. It can install many more pickup and global bars than an optimized common solution. The separate class maxima give an optimistic accounting comparison for these particular member solutions. They do not provide a feasible shared layout. Neither calculation establishes elastic compatibility. For the reversed four-ring case the union of the two refined solutions delivers 14.5042 Wh/kg at 2,528.55 tonnes. Its three-mesh union gives 12.4784 Wh/kg. The partial six-ring mechanical exploration belongs to a separate model and does not enter these comparisons.

For W066 the four-level union costs 3,256.40 tonnes and yields **11.2619 Wh/kg**. The 80,066 distinct members include 1,170.80 tonnes of local pickups. This large penalty reflects the many different force points across four meshes and the conservative reuse rule.

## Where a lower bound applies

[The saved integer load boxes](o1_conditional_inputs.json) give conditional work bounds for the reversed four-ring example. [Exact rational checks](o1_conditional_bounds.csv) allow a relaxed global truss while preserving the attachment demands. The 256-segment case has a fixed-drive upper bound of **19.060 Wh/kg** even with unrestricted global connectivity under those hypotheses. The O1 graph dual tightens it to **18.952 Wh/kg**. Allowing common current rescaling and fill adjustment within the target energy band raises the latter bound to 18.955. At 512 segments the unrestricted fixed-drive upper bound is 19.097 Wh/kg.

Thus improving only the global truss at the fixed winding and pickups cannot recover the gap in either refined case. At the original drive and fill the graph bound requires at least 101.48 tonnes of savings elsewhere in the 256-segment case if the station load boxes remain fixed. Changing pickup geometry can change those boxes. These bounds apply to the specified loads and attachment assumptions. They establish no universal magnetic or virial limit. The load extraction is numerical. The subsequent inequalities and stored dual checks are rational.

## Incomplete work

* The order tests finished for the original and reversed four-ring example. Only x1 finished for orderA4_010. The roundA3_086-rev and roundA4_010-rev tests are pending.
* The 72-case contour refinement and the four W066 solves are complete. W060 and W067 still need full solves.
* [The graded ring search](o1_graded_search.csv) saved the 1,812 three-ring trials and [four preliminary choices](o1_graded_choices.json). The four- through six-ring stages, exact current matching, full solves and common inventories for these candidates remain open. The new [variable-pitch contour script](o1_contour.py) has not run.
* Only the 128- and 256-segment graph duals were saved. The 512-segment graph discovery was interrupted. The remaining graph and common-hardware bounds are open. A blank graph column indicates a missing dual.
* The separate O2d six-ring screen showed a promising low-harmonic stiffness change when increasing the rim area. With shape n6_0269 in wheel_shapes.json, k = 12, 288 sectors, hub radius 12 m, share 0.92, gain 1.018 and split struts, changing the rim multiplier from 1.00 to 1.13 moved the minimum over harmonics 0–20 from about −27.25 to +0.1045 MN/m in floating point. This is only a screen. The five-ring verifier does not support that even-ring symmetry. No six-ring candidate receives credit.

The [campaign README](README.md#resume-the-interrupted-reference-runs) gives the resume commands. No search is left running.

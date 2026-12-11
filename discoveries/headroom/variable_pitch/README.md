# Can winding pitch and support spacing improve Nb₃Sn storage?

**The best design evaluated here reached 17.26 Wh/kg at level 10.** The [ten-turn toroid](ten_turns.json) stores 36.679 MWh in 2,125.6 tonnes at a diameter of 39.84 m. Compared with the [13% fill design](../nb3sn_margin.json) on the same mesh, it saves 527.2 t and raises specific energy by 24.8%. Both pass FluxLab's checks with the original solid supports.

The strongest lead is **shorter spans between winding supports**. Increasing the number of poloidal turns also increases the number of support stations in FluxLab. A separate calculation below explains nearly all of the winding beam savings through that spacing change. Pitch modulation by itself reduced specific energy in the six-turn control.

| Full solver result | Level | MWh | Mass, t | Current margin | Wh/kg | Gain vs. same-level baseline |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 7 | 36.674 | 2,617.3 | 17.2% | 14.01 | — |
| Ten poloidal turns | 7 | 36.681 | 2,119.8 | 16.8% | 17.30 | 23.5% |
| Baseline | 10 | 36.674 | 2,652.8 | 19.1% | 13.82 | — |
| Ten poloidal turns | 10 | 36.679 | 2,125.6 | 18.2% | **17.26** | **24.8%** |

**Scope.** These are magnet assembly simulations with zero auxiliary mass. They omit the cryostat, refrigeration, shielding, protection, leads and power conversion. The ten-turn design produces a sampled 228.2 mT on a 35 m sphere, with no field limit imposed. An installation would need a separate field requirement and mass budget. I chose 15% as the minimum modeled current margin for the comparison. Several structural members reach their factored limits.

## Results at level 7

Each configuration links to an importable FluxLab file. All five results pass the solver checks, fit inside 40 m and store within 0.02% of the baseline energy. The last column reports the largest modeled winding bearing stress against a 100 MPa factored limit.

| Configuration | Trial | Bundles × pitch number | MWh | Mass, t | Wh/kg | Current margin | Bearing, MPa |
|---|---|---:|---:|---:|---:|---:|---:|
| [13% fill baseline](../nb3sn_margin.json) | grid_0 | 3 × 6 | 36.674 | 2,617.3 | 14.01 | 17.2% | 98.7 |
| [Pitch modulation only](pitch_only.json) | grid_7 | 3 × 6 | 36.673 | 2,697.1 | 13.60 | 21.9% | 96.9 |
| [Reshaped winding](three_bundles.json) | narrow_25 | 3 × 6 | 36.676 | 2,568.1 | 14.28 | 16.8% | 93.5 |
| [Fourth bundle](four_bundles.json) | shapes_1 | 4 × 6 | 36.671 | 2,553.9 | 14.36 | 16.5% | 87.6 |
| [Ten poloidal turns](ten_turns.json) | extra_25 | 3 × 10 | 36.681 | 2,119.8 | **17.30** | 16.8% | 92.2 |

The pitch-only control added a first harmonic of +0.02 radians and retuned current to maintain energy. It improved current margin and reduced peak field from 13.60 to 13.35 T, but its compression struts grew by 52.8 t. A design selected for peak field alone would miss that penalty.

The largest gain came from changing several things together. The three series bundles each make ten poloidal revolutions per circuit, up from six. Electrical turns stay at 1,000 per bundle. The main contour radii shrink from about 2.15 m to 1.30 m, major radius grows from 16.90 to 17.8282 m and winding height falls from 1.05 to 0.85 m at the same 1.31 m build. The new pitch coefficients are `[-0.01, -0.001, 0]`. Current falls from 23.70 to 21.62 kA, conductor fill rises from 13% to 15.9% and peak field rises to 14.76 T.

### Where the mass went

| Component | Baseline, t | Ten poloidal turns, t | Change, t |
|---|---:|---:|---:|
| Carbon winding beams | 486.3 | 296.7 | −189.6 |
| Titanium compression struts | 561.5 | 397.1 | −164.4 |
| Winding matrix | 723.2 | 583.0 | −140.2 |
| Carbon tension ties | 234.0 | 218.4 | −15.6 |
| Nb₃Sn composite | 612.4 | 624.6 | +12.2 |
| **Assembly** | **2,617.3** | **2,119.8** | **−497.5** |

The change saves 19.0% of assembly mass at level 7. The main reductions are in the structure and the volume of matrix in the winding. The conductor itself gets slightly heavier. Component values are rounded independently.

## What changes when both windings use the same number of supports?

FluxLab [samples the winding path](../../../src/shapes.rs#L102) and [places 12 stations per poloidal revolution](../../../src/truss.rs#L224). For three bundles that means 216 stations at pitch number six and 360 at pitch number ten. A shorter span lowers the bending moment in the [winding beam calculation](../../../src/truss.rs#L333).

I held each design's electromagnetic loads fixed, changed only the station count, and recomputed beam mass and bearing stress. The [script](beam_spacing.py) recovers nodal forces by summing signed reactions from the three attachment links per force node. It checks those forces against the stored force samples and checks the original beam mass against FluxLab. The [eight comparisons](beam_spacing.csv) include both mesh levels.

| Level 10 winding | Beam mass at 216 stations, t | Beam mass at 360 stations, t | Bearing at 216 stations, MPa | Bearing at 360 stations, MPa |
|---|---:|---:|---:|---:|
| Baseline | 486.9 | 292.8 | 96.6 | 97.2 |
| Ten poloidal turns | 490.8 | 297.0 | 87.1 | 90.6 |

Changing the station count saves about 194 t of beams on either winding. At equal station count, the new winding needs about 4 t **more** beam material. This comparison isolates one component. Changing the station count also changes attachments, ties and compression struts, which need a fresh truss solution before assigning any assembly score.

Bearing is sensitive to how the mesh distributes forces across spans. For example, the baseline with 360 stations reaches 123.1 MPa on level 7 and 97.2 MPa on level 10. Only level 10 falls within the 100 MPa limit for this hypothetical layout. The original ten-turn layout stays below that limit on both meshes.

### What would settle the question?

1. Vary support station count independently of pitch in the full truss solver. Compare both windings at both counts and include the mass of all connections. Refine force integration at station boundaries and check one fixed structure under both sets of loads.
2. Test the same ten-turn geometry with all three pitch harmonics set to zero. Screening trials `extra_24` and `extra_25` estimate 1,801 and 1,805 t respectively for windings, beams and local attachments combined at matched current margin. The omitted global truss could easily reverse that small difference. The current evidence leaves the contribution of the harmonics open.
3. To reach **20 Wh/kg** at the ten-turn level-10 energy, assembly mass must fall to 1,833.9 t. The remaining gap is 291.7 t. The hollow-strut estimate below closes about 42 t of that gap. The 583 t winding matrix and 624.6 t conductor are important targets alongside structural work.

The ten-turn score changes by 0.28% between the two levels. At level 10 the independent field energy discrepancy is 3.34% and the virial discrepancy is 5.61%. The mesh comparison cannot establish convergence of peak field, strain or local bearing. Material allowables, conductor performance under load, clearance during assembly and cooling would all need physical validation.

## How the search worked

The baseline was the [13% fill Nb₃Sn design](../nb3sn_margin.json) at 4.2 K, with three bundles, pitch number six and no modulation. All the candidates use the same catalog entries, 1.5 safety factor, 1.25 stress concentration factor, 40 m diameter limit, 35 m probe sphere and zero auxiliary mass. I targeted 36.674 MWh and a minimum 15% modeled critical-current margin to allow direct comparisons across designs. These are study choices. The JSON enforces the diameter limit. The comparison uses the recorded energy and margin, with no imposed stray-field limit.

[Screening data](screening.csv) cover 482 proposals, including repeat checks, with 475 distinct combinations. Ten failed winding clearance and two gave no modeled current capacity. Of the rest, 362 had a preliminary bearing stress below 100 MPa and a fill within the supported range for a 16% current margin. I used those estimates to choose which designs to evaluate. The preliminary screen excludes the global truss solve and cannot establish feasibility.

- **Geometry.** Use the baseline configuration. Replace the fields named in each row, mapping the numbered columns to the corresponding Fourier coefficient arrays. The pitch number counts poloidal revolutions during one circuit around the torus. The three alpha coefficients shift the azimuthal angle by sine harmonics in radians. Electrical turns remain fixed at 1,000 per bundle.
- **Approximate field and load estimates.** Use FluxLab's level-7 paths, transport frames, four subfilaments per pack and finite cores. Two-point Gaussian samples along each segment approximate the Neumann energy and magnetic forces. Assign forces to adjacent endpoints, group them into 12 stations per poloidal revolution and estimate bearing pressure and beam mass. The pinch column is the negative part of the local force moment about the winding centerline, summed in magnitude and divided by energy. For the last 103 rows the screen also estimates the mass of local attachment tripods. Blank attachment entries mean the calculation was omitted.
- **Retuning.** Estimate current from the square root of target energy divided by energy per ampere squared. Estimate fill with the [critical-current margin relationship](../README.md#a-faster-search-for-these-toroids). For the four new trials, multiply the estimated current by 1.0001 and round to 0.001 A. Add 0.001 to the estimated fill fraction and round up to a multiple of 0.001, except for the pitch-only control which retains 13% fill. Compare stored energy after reevaluation.
- **Full calculations.** [Evaluation data](evaluations.csv) use the existing Rust solver with field integration enabled. The new trials were run at explicit mesh levels. The earlier production baseline ended at level 7. Only the full solver rows include the complete modeled truss. Each mesh calculation sizes its own members, so a level-10 pass does not validate an identical set of manufactured struts. The field mesh refines along the path and leaves the winding cross-section at four subfilaments.

## How much could hollow supports save?

[Tube estimates](tube_sensitivity.csv) use the forces from each full truss solution. This is a separate sizing calculation. None of its mass savings are included in the solver results.

The [calculation](struts.py) recovers each compressive load from stress times solid area and checks the reconstructed solid size against the solver. It then tries bore-to-outer-radius ratios of 0.2 through 0.8 in 0.1 steps. For a ratio $q$, the second moment at fixed area rises by $(1+q^2)/(1-q^2)$. This reduces the required area in the [pinned-column Euler check](https://ocw.mit.edu/courses/2-002-mechanics-and-materials-ii-spring-2004/9aebe9fc6669d928aa716a5033cc9c9f_lab_1_s04.pdf#page=5) by the square root of the same factor. The original strength and reference-gauge limits still apply.

I assumed at least 2 mm of wall thickness, up to 25% more outer radius, an outer radius no greater than half the smaller pack dimension and the original 40 m envelope. For each case, keep the solid member unless the replacement is lighter. The central estimate includes a solid section one outside diameter long at each end for load introduction. Sensitivities use zero or two diameters. Global buckling uses the full original span.

With no room to increase outside radius, there were no savings. The baseline at level 7 saves 79.2 t with one solid diameter per end, compared with 108.0 t without solid ends and 54.3 t with twice the end allowance. The central case increases the baseline from 14.01 to an estimated 14.45 Wh/kg. This comparison shows why joint mass and clearance matter.

For the ten-turn design, one diameter per end saves 34.5 t at level 7 and 41.8 t at level 10. The corresponding estimates are 17.59 and 17.60 Wh/kg. At level 10, increasing the end allowance to two diameters gives 17.49 Wh/kg, while omitting the solid ends gives 17.72 Wh/kg.

A physical design would require a new structural analysis with actual connections, interference checks, local wall instability, geometric imperfections, stiffness redistribution, cooldown and fatigue. [NASA's shell buckling review](https://ntrs.nasa.gov/citations/20205011530) discusses imperfection sensitivity. No material properties or safety factors were relaxed in the magnet solver.

## Reproduce a finalist

From the repository root, evaluate the selected configuration and run the two sensitivity calculations. This uses the standard production evaluation, which selects mesh levels automatically.

```sh
mkdir -p target
study=discoveries/headroom/variable_pitch
./bin/fluxlab-linux-x86_64 evaluate "$study/ten_turns.json" > target/ten-turns-result.json
python3 "$study/struts.py" "$study/ten_turns.json" target/ten-turns-result.json
python3 "$study/beam_spacing.py" "$study/ten_turns.json" target/ten-turns-result.json
```

For explicit mesh checks, the [campaign mesh example](../../../examples/campaign_mesh.rs) calls `fluxlab::solver::evaluate(&config, 7, true)`. I used that public function with the requested level. An equivalent fixed-level run can be made with the following commands on Linux. The temporary runner is built under `target/` using the local release library. Change `level` to 7 to repeat the comparison mesh. These calculations can take several minutes.

```sh
cargo build --locked --release --lib --jobs 1
study=discoveries/headroom/variable_pitch
level=10
sed "s/evaluate(\&config, 7, true)/evaluate(\&config, $level, true)/" \
    examples/campaign_mesh.rs > target/fixed_mesh.rs
rustc --edition=2021 target/fixed_mesh.rs -L dependency=target/release/deps \
    --extern fluxlab=target/release/deps/libfluxlab.rlib \
    --extern serde_json="$(find target/release/deps -name 'libserde_json-*.rlib' -print -quit)" \
    -o target/fixed_mesh
jq -c . "$study/ten_turns.json" | target/fixed_mesh > target/ten-turns-fixed.json
python3 "$study/struts.py" "$study/ten_turns.json" target/ten-turns-fixed.json
python3 "$study/beam_spacing.py" "$study/ten_turns.json" target/ten-turns-fixed.json
```

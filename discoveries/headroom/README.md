# Where to look next for higher SMES specific energy

The most productive change in these runs was to design the winding cross-section around **Nb₃Sn at 4.2 K**. The highest result was **14.44 Wh/kg** in the production solver and **14.24 Wh/kg** in a separate level-10 calculation. For further work I would start with the **13% fill** version. It gives up about 3% of the modeled specific energy to gain about 15 percentage points of critical-current margin.

These are simulation results for the magnet assembly. The numerator is stored magnetic energy. All candidates add zero auxiliary mass. A complete installation would include refrigeration, the cryostat, shielding, current leads, power conversion and protection. No prototype performance is implied.

## Why the conductor choice matters

I started from [campaign toroid 06](../06_best_contour_toroid.json). I changed the pack dimensions, current and fill together with the conductor.

| Parameter | Campaign 06 | Higher specific energy | More current margin |
|---|---:|---:|---:|
| Conductor at 4.2 K | NbTi | Nb₃Sn | Nb₃Sn |
| Major radius, m | 17.0 | 16.9 | 16.9 |
| Winding build × height, m | 0.494 × 1.314 | 1.31 × 1.05 | 1.31 × 1.05 |
| Conductor fill | 72% | 11% | 13% |
| Series current, A | 14,741 | 23,700 | 23,700 |
| Peak winding field, T | 10.97 | 13.60 | 13.60 |

All three use the same contour harmonics, zero pitch modulation, three bundles, six poloidal turns per circuit path, 1,000 electrical turns per bundle, decoupled mechanics, carbon reinforcement, titanium compression supports, a 1.5 safety factor, a 1.25 stress concentration factor and a 40 m diameter limit.

At 4.2 K, [FluxLab’s critical-current model](../../src/solver.rs#L93) cuts off NbTi at 11.48 T and Nb₃Sn at 26.10 T. The practical current limit depends on field and strain. For the new geometry at 13.60 T the model gives NbTi zero current capacity. The wider winding distributes bearing load over more area in the [truss model](../../src/truss.rs#L333). It also changes how the solver prices compression members because its reference radius depends on the smaller winding dimension. Separate that numerical effect from real structural benefits before settling on dimensions.

The 11% design uses about 157 A/mm² of stabilized conductor against a modeled local minimum capacity of 160 A/mm². The 13% version lowers that demand to about 133 A/mm² at identical ampere-turns. This comparison isolates the effect of fill. The change from 06 combines several variables.

## Results at different scales

The new toroids pass both the standard evaluation and a separate fixed level-10 calculation. The table uses production energy, mass, diameter and current margin. The last column shows the level-10 specific energy. Each design name links to its importable configuration.

| Design | MWh | Mass, t | Diameter, m | Current margin | Wh/kg | Level 10 Wh/kg |
|---|---:|---:|---:|---:|---:|---:|
| [Nb₃Sn, matched to 02](nb3sn_match_02.json) | 1.787 | 170.4 | 14.54 | 14.5% | 10.48 | 10.43 |
| [Nb₃Sn, matched to 06](nb3sn_match_06.json) | 14.959 | 1,141.3 | 29.51 | 16.1% | 13.11 | 13.00 |
| [Nb₃Sn, 11% fill](nb3sn_peak.json) | 36.674 | 2,539.7 | 39.80 | 2.1% | 14.44 | 14.24 |
| [Nb₃Sn, 13% fill](nb3sn_margin.json) | 36.674 | 2,617.3 | 39.80 | 17.2% | 14.01 | 13.82 |
| [NbTi at 1.9 K](nbti_cold.json) | 14.875 | 1,263.1 | 39.72 | 6.4% | 11.78 | 11.54 |

**At 14.96 MWh** the [published toroid](../archives/verified_selections.json) stored 6.50 Wh/kg at 2,302 t. The matched Nb₃Sn design stores 13.11 Wh/kg at 1,141 t, **50.4% less mass**. Conductor mass fell from 1,521 to 334 t and structure from 671 to 527 t. Matrix mass rose from 110 to 280 t. The sampled field at 35 m fell from 143 to 102 mT. This gain includes resizing, changes in current and fill, and the different conductor. The 9.39 Wh/kg NbTi variant in the headroom note stores a smaller 10.81 MWh.

**At 1.79 MWh** the Nb₃Sn design and the original solenoid are essentially tied in production. The toroid uses 35.5% fill and conductor accounts for 47.8% of assembly mass, making current carried per kilogram of stabilized cable a promising research priority at this scale. The 36.67 MWh peak design uses 11% fill and only 20.4% of its mass is conductor. Its largest single mass is the winding matrix.

The two matched designs were scaled from the 36.67 MWh case. For scale factor $s=(E_{target}/E_{base})^{1/3}$, I multiplied all nonzero dimensional contour coefficients, major radius, build, height and current by $s$. This approximately preserves the field. Current density at constant fill rises as $1/s$, so I increased fill to 35.5% for the 1.79 MWh case and 17.4% for the 14.96 MWh case. I kept strand thickness fixed and reran each case. These are examples at matched energy, with no optimization claim at either scale.

The 1.9 K case uses the original 06 winding shape with 11.7% fill and 14,700 A. Colder operation raises the modeled NbTi current capacity. [CERN reports](https://cds.cern.ch/record/795007/files/lhc-project-report-797.pdf#page=5) much higher input power per watt of cooling at 1.8 K than at 4.5 K. That comparison does not size a refrigerator for this device.

## How much mass would reach 15 Wh/kg?

The 36.67 MWh, 11% fill design needs to shed **94.8 tonnes** at the production resolution, or **130.3 tonnes** at level 10, at unchanged energy. The 13% design needs about **208 tonnes** at level 10. Reaching 20 Wh/kg from the 11% design at level 10 would require saving roughly 742 tonnes. That warrants a separate design study.

| Component, 11% fill | Production mass, t | Level 10 mass, t | Research priority |
|---|---:|---:|---|
| Winding matrix | 739.8 | 739.8 | Separate insulation, load transfer, coolant, and void volume |
| Compression struts | 561.5 | 595.0 | Test other sections and shorter unsupported spans |
| Nb₃Sn composite | 518.2 | 518.2 | Measure current per kilogram under local load |
| Winding beams | 486.3 | 486.9 | Optimize support spacing and beam cross-section together |
| Tension ties | 234.0 | 235.3 | Check connections and load redistribution |

**One way to set a mass budget** is a simultaneous 10% net reduction in matrix and strut mass. At fixed energy and all other masses, the 11% case would reach 15.22 Wh/kg in production and 15.02 at level 10. This is a mass sensitivity estimate. A lighter assembly still has to support the winding, conduct heat, survive cooldown and handle a quench.

### Recommended experiments

1. **Optimize structural layout alongside winding shape.** About 334 t of the level-10 strut mass comes from members longer than 2 m. [FluxLab sizes solid circular struts](../../src/truss.rs#L426) and uses 12 fixed support stations per poloidal revolution. Compare hollow sections, triangulation and a continuous ribbed shell. Vary station count separately from electromagnetic resolution. Check global instability, tube-wall buckling, end joints, interference and assembly tolerances. Count all attachment and cross-bracing mass. A [NASA comparison of stiffened and sandwich cylinders](https://ntrs.nasa.gov/citations/19760047074) illustrates why local deformation matters for buckling. Its results do not establish cryogenic magnet allowables.
2. **Give the winding pack a physical cross-section.** The [mass model](../../src/mechanics.rs#L193) charges all nonconductor space in the winding at 1,500 kg/m³. Test an engineered pack with insulated cable sub-bundles, discrete load-transfer ribs and cooling passages. Require thermal paths, contact pressure and insulation shear to pass before crediting any weight saving. A separate NbTi option is a reinforced aluminum stabilizer that shares structural duty. [CERN’s CMS conductor](https://cds.cern.ch/record/806411/files/cer-002495179.pdf) provides an engineering precedent for that concept. The material and manufacturing assumptions would need new data for Nb₃Sn.
3. **Minimize local pressure while reshaping the coil.** Seed a contour search with the 13% case. Vary bundle count, integer pitch, pitch modulation, aspect ratio and winding dimensions. Score installed mass at fixed energy and a specified current margin. Compare local bearing, beam mass, peak field and external field. The [stress-balanced coil proposal](https://tus.elsevierpure.com/en/publications/force-balanced-coil-for-large-scale-smes/) motivates reducing the highest local pressure even when the total radial force already looks small. Test region-specific cable sizes or grades only after resolving local field and strain. The current model uses a single conductor record.
4. **Compare complete installations.** For each desired capacity, set an external-field constraint, discharge power and hold time. Rank delivered energy per installed kilogram. In a linear circuit the accessible magnetic energy is the full energy times $1-(I_{min}/I_{max})^2$, before conversion and standby losses. Include the cryostat, cooling plant, leads, protection, shielding and power electronics. At full scale the sampled stray field reaches 227.5 mT on the 35 m sphere. These runs have no stray-field limit. Passive or active shielding could significantly change the ranking.

## Numerical checks and limitations

The [original solenoid 02](../02_champion_overall_bonded.json) passes production at 10.471 Wh/kg but fails the current and former buckling checks at levels 8, 9 and 10. The [mesh rule](../../src/em.rs#L195) changes from one radial cell at level 7 to two at level 8. Integrated inward radial force changes from zero to 645 MN, triggering the [external pressure buckling check](../../src/mechanics.rs#L585). At level 10 the buckling utilization reaches 110.5 times the allowed value, while the energy changes by only 0.054%. Reducing the band to 2 mm gives 10.883 Wh/kg at level 7 and fails at level 10 too. Check radial load convergence and contact mechanics before relying on any solenoid ranking. A finer calculation alone cannot settle the real load path.

For the 11% Nb₃Sn toroid, levels 5, 7 and 10 give 14.53, 14.44 and 14.24 Wh/kg. The [3D mesh](../../src/em.rs#L148) refines along the path while keeping only four subfilaments through the pack. The solver resizes the structure at each level. About 34 t of the 35 t increase from level 7 to level 10 comes from compression struts. The independent field-energy discrepancy is 4.29% and the virial discrepancy is 6.25% at level 10. These checks cannot certify local stress, winding manufacturability or a continuous field maximum.

The truss solver sizes some members right up to factored limits. The computed peak bearing stress is about 98.7 MPa against a factored limit of 100 MPa for both full-size designs. Extra current margin does not improve that mechanical margin. FluxLab’s [catalog](../../docs/REFERENCES.md) uses assumed mechanical properties and an analytical critical surface. Validate actual stabilized cable at field, temperature and load, including cooldown and transverse stress. [NIST's 12–16 T strand experiments](https://www.nist.gov/publications/critical-current-measurements-iter-nb3sn-strand-effect-axial-tensile-strain) and [transverse-load measurements on Nb₃Sn cable](https://www.nature.com/articles/s41598-021-86563-x) illustrate the sensitivity to strain and conductor construction.

## A faster search for these toroids

For a decoupled contour toroid with fixed geometry, materials, current and temperature, FluxLab uses fill in [conductor current density](../../src/solver.rs#L394) and [pack mass](../../src/mechanics.rs#L198). The truss and electromagnetic load calculations are independent of fill in this model. One expensive solution therefore gives an entire fill tradeoff at that mesh level.

Let $f_0$ and $g_0$ be the original fill and reported current margin as fractions. For a desired margin $g$, the minimum fill from the electrical constraint is

$$
f_{min} = f_0\frac{1-g_0}{1-g}.
$$

If current capacity is positive, use the largest requirement across the meshes being considered. Enforce the solver's 5–95% fill range and reject requirements over 95%. Check the other constraints with a full run. For winding volume $V$ and conductor density $\rho_c$, the mass change is $V(\rho_c-1500)(f-f_0)$ in kg. The approach would need revision for a load-sharing winding whose stiffness or thermal behavior changes with fill.

| Target current margin | Minimum fill, level 7 | Estimated Wh/kg, level 7 |
|---:|---:|---:|
| 10% | 11.97% | 14.23 |
| 15% | 12.67% | 14.08 |
| 20% | 13.47% | 13.92 |
| 30% | 15.39% | 13.53 |

These are analytical sensitivities of the full-size candidate. Fill values round upward to the nearest 0.01 percentage point. The margin targets illustrate the tradeoff. They are not operating specifications.

## Reproducing the checks

[Mesh results](mesh_checks.csv) contain selected raw solver quantities including mass breakdowns, current margins, numerical residuals and failures. Fractions are unitless. The configurations above can be imported into FluxLab. From the repository root the following command evaluates the higher-margin design using the bundled executable.

```sh
./bin/fluxlab-linux-x86_64 evaluate discoveries/headroom/nb3sn_margin.json
```

The production executable and the release binary used here have SHA-256 `c840897a59642180edffc6b37d38e15b63d579696ff6ebe1380fe856f7e395fb`. Each production run in the table finished at level 7. For the additional checks I called `fluxlab::solver::evaluate(&config, level, true)` directly with unchanged input. The [campaign mesh example](../../examples/campaign_mesh.rs) uses this interface at level 7. The CSV labels the original bonded solenoid as `original_02`. Its diagnostic variant `02_band_2mm` changes only `band` to 0.002 m.

The [campaign report](../REPORT.md) and local note `ENERGY_DENSITY_HEADROOM_ANALYSIS.txt` remain the source of the original benchmarks. The results here come from targeted trials using the existing solver. They establish feasible examples within the model, with no claim of global optimality.

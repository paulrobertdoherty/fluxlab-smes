# Fixed frame under transverse refinement

The [wide winding](wide.json) gives at least **20.2838986 Wh/kg** on each of five finite grids in O2b. The same bars and winding carry all five loads in the specified static model. The limiting additional mass is 25.662 t, just 6.27 kg per frame pin before any other additions. The [loaded frame test](STABILITY.md) finds an instability. The optimistic static score therefore warrants an interface and frame redesign before drawing any engineering conclusion.

## What changed

The [first geometry](CERTIFICATE.md) loses its advantage when its four current paths are resolved into more cells. The cross-section study in [BOUNDS.md](BOUNDS.md) excludes 20 there even for adjustable drives. To avoid assuming every magnetic quadrature cell is a permanent connection, O2b uses **a fixed mechanical mesh and a defined bilinear force transfer**. This is a different load model from both the reference O1 and direct loading at each magnetic cell in O2a. The same Nb₃Sn, 4.2 K, carbon, Ti, safety factors, field allowance, beam rules, boundaries, and excluded equipment in [DOMAIN.md](DOMAIN.md) apply.

[transverse.py](transverse.py) evaluated 4,888 numerical trials using a strength-only work floor on the unprojected loads. Three to eight packs, total build 3.5 to min(6.6, 2n) m, height 0.23–1.12 m, gap beyond the section diagonal 0.012–1.25 m, mirror-symmetric relative drives 0.65–1.14, and grids 4, 8 and 16 were tried. The best four-pack trials tended to the total-build limit. [wide_design.py](wide_design.py) explores four radial partitions, three heights and two sector counts, then ten wider sections and four grades. A pilot gap of 0.01 m and a final pitch of 1.795 m differ slightly. Search scores omit margins and allow resizing. A work floor at the original cells need not bound the projected model. The final dimensions are explicit design choices.

Four circles, centered at z = ±0.8975 and ±2.6925 m, have mean radius 19.015 m, radial width 1.75 m and axial height 0.34 m. Each has 1,000 turns, common fill 0.244, and current 16,694.57 A at the ends or 16,880.25 A inside, same sense. The four path components are disjoint, coaxial and pairwise unlinked. Use 128 beam spans per winding and 128 frame sectors per layer. The diagonal winding envelope, its chord allowance and minimum bend are checked in [wide.py](wide.py).

## Interface, reactions and mass

For a k × k equal-area grid use exact circular kernels, core 0.2235(w+h)/k, equal per-pack current sharing among cells, and no angular quadrature. Compute peak plus surface allowance, gross load, pressure and eccentric moment for each winding on the **unprojected** forces as in [the beam derivation](CERTIFICATE.md). There is no credit for canceling cell forces before checking bearing.

In each sector within a winding, the pin radii are R + w times (−0.5, −0.2, 0.15, 0.5), the pin heights z ± 0.34 m. Split each cell load equally among sectors in cylindrical components. Interpolate linearly between the two radii around the cell and the two heights around it. Use the product of the weights to assign each of four shares. These weights are nonnegative, sum to one and reproduce the original radius and height. They preserve the resultant, all first moments including the eccentric torque, and virtual work against any bilinearly interpolated nodal motion. Such an ideal distributed interface can redistribute loads inside and beyond a winding. A compliant medium that performs this transfer, and its extra stiffness, shear, contact, mass and routing, have not been established. The beams and the pin truss have no common endpoints.

For one layer let F₀,…,F₃ be the radial forces at the four columns, summed in local coordinates over the sectors. There are tensile hoops at columns 0 and 1. With m = 128 their bar forces are F₀ and F₁+F₂+F₃ respectively divided by 2m sin(π/m). Radial compressions per sector from inside out are 0, −(F₂+F₃)/m, −F₃/m. The zero-force connection is also priced. Each vertical column takes the cumulative vertical force below each gap divided by m in compression. Reflection closes the final balance. These formulas establish nodal equilibrium, and summing the bar work recovers the force moment. The code independently checks interval overlap and the signs. There are 2,048 hoop links, 3,072 radial links and 3,584 vertical links in one connected graph, and 512 winding beams.

For each compression force P and length ℓ, use the largest of 100 mm², P/σc, 4P SF ℓ²/(π² E g²) and √(4P SF ℓ²/(πE)) for required area. Here g = h/2, SF = 1.5, σc = 552 MPa and E = 107 GPa. Size once on k = 32. Round the required areas up to whole mm² after a 1.012 factor, and beam depths up to 0.1 mm after a 1.006 factor. Check all installed sections, outer envelope and parallel spacing again on each mesh. Individual member buckling is a different test from frame stability.

| Item | Installed t |
|---|---:|
| Nb₃Sn conductor | 589.742 |
| Matrix | 322.453 |
| Carbon beams | 314.242 |
| Carbon hoops | 214.739 |
| Titanium rods | 366.657 |
| **Total using unrounded components** | **1,807.832** |

## Arithmetic and results

[wide_kernel.cpp](wide_kernel.cpp) implements the [same AGM, trigonometric and field formulas](CERTIFICATE.md) with enclosing binary64 intervals. On little-endian IEEE binary64 with nearest rounding and subnormals enabled, every basic operation and square root is widened by one neighboring representable value in each required direction. Contraction and fast-math are disabled. π lies between the adjacent hex endpoints in the code, which can be checked with the independent Machin interval. The sine remainder through order 23 is below 10⁻²⁴ on [0,1]. Repeated radius and absolute axial displacement pairs reuse a computed interval. Reflection negates Br only. For each receiving cell in the bottom half-stack and each source pack the cache holds four interval coefficients per unit source ampere-turn, M, Br, Bz and M at twice the core. The final 97 rows are the 35 m probe from pole to equator in steps of π/192, with the axis limit evaluated explicitly. Reflection supplies the south. These samples give no bound between probe locations.

[wide_fields.py](wide_fields.py) converts each binary endpoint by its exact integer ratio to outward multiples of 10⁻³². [wide.py](wide.py) uses those intervals for all remaining sums, tests and Cholesky on the four-pack per-turn matrix. The [whole-space field inequality](CERTIFICATE.md) applies on each grid independently. The table below rounds the [interval ledger](wide_certificate.json) for reading.

| k | Stored MWh | Wh/kg | Margin % | Peak T | Rod strength use | Virial error % | Field discrepancy ≤ % |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 32 | 36.669872 | 20.283899 | 19.34 | 16.771 | 0.9881 | 0.0707 | 0.0837 |
| 48 | 36.673914 | 20.286135 | 18.68 | 16.820 | 0.9922 | 0.0354 | 0.0430 |
| 64 | 36.675602 | 20.287069 | 18.40 | 16.840 | 0.9937 | 0.0215 | 0.0266 |
| 96 | 36.676994 | 20.287838 | 18.09 | 16.919 | 0.9949 | 0.0106 | 0.0133 |
| 128 | 36.677552 | 20.288147 | 17.80 | 16.967 | 0.9953 | 0.0064 | 0.0081 |

Diameter 39.938263 m, height 7.167723 m, sampled 35 m field 273.458–273.459 mT. Bearing stays below 59 MPa, strain below 0.000911. Across the five grids the energy range is 0.021% and the peak-field range is 1.17% relative to the minimum. Replaying k = 2, 4, 8, 16 on this hardware fails both energy and member criteria on all four [coarse grids](wide_rejections.json). The finite-grid result supplies no bound on the limit as k grows, no certificate for O1 and no global optimality claim.

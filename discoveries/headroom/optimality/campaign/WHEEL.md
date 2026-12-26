# Five windings with a shared tension ring

**[wheel_fine.json](wheel_fine.json) clears 21.118715 Wh/kg in O2d** using one fixed set of currents, free lengths and cross sections on all five transverse grids. The [certificate](wheel_fine_certificate.json) includes loads, displacement enclosures and forces. Directly joining a beam station to a triangulated compression path, and sharing a carbon ring among the five windings, produces a positive dead-load tangent without relying on cables crossing the center. A serious problem remains at the common vertices of this first version. Two finite-diameter cylinders cannot meet at the acute angles assumed by its pins.

This is a decoupled calculation under [the declared material assumptions](DOMAIN.md), with zero auxiliary mass. The candidate uses a different support graph and more than the O1 limit of 512 total stations. O2d resolves 288 stations per winding, or 1,440 beam spans. The field grid can change without changing the mechanical discretization. No bound for a real machine, continuum limit or optimum follows.

## Fixed geometry and budget

There are five co-directed 1,000-turn circular Nb₃Sn windings at 4.2 K. All have radius 19.29 m, radial width 1.30 m, axial height 0.36 m and conductor fill 0.2088. Moving from the bottom towards the middle, elevations are −2.740, −1.370 and 0 m and currents are 12,893.032, 13,275.291 and 13,349.550 A. Reflect the first two windings above the midplane. Adjacent layers stagger their **mechanical** attachment angles by half a station pitch. The magnetic calculation uses full source circles.

| Installed material or load path | Mass in tonnes |
|---|---:|
| Nb₃Sn | 503.358 |
| Matrix | 336.593 |
| Winding bending beams | 140.358 |
| Titanium transverse ribs | 176.113 |
| Five carbon rims | 68.630 |
| Carbon spokes | 84.519 |
| Carbon inner ring | 82.077 |
| Inclined titanium struts | 344.802 |
| Total before rounding | **1,736.449557** |

The limiting energy allows another **97,129.63 kg** at 20 Wh/kg, or 52,408.19 kg at 20.5 Wh/kg. If devoted entirely to joints, the former is 48.18 kg per vertex or 8.43 kg per frame-bar end. The allowances are alternatives. Power electronics, cryostat, leads, cooling, quench protection, shielding, insulation beyond the matrix and service equipment have no mass allocation.

| k | Stored MWh | Wh/kg | Current margin | Peak T | Smallest certified block lower bound, N/m |
|---:|---:|---:|---:|---:|---:|
| 32 | 36.671584 | 21.118715 | 17.176% | 15.811 | 203072.60 |
| 48 | 36.674404 | 21.120339 | 16.540% | 15.860 | 203105.00 |
| 64 | 36.675564 | 21.121007 | 16.228% | 15.884 | 203118.14 |
| 96 | 36.676509 | 21.121552 | 15.914% | 15.949 | 203128.63 |
| 128 | 36.676885 | 21.121768 | 15.755% | 15.989 | 203132.73 |

Diameter ≤39.929 m, height ≤6.829 m and sampled field at 35 m ≤276.467 mT. Bearing ≤64.763 MPa, rib cut pressure ≤86.256 MPa and modeled conductor strain <0.001. The field-energy discrepancy is ≤0.05636%. The magnetic force-moment error is ≤0.04655%. Even the frame alone without the local stress work is within 9.692% of stored energy. Individual nodal residuals normalized by the maximum generalized load are below 4.2 × 10⁻⁹. The force-moment balance error is below 3.9 × 10⁻¹⁰. All reported limits are finite-grid tests.

Across the five checks, maximum utilization is below 0.985 for beams, 0.983 for rib strength, 0.965 for rib Euler buckling, 0.971 for tension or compression in the frame, 0.939 for strut Euler buckling and 0.183 for reference-gauge buckling. The least tensile force exceeds 3.628 MN. There is no prescribed initial tension. The material constants and limits in [certificate.py](certificate.py) include a tension limit of 1,312 MPa, compression limit of 552 MPa, safety factor 1.5 and concentration factor 1.25. No extra credit for changing materials is used.

## How the load travels

Each carbon bending beam terminates at the same two vertices as its rim span. Its full mass is separate from the axial rim section. Two titanium supports leave each lower vertex for the two neighboring vertices above. They form triangles with the rim bars. Each station also sends a carbon spoke to the inner ring at the same azimuth. The inner ring has twice the station count, nominal radius 10 m and two alternating vertex classes at z = 0. One class accepts spokes from the center winding and both ends. The other accepts spokes from the two intermediate windings. Opposing vertical loads cancel. This redirects part of the rim load into radial tension and constrains ovalization and relative layer motion. All 2,016 vertices belong to one free frame, with 1,440 rim links, 1,440 spokes, 576 hub links and 2,304 compression members.

The [stagger-only trials](zigzag.csv) still buckle in low modes near the desired density. [Independent inner rings](spoke.csv) can move with their windings. [A common ring](shared.csv) connects these movements. [The broader search](wheel_search.py) varies three to six packs, independent widths, heights, axial gaps, radius insets and mirror-paired current ratios, then changes the structural sector count, share of radial force and inner radius. [Inputs](wheel_shapes.json), [screens](wheel_explore.csv) and [shortlist](wheel_shortlist.csv) include failures. Some preliminary columns price internal force-distance work only. Even the column named `protected` is a single-mesh sizing estimate. Only the independent fixed-schedule verifier determines the final mass and eligibility. The [first schedule](wheel_pilot.json) sized through k = 64 failed current margin at [96 and 128](wheel_pilot_rejections.csv). The final winding uses a new common current vector and fill, then replays every resolution.

### Magnetic cells and transfer

[wheel_kernel.cpp](wheel_kernel.cpp) uses [circular.hpp](circular.hpp) to enclose every softened circular contribution in binary64 directed intervals. Exact integer micrometres describe (R,z,w,h). Equal offsets are reused, including vertical reflection with the sign of Br reversed. Even with graded packs there is a single core e = 0.2235 min(w+h)/k. [wheel_magnetic.py](wheel_magnetic.py) accumulates the decoded enclosures in decimal fixed point, tests the pack inductance by interval Cholesky and checks the [whole-space energy inequality](CERTIFICATE.md#enclosing-the-independent-field-energy) with the same source currents at e and 2e. The 97 sampled northern probe latitudes include the pole and equator. Reflection covers the southern ones. The maximum between samples is unknown.

A winding is a supported bending beam with bonded internal ribs. At each azimuth the longitudinal cell forces projected onto each radial or axial half-section are summed from its free edge to the center. The ribs carry these signed cut forces, with independent titanium sections charged even if the force reverses. The integrated signed rib work exactly restores the difference between the cell force moment and the moment of the centerline resultants. The code checks this identity. Rib pressure divides the largest force at a cut by its full annular contact area, using the smallest radius for the radial area. No pressure relief is applied to the standard gross bearing check. Each solid circular rib pays for half the corresponding dimension, with cantilever effective length twice that distance in both Euler and reference-gauge tests. No rib stiffness is used to stabilize the global pin frame.

The beam uses the [distributed gross load and eccentric torque](CERTIFICATE.md) with an additional gross load times a 3 mm registration allowance. The full finite displacement solution must locate the common station within that allowance of the magnetic reference position. The largest discrepancy is below 23 μm. The beam and ribs are local sections constrained to the station, without extra free joint coordinates. The model checks their peak demands, with no credit for carbon under axial compression. Material volumes of overlapping ideal sections are added. Bond shear, local stress concentrations beyond the stated factor, interference with conductor turns and contact mechanics need a solid model.

### Solving compatibility

[wheel_fit.py](wheel_fit.py) uses the symmetric dead loads to choose a rated geometry, rim/spoke sharing and a common stress-free shape. The five circles and two hub vertex classes are stored in `rest_rz_um`. A bar row gives endpoint classes, signed half-steps and area in tenths of a square millimetre. A single interval calculation covers a given angular orbit. The free length L₀ follows from the endpoints and angle, without independently tuned cable tensions. The reversible constitutive law is N = EA(L/L₀ − 1), with positive N required in the carbon and negative N in each titanium strut. E is 164 or 107 GPa respectively. All actual forces are solved again on each mesh. Every piece pays for the greater of its free length and all five loaded lengths. One installed mass is divided into each stored energy.

[wheel_equilibrium.py](wheel_equilibrium.py) uses reflection in azimuth and height to retain seven independent coordinates, the two lower (r,z) pairs, the middle radius and two hub radii. The per-sector potential sums EA(L−L₀)²/(2L₀) less work of the imposed magnetic loads. For a bar vector D x, the gradient contribution is (N/L) DᵀD x and the derivative is (N/L) DᵀD + (EA/L³) (DᵀD x)(DᵀD x)ᵀ. Both the linearized equation K₀u = F and full nonlinear equilibrium are enclosed.

Let g be the nonlinear residual, R a decimal approximation of the inverse derivative and X a box about the approximate solution y. If b = ‖I−R g′(X)‖∞ < 1 and ‖R g(y)‖∞/(1−b) is smaller than the radius of X, the map x ↦ x−R g(x) is a contraction into X. R is nonsingular because R g′ is. The returned enclosure therefore contains an exact solution for each admissible load in the interval box. Every individual equilibrium equation, including tangential forces, is checked independently after expansion. The linear and nonlinear coordinates differ by at most 63 μm at the five rated loads.

### Loaded frame verification

[tangent.py](tangent.py) uses the [interval witness method](BRACED.md) at every equilibrium. The longitudinal tangent input is L dN/dL = EA+N, exactly consistent with the free-length law. The actual geometric term includes compression. Use the phase at the **physical** azimuth of each node, including the half-step offset. Conjugate harmonic pairs, two midplane parities, and the translation gauges cover all 6,045 nontranslation real coordinates. Even at Nyquist the full complexified test suffices. [All 1,450 blocks](wheel_fine_modes.csv) have a positive certified lower bound. The normalization is per sector on independent parity coordinates. These are stiffness values, with no mass matrix or frequency claim.

An independent Cartesian assembly without parity reduction gives a minimum above 124,948 N/m on the full-meridian norm. A direct sum over all 26,214,400 ordered source and receiver pairs on k = 32 agrees in magnetic energy to within 10⁻⁵ Wh and in all resultant components to within 10⁻⁴ N. The [sampled ramp](wheel_fine_ramp.csv) remains positive at the nonzero sampled current fractions, from 0.01 through 1, for the fixed fine-grid force pattern scaled by current squared. At zero load the axial-bar graph has at most 5,760 independent length constraints on 6,048 coordinates. Thus even after six rigid motions it has at least 282 mechanisms. The numerical zero-load eigenvalue near −0.00007 N/m is consistent with roundoff. Auxiliary support for assembly and unloading is unresolved.

### Remaining physical questions

[The routing audit](wheel_fine_routing.json) tests all 6,995,376 nonincident pairs of circular spoke and strut envelopes on every rated grid and at rest. Distant angular intervals are separated by an analytic radius bound. For near pairs a numerical vector proposes a separating plane. The interval proof checks its projection on all four endpoint differences against both radii. The smallest certified surface gap is 35.41 mm. Belts and winding joints are separate sections. Where two struts share one pin the straight-cylinder construction is problematic. Divergence at both ends would require trimming as much as 91.8% of a strut length in total to separate its circular section from the other arm. This motivates testing an explicitly separated fork.

The free rim radius is 19.141329 m. Its approximately 149 mm expansion implies about 0.777% hoop strain. Bonding the conductor to that motion exceeds the 0.25% limit. The declared decoupled conductor test instead uses local bending and bearing. Slip, take-up or a mechanically independent winding support needs to be demonstrated throughout charge and discharge. The fully energized test freezes Cartesian magnetic forces during perturbations. It excludes the magnetic tangent, joint rotations, unloading mechanisms, dynamic response, fatigue, fabrication errors, thermal contraction and quench. No practical or safety certification follows.

## Reproduce the check

From the [campaign environment](README.md#local-reproduction), with assertions enabled, use the existing fixed input directly.

```bash
python3 -B "$d/wheel_verify.py" wheel_fine
python3 -B "$d/wheel_routing.py" wheel_fine
python3 -B "$d/wheel_check.py" wheel_fine
```

The verifier rebuilds missing field caches. [wheel_check.py](wheel_check.py) tests the first grid by full pair summation, checks the expanded complex Cartesian tangent on all grids and samples a fixed-field-shape ramp. The latter is numerical. To regenerate the candidate use the following command before verification.

```bash
python3 -B "$d/wheel_fit.py" wheel_fine --m 288 --hub 10 --share .84 --gain 1.03
```

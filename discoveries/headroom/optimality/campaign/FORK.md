# Five-ring O2d frame with split struts

The [H100 follow-up](../../gpu/o2d/H100.md) applies these checks to two designs above 21 Wh/kg. The 288-sector design below is the comparison baseline.

**[wheel_fork.json](wheel_fork.json) delivers at least 20.78058 Wh/kg in the loaded, decoupled O2d model.** One 1,764.732 tonne assembly passes [five transverse resolutions](wheel_fork_certificate.json) including nonlinear compatibility and [1,450 interval stiffness tests](wheel_fork_modes.csv). It has **68.876 tonnes** of headroom at 20 Wh/kg and **24.154 tonnes** at 20.5 Wh/kg, using the lowest stored energy. This is a numerical design with interval bounds under [the study rules](DOMAIN.md). It does not establish that the magnet can be built or operated.

The [earlier uniform stack](WHEEL.md) scored higher, but two solid struts would occupy much of the same space near each pin. Here the two directions pass on different radial tracks. The mass includes the fork crossheads. At all tested loads the exposed strut and spoke bodies are disjoint. The most important outstanding issue is how to transmit load while allowing about **151 mm of radial motion** without stretching the Nb₃Sn winding.

## Fixed hardware

All five coils have 1,000 turns, the same circulation and conductor volume fraction 0.2698. The heights below are at the magnetic reference position. Dimensions in [the input](wheel_fork.json) use integer micrometres except as indicated by field names. The fit records the radius of the inner ring as 12.5 m. Its common free radius is 12.402534 m.

| Coil pair | z (m) | Radius (m) | Width × height (m) | Current (A) | Free radius (m) |
|---|---:|---:|---:|---:|---:|
| Outer | ±2.518 | 19.305 | 1.285 × 0.340 | 13,224.054 | 19.154474 |
| Intermediate | ±1.219 | 19.351 | 1.190 × 0.340 | 12,895.538 | 19.200115 |
| Center | 0 | 19.389 | 1.110 × 0.340 | 12,405.579 | 19.237819 |

| Installed item | Tonnes |
|---|---:|
| Nb₃Sn at 4.2 K | 574.135 |
| Matrix | 274.212 |
| IM7/8552 winding beams | 139.766 |
| Ti-6Al-4V transfer ribs | 142.836 |
| IM7/8552 rims | 93.714 |
| IM7/8552 spokes | 53.116 |
| IM7/8552 inner ring | 83.465 |
| Ti-6Al-4V inclined struts, including both legs of each fork | 374.554 |
| IM7/8552 crossheads | 28.933 |
| **Total before rounding** | **1,764.731889** |

There are 288 mechanical stations per winding and 576 inner-ring vertices. The resulting 1,440 winding spans exceed the separate O1 cap. There are 1,440 spokes, 3,456 individual compression legs and 2,016 circumferential links. All five grids use the same hardware, free lengths, currents, fill and nominal load lines. The verifier charges the greater of each member's free length and its longest loaded length. If entirely spent on connections, the 20 Wh/kg reserve would allow an extra 34.16 kg per vertex or 4.98 kg per frame member end. These are alternative allocations. The score includes zero auxiliaries. Terminations beyond modeled crossheads, insulation beyond the matrix, interconnects, leads, cryostat, cooling, shielding, protection, power electronics, installation, take-up hardware and commissioning supports remain outside it.

## Verification at full current

| k | Stored MWh | Wh/kg | Current margin | Peak T | Lower stiffness bound (N/m) |
|---:|---:|---:|---:|---:|---:|
| 32 | 36.672158 | 20.780583 | 16.893% | 16.680 | 183,106 |
| 48 | 36.674348 | 20.781824 | 16.326% | 16.721 | 183,131 |
| 64 | 36.675261 | 20.782342 | 16.023% | 16.744 | 183,142 |
| 96 | 36.676011 | 20.782766 | 15.729% | 16.766 | 183,150 |
| 128 | 36.676311 | 20.782936 | 15.577% | 16.777 | 183,153 |

* Diameter ≤39.940 m, overall height ≤6.366 m, maximum sampled field at 35 m ≤273.847 mT. The 97 probe latitudes use reflection. No bound between samples is claimed.
* Bearing ≤70.607 MPa, maximum rib cut pressure ≤89.467 MPa, modeled conductor strain ≤0.001089. The largest field-energy discrepancy bound is 0.04924%. The complete virial discrepancy is below 0.04085%, and the frame-only value stays below 9.400%.
* The smallest carbon tension exceeds 2.8728 MN. Utilization is below 0.9824 in carbon frame members, 0.9748 in titanium strut strength and Euler buckling, 0.9842 in beam bending, 0.9882 in rib stress, 0.9765 in rib buckling and 0.9618 for the crossheads. This follows the study's SF 1.5 and SCF 1.25 conventions for nominal bar limits and winding loads.
* The [nonlinear solution](wheel_equilibrium.py) has relative nodal residual <2.1 × 10⁻⁹ and relative force-moment residual <3.6 × 10⁻¹⁰. Linear and finite displacements differ by at most 0.426 mm. The largest loaded offset from the reference stations is below 0.018 mm, against the 3 mm eccentricity already included in beam sizing.
* The lowest interval bound in the reduced coordinates occurs at harmonic 1, odd midplane parity. Both parities and harmonics 0–144 are checked on each grid after suppressing the translations. These are bounds on the quadratic forms in their stated coordinates. Changing the normalization of the coordinates changes the numbers.

The [independent numerical check](wheel_check.py) directly summed all 26,214,400 ordered cell pairs at k = 32. It obtained 36,672,157.931827 Wh and agreed on the pack force components to within 0.000009 N. The expanded complex Cartesian matrices had minimum eigenvalues of 115,197–115,229 N/m after removing translations. The [sampled ramp](wheel_fork_ramp.csv) also gave positive loaded stiffness and the correct force signs from 1% to 100% current with frozen magnetic shape. This test does not establish continuous stability under a changing field.

At zero current the ideal pin frame is unprestressed. It has 21m translational coordinates and only 20m independent axial constraints at best, counting the two parallel legs as one. At m = 288 this gives at least 282 infinitesimal mechanisms after excluding six rigid motions. The energized tangent includes geometric stiffness under fixed Cartesian loads. It omits displacement derivatives of the magnetic forces. Handling at zero, dynamic stability, thermal contraction and quench remain open.

## Load transfer and clearances

The [shared-ring calculation](WHEEL.md#how-the-load-travels) gives the magnetic kernel, local winding model, displacement equations and tangent construction. This design uses those equations with two changes.

1. [Titanium ribs](wheel_joint.py) have eight steps from each free edge to the common beam station. The maximum running section force in each step includes the incoming half cell. At every step the minimum section must also pass the full peak load and whole cantilever effective length in the Euler and gauge checks. Each rib still pays for half the corresponding pack dimension. Its integrated stress work accounts for the difference between the cell and station force moments.
2. In every triangular bay one diagonal stays centered. The other becomes two parallel legs, each with half its area. Displace both ends by the same ±182 mm vector along the radial direction at the diagonal's midpoint azimuth. In the model each rigid end fitting translates with the common vertex. Length, extension and rate are unchanged by a constant translation. The forces and tangents add back to the original diagonal and the net offset couple cancels. **Each half-area leg passes its own Euler test** over the full length. The crosshead pays for both arms, section width limited by the inner pitch, and thickness 121.37, 81.23 or 15.71 mm from the outer pair to the center. The [section check](wheel_joint.py) sums the simultaneous end loads on each half. Along an unloaded span the moment is affine and its norm is bounded by the two end values. The combined bending and direct normal stress check includes the concentration factor. Rotation of the fittings, local shear, cutouts, bearing at individual fasteners and three-dimensional stresses within a socket remain unmodeled.

The [routing verifier](wheel_split_routes.py) uses outward-rounded projections of the segment endpoints on separating axes and a distance bound for remote sectors. The [free and five energized states](wheel_fork_routing.json) cover 4,896 spoke and strut capsules, or 11,982,960 unordered pairs per state. The lower gap bounds are **67.86 mm** between independent members, **13.71 mm** between opposing diagonals and paired branches all the way to their attachment faces, and **38.23 mm** between other incident members outside the sockets. The last test reserves 160 mm at strut ends, 320 mm at the spoke rim and 460 mm at the hub. None of this length is subtracted from the mass or buckling calculation. The continuous belts, internal ribs and winding sections share material envelopes by model assumption. The test gives no clearance claim inside those envelopes or for the joint hardware.

## Conductor motion

The [motion diagnostic](wheel_fork_takeup.json) rules out direct bonding to an initially circular, strain-free rim. Even the outermost radial lane would stretch more than 0.760%, well beyond 0.25% before adding bearing strain. Each turn needs approximately 0.946–0.950 m of extra circumference during energization.

There is a possible geometric way to store that length. A lane at radius ρ with remaining radial travel D can follow a vertical sine wave of amplitude A and m = 288 cycles, with zeros at the stations. Its length divided by 2πρ is the mean of √(1 + q² cos² θ), where q = m A / ρ. The mean increases continuously from one and is at least 1 + q²/4 − 3q⁴/64 by the Taylor lower bound. Thus for every lane the amplitude can be chosen to give length 2π(ρ + D) exactly. [The calculation](wheel_takeup.py) bounds this over all radii between free and nominal. The required amplitude is at most **12.53 mm**. A curvature upper bound of √(1 + m²q²) / ρ gives bending strain below 0.000141 for 0.1 mm strands. Differentiating the length condition at fixed D bounds the radial slope of A by q/m because the mean is convex in q.

A vertical window up to 370.58 mm including a projection allowance would leave at least 6.95 mm between the enlarged circumscribed envelopes along synchronized linear interpolation. This is a **kinematic length check**. It does not solve the guide forces, contact, strand packing, slip, friction, field distribution on the undulating paths or their fatigue. The magnetic verifier still uses flat circles at the operating point.

## Reproduce

Use [the campaign environment](README.md#local-reproduction) with assertions enabled. These commands start from the fixed input. The first one regenerates missing kernel tables.

```bash
python3 -B "$d/wheel_verify.py" wheel_fork
python3 -B "$d/wheel_split_routes.py" wheel_fork
python3 -B "$d/wheel_check.py" wheel_fork
python3 -B "$d/wheel_takeup.py" wheel_fork
```

For a fresh numerical fit, first run the command below. The [fit table](wheel_fork_fit.csv) includes an unsplit comparison only. Use the [fixed certificate](wheel_fork_certificate.json) for the actual score.

```bash
python3 -B "$d/wheel_fit.py" wheel_fork --source wheel_graded_input --m 288 --hub 12.5 --share .735 --gain 1.018 --split
```

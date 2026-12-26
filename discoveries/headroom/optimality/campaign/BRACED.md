# O2c fails three independent tests

The [static schedule](braced.json) clears the original static sizing inequalities at 20.010402–20.014593 Wh/kg. It fails the [loaded frame test](STABILITY.md) even with all 60,416 ties at exactly the intended 1 MPa tension. Displacement compatibility also breaks that assumption, and the centerlines intersect.

## A negative mode at every resolution

| Transverse k | Minimum stiffness in harmonic 1, odd midplane parity, N/m |
|---:|---:|
| 32 | [−121749.92082, −121749.90142] |
| 48 | [−122820.15084, −122820.13007] |
| 64 | [−123256.65896, −123256.63721] |
| 96 | [−123606.25612, −123606.23298] |
| 128 | [−123742.26582, −123742.24167] |

The units refer to energy curvature per sector divided by the squared norm of the **independent half-meridian** coordinates. Using the full meridian norm divides these values by two. The sign is independent of normalization. This harmonic tilts and distorts the assembly. Horizontal translations have even parity and cannot remove this direction.

[tangent.py](tangent.py) first uses the signed force and EA lower bounds of the [static certificate](braced_certificate.json). In the quadratic form of [STABILITY.md](STABILITY.md) the coefficients of N and EA are both nonnegative for any displacement. It checks these bounds again at each resolution. The [130 comparison blocks](braced_modes.csv) have 129 rigorous positive lower bounds. The exceptional block requires [separate enclosures](braced_exceptions.csv) with the actual forces. A failure of the lower comparison alone would be inconclusive.

For an endpoint at angular coordinate θ use a local cylindrical amplitude times exp(i k θ) rotated to the global frame at θ. Reflection in azimuth combined with conjugation makes the Hermitian block real in the basis (radial, i tangential, axial). The real and imaginary parts of a general coefficient vector in this basis are independent copies. The zero and Nyquist harmonics split into real radial/axial and tangential subspaces with the same combined spectrum. Midplane reflection p = ±1 maps a lower amplitude (x,iy,z) to p(x,iy,−z). After taking the real part, reversal of the sector angle, endpoint swap and midplane reflection all give the same energy. This permits adding the whole tie group area once. Primary bars are entered individually. The translation gauge fixes the first vertical amplitude at (0,−1) and the first radial at (1,+1). Counting conjugate copies gives 12,285 independent real coordinates. [check_modes.py](check_modes.py) independently sums all directed images as complex Cartesian endpoint maps and checks the projections and translation kernels at ten harmonics.

For each symmetric interval matrix B the numerical eigensolver proposes a shift and a vector. All subsequent tests use integers. An approximate triangular factor L in units of 10⁻¹⁶ gives an exact product in units of 10⁻³². The smallest lower diagonal of B − LLᵀ less its row sum of absolute off-diagonal upper bounds is a lower eigenvalue bound because LLᵀ is positive semidefinite. An interval Rayleigh quotient on the proposed integer vector gives the upper bound. The earlier numerical fit had removed one row in both parities before projection, which altered the parity without a translation. [brace_fit.py](brace_fit.py) now splits the full matrix first. The archived design is unchanged.

## Installation and finite displacement

[elastic.py](elastic.py) uses the [enclosed magnetic forces](braced_loads.json) at their midpoints. These are numerical checks. Each of 32 independent displacement coordinates belongs to a radial or axial component of a lower node. The upper half follows by reflection. Axisymmetry and the reversal pairs ensure vanishing tangential load. For each bar, D maps these positions to the relative Cartesian endpoint vector, and L is its length at installation. The signed trial stress is σ₀ + E ΔL/L. The linear model uses the initial length gradient, the finite model the Euclidean length at the displaced coordinates. Both solve internal minus external force equal to zero. The unilateral tests set compressive carbon forces to zero. Titanium remains bilateral to expose reversals and overloads.

Two assembly scenarios bracket the interpretation of 1 MPa. With all primaries initially stress free, the tie prestress is an installation load. Removing the jig at zero current already slackens 53,504 ties. In the second scenario the least complementary-energy primary reactions balance the initial forces exactly in the signed model. Even that fictitious installation requires some compressed hoops. Both scenarios test signed and tension-only carbon at full current.

| k | Slack ties with free primaries, finite | Ties above 1,312 MPa | Peak tie MPa | Worst Euler ratio |
|---:|---:|---:|---:|---:|
| 32 | 14,592 | 768 | 1,505.68 | 157.47 |
| 48 | 15,104 | 768 | 1,516.16 | 163.01 |
| 64 | 15,104 | 768 | 1,520.83 | 165.41 |
| 96 | 15,616 | 768 | 1,523.29 | 166.78 |
| 128 | 15,616 | 768 | 1,524.01 | 167.22 |

See [all 41 cases](braced_elastic.csv) for exact numerical output and [member forces and displacements](braced_displacements.json) for the orbit order. The fully signed linear tests require 14,592 added ties in compression. At k = 128 the unilateral finite solution with free primaries needs about 5.70 GPa more installation tension in the worst shortening tie to keep it just taut at **that displacement**. This exceeds allowable stress even before a new equilibrium is sought. Retensioning after deformation to the nominal 1 MPa instead requires individual reference length changes up to roughly 236 mm. The finite equations converge to saddles with negative reduced stiffness. They describe force redistribution at equilibria, with no claim of a stable reachable loading path or unique solution. These are fixed magnetic dead loads. Field feedback, slip and gross buckling after loss of stability are outside the calculation.

## Routing and mass

[clearance.py](clearance.py) checks all pairs involving at least one brace. It minimizes distance over two finite segments using the four boundaries and the interior stationary point. Rotations give multiplicities, with half multiplicity for a self-diameter. Shared pins are excluded and coincident members tallied separately. At 10⁻⁸ m numerical tolerance, [the survey](braced_clearance.json) finds 7,131,520 nonincident brace pairs with overlapping circular envelopes, including 6,984,960 centerline intersections. A further 768 ties coincide with rods. One exact crossing follows even without numerical tolerances. At station 0 the chords from sector 0 to 43 and sector 1 to 44 lie on the same circle and their endpoints alternate. Up to 42 ties meet at one pin. The longest spans 39.78 m.

[At the limiting k = 32](braced_budget.csv), 953.107810519 kg is 3.8573405485% of the 24,708.936 kg brace mass. Spending the entire allowance on just one item permits 232.69233655 g per frame pin, 15.77575163 g per tie or 7.88787582 g per termination. These budgets cannot be combined. There is also no physical connection from the 512 bending beams to the pins. The projection in [WIDE.md](WIDE.md) preserves virtual work for the postulated interpolation but supplies neither shear hardware nor its stiffness.

## Reproduction

Run from the repository root in the [campaign environment](README.md#local-reproduction), with assertions enabled. Each command below writes its own output files except the regression check.

```bash
python3 -B "$d/braced.py"
python3 -B "$d/tangent.py"
python3 -B "$d/check_modes.py"
python3 -B "$d/elastic.py"
python3 -B "$d/clearance.py"
```

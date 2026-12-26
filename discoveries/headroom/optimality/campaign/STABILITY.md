# Equilibrium and frame stability

The two direct frames clear the adopted static member tests. **Both have negative tangent stiffness in an additional pin-frame test.** For the wide frame, even an optimally distributed set of initially unloaded direct braces using titanium and tension-only carbon cannot retain 20 Wh/kg under this test. The result limits a particular repair strategy. A frame that shares load with the winding, has more support lines, changes the original areas or axial forces, or has flexural joints needs a new calculation.

## Model of the extra test

Take the rounded [O2a](CERTIFICATE.md) and [O2b](WIDE.md) equilibria. Retain positions, loads, areas and forces. Hold the loads fixed in Cartesian space while perturbing the frame. Use straight, initially stressed axial bars with longitudinal tangent EA/ℓ. E is 164 GPa for carbon and 107 GPa for titanium. For a displacement difference v across a bar with unit axis n, tension-positive force N and length ℓ, the second variation is

    Q = ((EA − N)(n·v)² + N |v|²) / ℓ.

Indeed, the first and second length variations are n·v and (|v|² − (n·v)²)/ℓ. Applying the chain rule to the stored energy gives Q. The external dead loads have zero second variation. Nonnegative total Q in every direction is necessary. Passing this test alone would leave the magnetic tangent, coil stiffness, bending and slip at connections, contact, local crushing, nonlinear buckling and fabrication tolerances unresolved. The original member Euler checks are still required. This is a *separate* mechanical sensitivity, with no assumed help from the winding beams.

## Why a few light diagonals are insufficient

| Rounded frame | Pins | Axial bars | Internal infinitesimal mechanisms, at least | New bars in a tetrahedral split | Added Ti at 100 mm² | Negative twist after addition, TJ or less |
|---|---:|---:|---:|---:|---:|---:|
| Four rings, 2 × 2 | 4,096 | 7,680 | 4,602 | 11,264 | 3.728 t | −106.04 |
| Wide, 32 × 32 | 4,096 | 8,704 | 3,578 | 14,080 | 7.320 t | −37.38 |

Each axial constraint removes at most one degree of freedom. Subtract six for rigid motions. The count concerns the pin framework alone. One way to remove the mechanisms of the unloaded geometry is to use all missing positive-coordinate edges of each radial, vertical, angular cell, including the face and body diagonals. For every permutation of the three coordinate steps, the monotone path from one corner to the opposite gives a tetrahedron. The scalar triple product has magnitude Δr Δz r sin(2π/m) with r one of the two radii and m the sector count. It is nonzero. The tetrahedra are connected through shared triangular faces, including across the periodic seam. Fixing one tetrahedron thus fixes the entire framework to first order.

This construction still fails a loaded twist. Put u = (−1)ʲ r eθ on vertical layer j. In-plane bars have zero linear extension. Their geometric contributions equal the horizontal stress work H = Σ r Fᵣ by equilibrium under horizontal dilation. Vertical compressions C, summed over the sectors of each column and gap, give

    W = H − 4 Σ C r² / Δz < 0.

Only new bars crossing a layer and a sector contribute. Each adds EA (2 rᵢ rⱼ sin(2π/m))² / ℓ³. With 100 mm² braces the test still fails on every credited grid. [braces.py](braces.py) gives [interval values](brace_sensitivity.csv). This single twist would require at least 365.95 mm² uniform Ti on the round frame and 198.02 mm² on the 32 × 32 wide case.

There are worse displacement directions. [modes.py](modes.py) decomposes the periodic quadratic form into angular harmonics. It removes a translation by fixing one z coordinate at harmonic zero and one radial coordinate at harmonic one, after checking the translation null vectors. The [numerical scan](frame_modes.csv) finds the two-lobed mode most demanding in both the one-way and mirrored splits. Even the mirrored split of uniform Ti sections would need about 5,819 t on the round frame and 1,055 t on the wide frame at grid 32. Those oversize areas illustrate poor leverage and have no routing claim. The proof below does not rely on these eigenvalues or uniform areas.

## All possible direct braces on the existing pins

Allow any number of unstressed straight members joining existing distinct pins, including long cross-frame chords, without collision, minimum size, Euler or joint penalties. Retain the original loaded bars unchanged. There are no new nodes, prestress, external supports or load redistribution. Let a test motion on sector j, station a be

    u(a,j) = exp(i k θⱼ) Rz(θⱼ) uₐ,     θⱼ = 2πj/m.

Take its real and imaginary parts as separate displacements. The integer patterns and harmonics in [round](motions_round.json) and [wide](motions_32.json) are a finite list of tests. No completeness of this list is required. Sum the installed Q over all patterns and both parts to get W < 0. For an added bar with vector d and length ℓ the contribution per kg is bounded by

    (E/ρ) Σ |d·Δu|² / ℓ⁴.

If a carbon tie can only take tension, use both signs of each displacement and average. At zero initial load only one sign can activate its axial stiffness, giving half this bound. Ti is given full bilateral stiffness. The total additional mass has to be at least −W divided by the largest per-kg contribution of *any* edge. This proof makes no symmetry assumption about the proposed repair.

[brace_search.py](brace_search.py) heuristically selects useful motions by alternating an LP and negative eigenvectors. [brace_bound.py](brace_bound.py) independently evaluates the saved integers. Rotating both endpoints changes the complex projection by a unit phase. Exchanging endpoints permits sector steps from 0 to m/2, so all 8,386,560 unordered pairs are represented in 32,888 round or 66,032 wide tests including duplicates at the half-turn. The code uses [outward intervals](interval.py) for the installed work. For each possible addition with step angle φ the projection in local coordinates is

    (rᵢ−rⱼ cos φ, −rⱼ sin φ, zᵢ−zⱼ) · uᵢ
      + exp(i k φ) (rⱼ−rᵢ cos φ, rᵢ sin φ, zⱼ−zᵢ) · uⱼ.

Coordinates are integer micrometres. Trigonometric arguments are reduced to octants and bounded by Taylor intervals. Each sine and cosine times T = 10¹⁴ is checked within one unit of its integer. Write R for the largest radius bounding |z| as well, U for the maximum absolute integer motion component. Each dot product scaled by T has error ≤2RU and magnitude ≤5TRU per real or imaginary part. After the extra complex multiplication the error per part at scale T² is at most (2+4+10)TRU. The code uses 24TRU. A lower bound for Tℓ² is

    T((Δr)²+(Δz)²) + 2 rᵢ rⱼ (T − cos_integer − 1).

The resulting rational upper estimate of squared projection divided by squared length squared is converted to per-square-metre units. The mass floors round down and scores up in [brace_bounds.csv](brace_bounds.csv).

| Fixed frame | Extra kg available at 20, upper | Ti only, required kg / score cap | Ti and unilateral carbon | Optimistic bilateral carbon allowed |
|---|---:|---:|---:|---:|
| Round | 130,661 | 150,460 / 19.787 | 69,738 / 20.688 | 34,869 / 21.103 |
| Wide, 32 × 32 | 25,663 | 86,686 / 19.356 | 40,178 / 19.843 | 20,089 / 20.061 |

The wide assembly must work on all five grids, so failure on 32 alone excludes the stated repair. A cap above 20 leaves a question open. No lower bound here certifies that adding that much material would suffice. The most useful next change is to make the load interface and the frame participate together in a displacement-compatible solve and reoptimize the geometry and initial stresses.

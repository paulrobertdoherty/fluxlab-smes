# What topology can tell us about the four-bundle magnets

The [optimization study](campaign/README.md) separates existence, search and certification. Two results from the [bundle study](../bundle_sweep/README.md) help decide where to search next.

* The eight-wrap and ten-wrap windings lie in distinct classes of closed, disjoint curves. A continuous shape optimizer that preserves separation needs a separate start for each.
* With the present local load transfer fixed, even an ideal redesign of the remaining axial truss falls short of 20 Wh/kg for both magnets. Changing the winding or the way it delivers forces to the structure reopens the question.

## Does a best design exist?

Consider a finite list of winding families, circuit choices, integer counts and candidate support graphs. Within each branch let x contain finitely many real geometry, electrical and structural variables in closed bounded intervals. Impose continuous equations and non-strict inequalities. This includes equilibrium if the node coordinates, applied loads and member forces are continuous functions of x and active members have lengths bounded away from zero. Encoding a member as present or absent is a discrete choice.

Each feasible branch is a closed subset of a compact box, hence compact. If energy and mass are continuous there and mass is bounded below by a positive constant, their ratio is continuous. Every nonempty branch therefore attains a maximum by the [extreme value theorem](https://leanprover-community.github.io/mathlib4_docs/Mathlib/Topology/Order/Compact.html#IsCompact.exists_isMaxOn). Given at least one feasible branch, take the largest of the finitely many branch maxima. This proof allows disconnected families and ties. It supplies no numerical optimizer.

This is a conditional proof for the stated mathematical model. The [path code](../../../src/shapes.rs) rejects equality at the bend threshold. For example, a constraint r > r₀ could exclude the best limiting radius if performance strictly improves as r decreases toward r₀. Replacing it by r ≥ r₀ + δ for a specified positive clearance changes the design space. The [truss code](../../../src/truss.rs) also selects local attachments and sizes members for buckling after a linear solve. Optimizing physical member sizes and connectivity directly would require a separate comparison with that algorithm. Neither continuity of its returned score nor exact feasibility of a reference magnet has been verified in Lean.

An unrestricted continuum of possible layouts requires a different compactness argument. Ever finer material patterns can make a sequence of best discrete designs fail to approach a manufacturable layout. [Bourdin's analysis of filtering](https://doi.org/10.1002/nme.116) proves existence for a particular regularized problem. A coupled magnet and support model would need its own proof.

## Why the winding classes differ

For the two saved inputs [4 × 8](../bundle_sweep/g2011_128.json) and [4 × 10](../bundle_sweep/g2043_128.json), let n be the wrap count. In the [centerline equations](../../../src/shapes.rs), the azimuth is t and the poloidal angle of bundle i is θᵢ = nt + iπ/2. The four closed centerlines represent winding packs. The model omits the physical interconnects between series bundles.

In a top view, with u = cos θ, the radius is 17.7708 + 1.5u + a(4u³ − 3u) metres, where a ≈ 0.010841. Its derivative with respect to u is at least 1.5 − 3a > 0. The height is sin θ times 1.5 + 0.04u − 0.02(4u² − 1), whose second factor is positive on [−1, 1].

Two different bundles cross in projection exactly when θᵢ = −θⱼ modulo 2π. There are 2n such crossings per pair. At each one, the upper strand has positive sine and decreasing radius, and the lower strand has increasing radius. All crossing signs agree. The [half signed crossing sum](https://www.math.purdue.edu/~otsymbal/MA%2059500%20%28Spring%202024%29/MA59500_LectureNotes/Lecture%2037.pdf) gives absolute linking number **8 or 10** for each of the six pairs. A numerical check with the stored level-10 polylines projected onto (x + 0.01357z, y − 0.03985z) also gave 16 or 20 crossings of like sign per pair.

The linking number cannot change while the closed curves remain disjoint under continuous deformation. Distinct coaxial circles in parallel planes have linking number zero. Seeding such a stack explores a different possibility. Linking alone cannot predict specific energy or distinguish all layouts. Changing the routing of leads or joining bundles into a single path changes which curves the argument covers.

There is also a representation limit. The current `curve_3d` centerline uses four Fourier harmonics per Cartesian coordinate. The two contour controls use the eighth or tenth harmonic in height alone, with additional higher harmonics. A search over the current `curve_3d` coefficients cannot reproduce these parameterized paths. Keep the toroidal controls alongside the general curves in a comparison.

## A bound that holds across global truss layouts

Hold the winding, beams, local attachments, loaded station positions and forces, stored energy and material allowables fixed for one mesh. Allow **any** free-standing network of straight pin-jointed axial members between these stations and any unloaded internal nodes. Assume exact force balance at each node, no external anchors, carbon ties in tension and titanium struts in compression. Ignore extra mass for buckling, joints and geometric restrictions to obtain an optimistic bound. This argument uses the [virtual work principle for trusses](https://www.geometrie.tuwien.ac.at/geom/ig/publications/optimal/optimal.pdf).

For the forces F applied to the global truss at positions (x, y, z), define H = Σ(x Fₓ + y Fᵧ) and Z = Σ z F_z in joules. These are force times distance sums, independent of the new global truss layout. They need not equal the magnetic energy.

For a bar of length ℓ, direction d and signed axial force N (positive in tension), its contributions to H and Z are Nℓ(dₓ² + dᵧ²) and Nℓd_z². To see this, multiply the force balance at each end by its coordinate and sum. The two internal forces are opposite, so the coordinate difference supplies the projected bar length. Only applied loads remain on the other side of the equation.

Each squared direction factor lies in [0, 1]. Hence total tension force times length is at least max(H, 0) and total compression magnitude times length is at least max(−Z, 0). Each member needs area at least |N| divided by its allowable stress. The [study materials and sizing rules](../../../src/truss.rs) give 1,312 MPa in tension from the carbon strain limit and 552 MPa in compression from titanium strength divided by 1.5. Thus, in SI units,

    global truss mass ≥ (1570 / 1,312,000,000) max(H, 0)
                      + (4420 /   552,000,000) max(−Z, 0)
    assembly mass ≥ fixed mass + global truss mass floor
    specific energy ≤ stored Wh / assembly mass floor in kg

The horizontal and vertical terms separately capture a need for tension and compression that would be partly lost by adding the signed moments first.

| Level 10 case | Observed Wh/kg | Fixed mass floor, t | Global truss floor, t | Assembly floor, t | Upper bound, Wh/kg | At least this much over the 20 Wh/kg mass budget, t |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4 × 8 | 17.897 | 1,676.628 | 254.491 | 1,931.119 | 18.992 | 97.347 |
| 4 × 10 | 17.891 | 1,741.610 | 211.831 | 1,953.441 | 18.775 | 119.702 |

Across the four separate load cases per design, the loosest upper bounds were 19.125 and 18.898 Wh/kg respectively. These are conditional ceilings. The calculation leaves open changing station positions, attachment geometry, integrated winding reinforcement, materials, or the winding itself. It does not show that a truss attaining either ceiling exists.

## Reproduce and interpret the check

The [eight rows](bounds.csv) contain integer hypotheses rounded from the solver results. We round energy up to the next Wh and fixed mass, H and −Z down to whole kg or MJ. [The checker](bounds.py) uses exact rational arithmetic from these hypotheses onward. The upper score column is in **milli**watt-hours per kg. Run from the repository root.

```sh
python3 -B discoveries/headroom/optimality/bounds.py
```

With the [bundle study raw results](../bundle_sweep/README.md#reproduce-the-comparison) in `target/bundle_sweep/`, independently reconstruct the inputs and compare the table.

```sh
python3 -B discoveries/headroom/optimality/bounds.py --raw > target/recomputed-bounds.csv
diff -u discoveries/headroom/optimality/bounds.csv target/recomputed-bounds.csv
```

The raw check reconstructs station reactions from the local links and checks each coordinate sum against the installed global bars. It reuses the [study audit](../force_balance/results.py). The saved loads and material model are numerical inputs. Outward rounding of those inputs does not enclose electromagnetic discretization, material or floating-point model error. The meshes also resize the structure separately. The exact inequality applies to equilibrated trusses satisfying the listed input bounds. Extending it to a family requires bounds on those inputs over the entire family.

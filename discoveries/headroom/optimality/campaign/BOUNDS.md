# Bounds, coverage and attainment

Values are Wh/kg. A ceiling follows from a mass floor at every admissible point, even if there is no maximizing point. A design must still pass all the tests to supply a lower bound. [DOMAIN.md](DOMAIN.md) defines the branches. This page distinguishes bounds on the finite real equations, conditional bounds given numerical load data, and the separate direct-frame models.

## Across geometries in O1

Write E for the inductive energy in J, V for the signed mechanical force moment in J, α = 1570/(1312 × 10⁶) and β = 4420/(552 × 10⁶) in kg/(N m). Let C = 1.25, P = 100 MPa. On every passing branch V ≥ 0.88E. The following calculations use the defined material and load laws in real arithmetic. They do not certify how a floating-point executable behaves on every possible input. [family_bounds.py](family_bounds.py) performs the constant arithmetic rationally and rounds the [resulting ceilings](family_bounds.csv) up.

| Domain | Upper | Source of mass floor |
|---|---:|---|
| Centered discrete toroidal modules | 2,777.778 | Winding current and arm |
| Canonical helical | 3,125.000 | Same, with helix length allowance |
| Fourier contour, discrete or continuous | 261.959 | Truss force moment, bearing, beam mass and minimum pack |
| Cartesian Fourier paths including coaxial duplicates | 261.959 | Same |
| Axial shells with transitive bore grouping | 205.253 | Pressure band, axial sleeves, conductor |
| Axial shells allowing the grouping edge case | 13,888.889 | Band and conductor only, conservative multiplicity |

Thus U = 3,125 for T and 13,888.889 for the stated O1 union. Both leave extensive room for improvement. Arbitrary curves, assemblies with more independent components, other circuits or materials, other radii or support physics outside these boxes have no overall ceiling here.

**Winding current.** At the reference temperature and with field magnitude B, positive current and the margin rule give

    J B ≤ 0.85 × 2 × 10⁹ B(1−B/Bc)/(1+B/5) ≤ 0.85 × 2 × 10⁹ × 2.2 = D,
    Bc = 27.6 (1−(4.2/18)²).

J is current per conductor area. Dropping the strain factor is optimistic. The quadratic B² + Bc(2.2/5−1) B + 2.2 Bc has negative discriminant. The bound applies where fields are sampled for both force and critical current. It is not used on the endpoint-integrated Fourier paths. For circular cells, summing current times circumference times the field bound charges the exact pack conductor volume. The transverse force magnitude is at most that product, including when currents are reversed. For helical segments the force is taken at the same midpoint where peak field is checked, before the additive surface allowance.

**Modules and helices.** In the canonical pose the entire module lies within norm 20 m because the horizontal diameter budget already charges major radius, outer radius and half thickness. The same radius limit holds on the helix and on every chord midpoint. Accordingly the force moment is at most 20 times total absolute force. For the helix with major radius R, minor radius a and pitch k, the length of chords is at most the smooth length, which by RMS speed is at most 2π√(R²+(ka)²+a²/2). The 96-sample length used in mass is at least 2π√(R²+(ka)²) by convexity of the norm and the zero sum of the sampled cosines. Since R>a and k≥1 the ratio is ≤√1.25 < 9/8. The total mass divided by energy is at least 8500 × 0.88 / (D times the resulting arm), even after ignoring all matrix and structure.

**Fourier windings.** The member sum is V = Σ Nℓ, with tensile N positive. Nonnegative mass of compression stock and the tension allowable imply truss mass ≥αV. The magnitude G of the load here means Σ|F| over all body nodes. The relative force-moment check gives G/E ≥ 0.88/(35 × 1.000001) = g. Indeed, all body nodes lie inside the enclosing sphere. Centerline samples and interpolants lie within that sphere with at least the section circumradius to spare. The offset frames use at most that radius. The tiny absolute fallback in the check is irrelevant since the target makes V exceed 10¹¹ J.

On span i let Fᵢ be its assigned sum of force magnitudes, L its length and w its width. Then L ≥ CFᵢ/(wP) ≥ CFᵢ/(2P). The required depth d satisfies d² ≥ 1.5 CFᵢ L/(w σt) from bending alone. Consequently w d ≥ C Fᵢ √(1.5/(P σt)). With at most 512 spans, Σ Fᵢ² ≥ G²/512. In addition to the truss, charge at least

    beam kg ≥ 1570 C² √(1.5/(P σt)) G² / (2P × 512),
    winding kg ≥ 1850 × 0.001 × C G/P.

The pack uses at least 5% conductor, height at least 1 mm, and its polygonal length dominates the summed chords connecting successive stations. The code substitutes the low energy edge into the quadratic floor after division by E. None of the three mass terms share material.

**Axial shells.** With zero prestress and decoupled mechanics, positive radial moment is bounded by Σ r_outer F_out. The carbon band pays at least Cα times this moment. For a thin band the pressure relation gives this directly. For a thick band under internal pressure the two terms of the hoop stress in [mechanics.rs](../../../../src/mechanics.rs) are positive exponentials in log radius, hence convex in log radius and bounded by the larger endpoint. Integration of σθ = d(r σr)/dr shows the mean is pressure times inner radius divided by thickness. Band volume is at least inner circumference times thickness times height. The strain limit caps carbon at 1312 MPa.

Within a sleeve group the axial force integral telescopes to plane forces times vertical arms measured from the plate or final plane. All winding heights are in [−25,25] m. Merging axial planes moves each force to the group's first sampled coordinate within 10⁻¹² m and leaves the arm ≤50 m. A pack can occur in at most two force groups. Their initiating radii are at least 10⁻⁹ m apart, and the pack radius must be strictly within 10⁻⁹ m of each. Thus the sum of positive group **net** axial works is bounded by 100 D times the conductor volume. It suffices to combine this rate and the radial band rate by their minimum for arbitrary grouping.

When the same-bore relation is transitive, each group has one maximum axial tension. The positive segment work cannot exceed that tension times the connected height. Every sleeve and bridge in that group is charged the associated area, with Ti rate Cβ. Gaps omitted at ≤10⁻¹⁰ m over at most 16 packs of height ≥0.001 m leave more than 0.99999 of the connected height charged, and 0.99999β > α. Hence structure alone pays CαV. The separate conductor estimate uses the norm bound √(20²+50²) < 54 on each combined radial and axial arm. The wider estimate is retained for the full domain because the implementation's strict near-bore tests can overlap, and the plate switch uses a different equality convention.

## The two control geometries, adjustable current and fill

The earlier [fixed-load study](../README.md) holds more variables fixed. Here the common drive magnitude and conductor fraction may change. The two windings, their stations, directed local tripod choices and load distributions at unit drive stay fixed. New global members of any length may connect arbitrary additional unloaded nodes, without relying on external reactions. A second bound restricts candidate edges to the O1 graph. Both use exact equilibrium with the stipulated station load boxes. The [integer inputs](work_inputs.json) are hypotheses extracted numerically from eight accepted solutions. They are not interval enclosures of the winding-to-station solver or of model error. This qualification matters at attachment switches, numerical tolerances and mesh changes.

| Fixed winding | Any global truss, most permissive mesh | O1 graph, most permissive mesh | Any global truss, common installation | O1 graph, common installation |
|---|---:|---:|---:|---:|
| g2011_128 | 19.939 | 19.346 | 18.834 | 18.228 |
| g2043_128 | 19.295 | 18.728 | 18.692 | 18.150 |

The first two columns allow separate designs on the four meshes and take the maximum of their ceilings. The latter two require the same drive and separate installed categories of winding, beams, pickups and global members across the four loads. They optimistically allow complete material reuse between meshes within each category. These values come from [work_bounds.csv](work_bounds.csv) and [work_common.csv](work_common.csv).

### A virtual displacement valid for arbitrary connections

As in the [four-ring derivation](CERTIFICATE.md), any virtual displacement whose directional extension lies in [−β,α] gives a work lower bound for the truss mass. Choose independent piecewise-linear radial and vertical functions, both zero at coordinate zero. On every interval between sorted radii or heights choose slope α or −β according to which gives greater work. The work coefficient on a positive interval is its length times the force sum above it. Below zero use minus the sum below. The radial quotient uᵣ/r is an average of allowed slopes, so every chord direction is covered. This also handles bars inclined to the axis. Internal pin forces cancel regardless of the graph.

Each coordinate is in a one-micrometre box either side of an integer. Each Cartesian force component has one newton of uncertainty. In [work_bound.py](work_bound.py), let x and F be the integer position and force triples, r the integer floor of the radius in micrometres. Displacement is β-Lipschitz. Position uncertainty costs at most 2β‖F‖₁ in micrometre units. The radial norm truncation and the use of (x·F)/r in the horizontal plane cost at most another 2β‖F‖₁, and rounding that quotient down costs βr. Force error costs at most 2β(‖x‖₁+2). The checker subtracts all these allowances and divides by 10⁶. No arithmetic tolerance is given to a negative work floor.

### A second certificate on the ground structure

[graph.py](graph.py) enumerates 34,566 candidate edges including all four unloaded core nodes. The [saved dual vectors](dual/) are integers in 10⁻¹⁵ kg/N. They define an arbitrary nodal displacement rather than a radial field. For integer edge vector d in micrometres and displacement difference v, the dot-product error bound is 2‖v‖₁ and squared length is at least Σ max(0, |dᵢ|−2)². Compute a single rational scale ≤1 enforcing both extension inequalities on every such box. Subtract the maximum one-newton-per-component force penalty from the work. The core coordinate hypotheses are part of each certificate. The numerical LP only finds prices. Checking uses integer arithmetic, includes unused edges, and can ignore any gauge or Euler penalties because they only increase cost.

### Scaling, common beams and failure of nominal fixed hardware

Set s = (I/I₀)². Station forces, virial and energy scale by s, field by √s. With fixed tripod rays, areas for the strength or gauge tests scale by s, Euler areas and beam depths by √s. Local cost is therefore ≥min(s,√s) times its reference value. Fixed bending strain plus bearing strain is ≥min(1,s) times its reference value. Use the monotone critical law at the lower field, strain and ampere-turn bounds to obtain a necessary common fill. The mass of winding is at least the rounded-down volume times (1500+7000 fill). All square-root floors use integer arithmetic.

Subdivide the energy interval into 32 strips for a single load. For the common assembly, intersect all four possible s intervals and split this intersection into 32 strips. Take the largest required fill, the sum of stationwise maximum beam masses, the largest necessary pickup mass and largest necessary global mass separately. Price each at the strip's lower scale and bound energy above at its upper scale. Using all four loads for one member size is consequential. The original level-10 beams alone need at least 15.519 t and 16.768 t extra respectively to cover the four requirements, to the shown rounding. [Every original schedule](fixed_beams.csv) overloads some beams on a different load. This is a necessary check and does not demonstrate that any common network of pickups exists.

## Resolution changes in the direct-cell model

[pack_bound.py](pack_bound.py) extends the O2a winding equations to k × k cells, each carrying 1/k² of its pack ampere-turns and having core 0.2235(w+h)/k. Hold the geometry, 128 spans and end/middle drive pairing. Any free axial-bar graph at those **actual cells** is allowed. For a ratio q = A/(A+B) and energy e write (A,B) = (q,1−q) √(e/E(q,1−q)). Use the [same interval primitives](CERTIFICATE.md), reflection and a complete bisection cover of [0,1]. Unresolved denominator or cutoff tests cause subdivision or an optimistic bound. Exclude a cell for pressure only when its lower bound exceeds 100 MPa, using the low energy edge if testing pressure alone. Pressure increases linearly with energy at fixed ratio. Otherwise bound required fill, beam mass and the work of a radial piecewise-linear test plus u_z = −βz. The [leaf intervals](pack_cover.json) cover both endpoints and overlap at all adjacent boundaries.

| Geometry | Grid | Result for all positive paired drives in band |
|---|---:|---|
| four_rings | 4 × 4 | U ≤ 19.591701 |
| four_rings | 6 × 6 | All fail bearing, interval floor 100.358311 MPa |
| four_rings | 8 × 8 | All fail bearing, interval floor 100.528650 MPa |
| A4_311 | 6 × 6 | U ≤ 19.706519 |

These are exclusions for those geometries and finite grids. They do not cover an arbitrary radial shape, the smoothed interface in [O2b](WIDE.md), or the limit of infinitely fine cells.

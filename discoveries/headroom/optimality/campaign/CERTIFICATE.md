# What the four-ring certificate covers

**The optimum in O2a lies between 21.5702946520 and 21.5702954766 Wh/kg. It is attained.** These digits describe optimization error in a small mathematical model. They say nothing about the accuracy of the material data or the four-cell approximation. The [rounded assembly](four_rings.json) gives **21.5342950202 Wh/kg or better** in that same model and can be tested with the segmented solver.

O2a is a separate comparison. It replaces the directed tripods and the linear program by explicit bars that can attach directly to load nodes. It uses the continuous angular limit of the softened four-filament field, with finite mechanical sectors. O2 uses the corresponding polygonal magnetic paths in FluxLab. The [comparison rules](DOMAIN.md) govern the remaining assumptions. No equivalence with the original O1 mechanical model is asserted.

## Precise domain

Fix four parallel circles at radius 19.31 m and z = −2.025, −0.675, 0.675, 2.025 m. Each winding has a 0.97 m radial build, 0.91 m axial height, and 1,000 turns. Independent positive currents agree within each mirror pair. Let A and B be **ampere-turns per pack** for the end and middle pairs respectively. Vary both drives over their [supported ranges](DOMAIN.md), actual energy within the prescribed band, and common fill from 0.05 to 0.95. Reinforcement has no initial prestress. Each of the four equal-area cells has coordinates (R ± w/4, z ± h/4), current one quarter of the pack drive and softening length e = 0.2235(w+h)/2. All 16 circles have the same core. There is no angular quadrature in O2a. For possible comparisons with different cross-section quadratures see the sensitivity study.

Keep s = 128 equally spaced beam spans per pack and m = 256 equally spaced points on each cell circle. Assign the integrated **radial and vertical** force on each cell equally to its m nodes in their local cylindrical frames. This is an explicit discrete load definition. It preserves the full force moment for axisymmetric expansion. Beam bearing and bending still see the distributed force and its eccentricity. The four paths let the truss support all loads without first moving them onto the centerline. Each load node is an ideal pin. Allow any finite free truss of straight axial bars, even with unloaded internal nodes. No outside reactions, anchors or force couples. All nodes balance exactly in O2a. Tension uses carbon, compression uses solid titanium. The bar checks and mass formulas are those in [truss.rs](../../../../src/truss.rs), including the reference gauge and actual Euler inertia. Beams carry local bending as in O1. Neither their carbon area nor the conductor gets credited a second time for supporting truss forces.

The model counts the material volumes of every idealized member at full density. Winding and structural lines are allowed to share space as in the original truss calculation. It checks the winding envelopes, curvature, external envelope, and in the construction also the spacing between parallel hoop ties and adjacent axial rods. Detailed conductor and reinforcement routing inside a pack, joint clearances, frame rigidity, compatibility and finite contact areas are unresolved. A model imposing mutual exclusion of every solid is a different problem. This result is **not** a manufacturability or whole-system certificate.

## Independent interval computation

[interval.py](interval.py) encloses each operation with integer endpoints in units of 10⁻³². Inputs come from exact JSON decimal fractions. π is enclosed by the alternating arctangent series and Machin's identity. Square root uses integer square root. Small-angle sine uses the degree-23 series with its next-term bound. For complete elliptic integrals the [NIST AGM formulas](https://dlmf.nist.gov/19.8.i) use modulus k with k² equal to the code's parameter. The arithmetic and geometric means enclose their common limit. From each step to the next the half-difference at most halves. After doubling the weight, the squared correction therefore shrinks by at least a factor of two. Twice the first omitted term bounds the tail.

[certificate.py](certificate.py) evaluates the coaxial mutual inductance and field integrals from [MODEL.md](../../../../docs/MODEL.md). Interval Cholesky on the 16-by-16 per-turn matrix has strictly positive pivots. Grouping distinct sets of four cells and multiplying by turns preserves positive definiteness. The energy is ½ Iᵀ M I. On a cell of radius r with current i the integrated radial and vertical forces are 2πri(Bz, −Br). Exact reflection in z makes each radial column's sum of vertical forces zero. The peak in a pack is the maximum cell field magnitude plus 2×10⁻⁷ times the pack ampere-turns divided by √(wh/π), the same surface allowance as for Fourier paths. At 4.2 K the reference thermal factor is one and the material is isotropic in the field model.

Write G for the sum of the four force magnitudes in a pack. A beam of width w, depth d, chord L = 2R sin δ, δ = π/s, sees concentrated load P = 1.25 G/s and bearing P/(wL). With fᵣ and f_z integrated around a cell at offsets (Δr,Δz), put

    C₀ = Σ(Δz fᵣ − Δr f_z)
    T = | C₀ sinc δ − R (sinc δ − cos δ) Σ f_z | / s
    M_b = PL/4 + T
    d_min = √(6 M_b / (w σₜ))

Here sinc δ is sin δ / δ and σₜ = 1,312 MPa. To derive T, center a span at zero azimuth. Its chord foot is R(cos δ, θ sin δ / δ, 0) at θ ∈ [−δ,δ]. In the moment about the foot, odd components vanish by reflection. The average cosine is sinc δ. Substitution gives the displayed transverse moment. The strain for critical current is 0.0001/(2R−√(w²+h²)) plus bearing divided by 65 GPa. Winding bearing and strain are checked separately. All beams pay s L w d × 1,570 kg per pack. The exact circular centerline length 2πR is used for conductor and matrix, so their mass slightly exceeds the polygonal result.

## Enclosing the independent field energy

This check includes the entire exterior. Let gₑ(x) = (|x|²+e²)⁻¹ᐟ². For the closed line-current distribution J, the softened vector potential is μ₀ gₑ ∗ J /(4π) and B is its curl. With the Fourier convention exp(−i k·x), the transform of gₑ is 4π Φ(e|k|)/|k|². This follows by writing gₑ as the integral of exp(−u(|x|²+e²))/√(πu), transforming the Gaussian and substituting t = |k|²/(4u). In particular

    Φ(x) = ∫₀^∞ exp(−t−x²/(4t)) dt,       0 < Φ(x) ≤ 1.

Because k·Ĵ = 0, Parseval gives the same nonnegative spectral weight μ₀ |Ĵ|²/(2 |k|²) with multiplier Φ for inductive energy and Φ² for the integral of |B|²/(2μ₀). The measure is d³k/(2π)³. One can first smooth J with a Gaussian and take the limit. Its transform is bounded by the finite total current-length. The 1/|k|² singularity is locally integrable in three dimensions, and Φ decays exponentially, for example Φ(x) ≤ 2 exp(−x/√2) by splitting off t/2 in the exponent.

For x>0 substitute t = (x/2) exp u in the integrals for Φ and Φ′. The even parts give

    (log Φ)′ = − ∫₀^∞ exp(−x cosh u) du / ∫₀^∞ cosh u exp(−x cosh u) du.

This is minus the reciprocal of the expectation of cosh u under density proportional to exp(−x cosh u). That expectation has derivative minus its variance. Thus log Φ is concave with value zero at zero. In particular Φ(2x) ≤ Φ(x)² ≤ Φ(x). With all cores equal, this bounds the field integral between the two inductive energies evaluated at 2e and e. All terms in the spectral comparison use **the same currents and geometry**. The interval checker proves the relative discrepancy is at most 3.44% for the rounded input. This bound applies to the exact softened circular model. The segmented calculation uses the original whole-space numerical integral separately.

## A matching support lower bound and construction

Let α = 1,570 / (1,312 × 10⁶) and β = 4,420 / (552 × 10⁶) in kg per N m. For a bar of length l and axial force N its installed mass is at least l max(αN,−βN). Use a virtual displacement u with vertical component −βz and radial component

    uᵣ(r) = αr                         for r ≤ a
          = αa − β(r−a)                for r ≥ a

where a = R−w/4 is the inner cell radius. Its radial, circumferential and vertical principal derivatives are uᵣ′, uᵣ/r and −β. Each is in [−β,α]. Integration along any chord gives the same bounds on its relative axial extension. This remains true through the kink and the axis by continuity. Dot each node balance with u and sum. An unloaded internal node contributes no external work, and each bar contributes at most its mass. Hence **any** truss in the stated class costs at least

    Σᵢ [uᵣ(rᵢ) Fᵣᵢ − β zᵢ Fzᵢ] .

Here F is the integrated force on a cell circle. The separate uniform dilation test αx gives a second valid floor. Taking the largest of the two and zero preserves the bound. The proof uses no symmetry of the competing truss.

For each axial layer, call its inner and outer radial forces F₁ and F₂. Where F₂<0 and F₁+F₂>0, use one radial compression rod per sector with magnitude −F₂/m. Use a polygonal tensile hoop only on the inner line, with force (F₁+F₂)/(2m sin(π/m)) in each bar. Along each of the two radial columns put a vertical strut at each sector between consecutive layers. Its compression magnitude is the cumulative vertical force below the gap divided by m. All terminal forces close by the reflection identity. These balance equations are exact. Positive signs and sufficient Euler capacity are checked over the winning region. There are 2,048 hoop bars, 2,048 radial rods and 3,584 axial rods in addition to the 512 winding beams.

With strength-only areas the hoops extend at rate α under u, and all radial and axial rods contract at rate β. Thus **equality holds** in the support bound wherever the constructed members also pass all other tests. At a strength-sized compression area A, the actual Euler utilization is 4 σ꜀ × 1.5 × l²/(π E A), with σ꜀ = 552 MPa and E = 107 GPa. The gauge check is independent. [slice.py](slice.py) verifies both strictly below 1 on every box used for the construction. The rounded input uses extra area, so its installed cost exceeds the virtual-work floor.

## Why the optimum exists and where it lies

Normalize q = A/(A+B). The entire positive-current search is covered by q ∈ [0,1] and the energy band. Including endpoints can only weaken an upper bound. For grade q, energy E fixes the scale √(E/E(q,1−q)). All boxes use a common winding fill. The minimal feasible fill follows from the largest current requirement among the four packs and the 5% solver floor. For an upper bound drop any constraints except those used by the mass floor or to prove infeasibility. A box is excluded for excessive bearing or fill only when the interval lower endpoint already exceeds the limit. The [coarse certificate](four_rings_cells.json) bisects the grade and energy as needed and already places the rounded assembly within the 0.05 Wh/kg goal.

The stronger [cover](slice_cover.json) treats the outside of [0.456,0.461] with the entire energy interval and shows it cannot beat the rounded input. Inside the interval every grade and energy admits the construction above. The beam depths and fill can take their continuous minima exactly. All nontrivial inequalities are enclosed over each box. Equalities at the bearing-derived beam size, current requirement and strength-sized rods follow from the formulas. This proves continuity of the best score as a function of grade and energy there. Compactness of the rectangle gives an attained maximum. This application of the extreme value theorem is a mathematical argument. The [Lean proof](Attainment.lean) checks the general implication only.

To tighten the bound, fix q and scale both drives by t. The energy and bar mass scale by t² and beam mass by t. For a branch of the minimum fill f determined by a given pack, peak field b is proportional to t and strain ε is a constant plus a term proportional to t². The critical law gives

    t f′/f ≤ 1 + b/(5+b) + b/(Bc−b) + 4 ε²/(εlim²−ε²).

The same bound holds for the constant fill floor. The checker proves 2(1,500+7,000 f) exceeds 7,000 f times the right side, using conservative interval endpoints on the whole grade and energy box. Therefore mass divided by energy strictly decreases with t. The maximum of the individual pack fill requirements preserves this monotonicity, including ties. Only the high energy edge needs optimization in the central strip. The high edge is 36,681,567.8466 Wh. It is allowed under the inclusive energy test.

The [witness and bound](slice_result.json) use an exact rational q specified by its scaled integer, the high edge of the band, and the formulas above. Decimal endpoints for member dimensions are enclosures. Substituting rounded lower endpoints can violate strength. The witness search only supplies a candidate. The subsequent 174 closed intervals cover [0,1], with 118 inside the central strip. Their outward-rounded upper bounds prove a gap below 0.000001 Wh/kg independently of the search heuristic. The result supplies neither a uniqueness claim nor a global upper bound for any other winding geometry.

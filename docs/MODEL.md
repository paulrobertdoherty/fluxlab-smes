# Fluxlab mathematical model

## Scope and objective

Use SI units internally. Maximize stored magnetic energy divided by the complete modeled magnet mass. One Wh is 3600 J. Report J, kWh, Wh/kg and kWh per cubic metre of the enclosing cylinder separately. The denominator includes conductor composite, insulation/impregnation, outer reinforcement, inner formers and axial load paths. Power conversion, cryostat, refrigeration, quench protection, external shielding and installation are outside this boundary. A user-specified auxiliary mass can be added. Complete-system efficiency and mass require a separate system design.

## Electromagnetic discretization

Rectangular winding packs have uniform azimuthal engineering current. Divide each pack into rectangular cells, representing each by a circular loop carrying its fractional ampere-turns. The radii, orientation, positions and turn signs determine the matrix. For two coaxial source/receiver cells with radii a and r put m = 4ar / ((a+r)² + z² + e²). The regularized Neumann integral gives

    M = μ₀ √(ar/m) [(2−m)K(m)−2E(m)].

K and E are complete elliptic integrals, evaluated by arithmetic-geometric mean iteration. A small-m series avoids subtractive cancellation. The core radius e scales with the represented winding cell, including on the diagonal. It tends to zero under refinement. The near-square cell geometric mean distance is approximated by 0.2235 times the sum of the two cell dimensions. Angular integration of the vector potential generalizes mutual inductance to noncoaxial circular coils. Reciprocity is imposed by evaluating one matrix triangle. Check positive definiteness before accepting a candidate. Count turns in L and signed coil terminal currents in I.

    W = ½ Σᵢⱼ Iᵢ Lᵢⱼ Iⱼ.

Evaluate the Biot–Savart field in cylindrical coordinates using the same elliptic integrals. Transform between coil-local and laboratory coordinates when axes differ. The axial limit is Bz = μ₀ I a² / [2(a²+z²+e²)^(3/2)]. Source regularization and finite field-sampling resolution introduce bias. Compare two mesh levels. An independent field-energy quadrature integrates |B|²/(2μ₀) with cylindrical Jacobian 2πr. Integrate over the exterior as well as the bore and winding. Report the domain, truncation treatment and discrepancy. A discretized field integral is an error diagnostic.

## Mechanical equilibrium and virial check

In an axisymmetric pack fᵣ = Jθ Bz and fz = −Jθ Br. Symmetry gives fθ = 0. Integrate forces over cell volumes. Size-check an outer continuous hoop band, inner tubular former and axial load transfer through the former. The bonded winding, band and former share incremental hoop extension. In decoupled mode the band carries the outward hoop load. The former carries inward load and axial section resultants. The hoop membrane stress is Fout/(2πht). Axial resultant at a plane equals the signed sum of body forces above the plane, including forces on other packs in the load path. The isolated assembly is traction-free. The approximation assumes perfectly bonded, axisymmetric winding and continuous load transfer. Check axial bearing and radial compression independently. Superimpose band prestress and its equilibrating former pressure. Apply stress concentration and strength safety factors.

For each load path check longitudinal tensile/compressive allowables. Check transverse crushing of anisotropic supports and interface shear using their own strengths. Limit strain by the constituent limits and screen elastic shell buckling with a conservative imperfection knockdown. Peak values are section estimates. Interlaminar fracture, detailed thermal cooldown, nonlinear contact, local end effects and quench dynamics remain open. Full three-dimensional arrangements with an unmodeled load path cannot enter the feasible optimizer archive.

Taking the first moment of div σ + f = 0 with a free outer boundary gives ∫ tr σ dV = ∫ x·f dV. In an isolated magnet in vacuum this equals W. Reconstruct the radial term from ring load resultants and the axial term from axial section resultants. Compare this equilibrium stress integral to inductive energy. It is a global consistency test, not local stress validation. For a homogeneous isotropic structure K = W ρ/(mₛ σ_allow). A separate capacity-weighted index W/Σ(Vₛ σ_allow,s) is available for mixed laminates. Its denominator uses the stated directional allowables. No universal achievable value is prescribed.

## Optimization and exclusions

Use a bounded, deterministic CPU search with a seed, discrete projection, fixed variables, and finite budgets. Screen geometry analytically, then perform coarse numerical evaluation. Re-evaluate eligible candidates with a finer mesh and retain the best feasible results. Finalists must pass operating, geometry, load-path, resource and numerical checks. Store objective, capacity, mass and sampled stray field for nondominance comparisons. Sampling a boundary does not certify a continuous maximum. Published comparisons and convergence tests precede performance claims. Search output is the best feasible configuration found under the selected budget.

## Numerical validation targets

Use exact on-axis loop fields, the solenoid long-length limit, a reference coaxial mutual integral, magnetic pressure, analytic membrane stress, reciprocity/PSD, independent field energy, virial equilibrium, refinement and the Kozak stack inductance. Test intersecting structures, reverse currents, operating temperature above Tc, parameter ranges, mechanical failure and reproducibility. The independent thin-torus pitch derivative and the finite-core helical force trend are tested separately. See REFERENCES.md for sources.


## Calculation details

### Field, force and energy

The vacuum permeability used here is μ₀ = 4π × 10⁻⁷ H/m. A pack with N turns and signed terminal current I has homogenized Jθ = NI/(wh), where w and h are radial build and axial height. The engineering current density in the conductor is Jθ/φ, with conductor fill fraction φ. For a winding cell of area ΔA the equivalent ring current is Jθ ΔA. The cell's total represented volume is 2πr ΔA. Points sampled at different azimuths in the 3D model each represent a fraction of that volume.

Write Q = (a+r)²+z²+e², D = (a−r)²+z²+e², and C = μ₀/(2π√Q). The softened Biot–Savart loop solution per ampere is

    Br = C (z/r) [−K + (a²+r²+z²+e²) E/D]
    Bz = C [K + (a²−r²−z²−e²) E/D].

These expressions follow from differentiating the regularized azimuthal vector potential. On particle diagonals and in the source field the core e represents a winding cell. For a mutual pair e² is the arithmetic mean of the two squared cell cores. In the well-separated limit a/d < 10⁻⁴ the dipole expansion avoids cancellation. The material region is vacuum-permeability throughout. The solver models a homogenized winding pack; the insulation cell core is a quadrature approximation, not a wire radius to optimize.

For skew loops, integrate the source vector potential around 32 equispaced points on the receiving cell. Include turns in the matrix, and use the prescribed signed currents in the energy quadratic form. A shared series current flows through each pack. Equal parallel branches split the specified terminal current equally. Independent circuits take individual optional currents. The parallel model assumes balanced branches and does not solve transient current sharing.

The generalized force per unit volume is Jθ(Bz er − Br ez). The azimuthal component of the Lorentz force is exactly zero for a purely azimuthal current in each local circular pack. The local azimuthal *field* can be nonzero in a general assembly and contributes to peak field and the critical surface. Sum the three-dimensional forces and moments around each pack center over 12 azimuthal sectors. For coaxial packs rotational symmetry makes the net transverse force and torque vanish. Radial force magnitude integrated around the ring remains a hoop load.

The axisymmetric cross-check uses tensor-product four-point Gauss–Legendre integration on radial and axial subintervals that include the winding faces, interior, bore and exterior. The last intervals map t ∈ [0,1) to s = a t/(1−t); their Jacobian a/(1−t)² extends the computation to infinity. Volume cells carry 2πr dr dz. Three-dimensional geometries use a separate deterministic whole-space importance quadrature: 2048 Halton samples per coil in bases 2, 3 and 5. A product Cauchy density in each coil frame is centered on its pack. The two in-plane scales are the mean radius and the axial scale is max(0.4r,h/2). Divide each sample's field-energy density by the equally weighted mixture density. This integral has sampling error. A computed discrepancy compares the two discretizations.

### Stress, transfer and mass

Split the sectional radial body load into nonnegative outward and inward contributions. Their opposing signs must not cancel the need for separate load paths. In the thin-band approximation use Fout/(2πht_band) for hoop tension. Add the prescribed band preload σ₀. On the inner former the preload produces pressure σ₀ t_band/r, in addition to the inward magnetic pressure Fin/(2πrh). Apply the editable concentration factor to section stresses. Positive and negative axial body forces from the entire connected stack contribute to the axial resultant. Each continuous former spans all pack faces having its bore radius. An unsupported net axial force excludes a design.

    A_tube = π [r² − (r−t)²]
    I_tube = π [r⁴ − (r−t)⁴]/4
    σ_axial = Cstress max|N(z)| / A_tube

Bearing area is the pack annulus. Transfer shear uses half the nominal cylindrical bonded area, an assumed effective engagement. The tube's hoop direction is longitudinal and its axial direction transverse for orthotropic products. The compression/shear screen uses a conservative linear interaction of component-to-allowable ratios; the band and winding are checked separately against longitudinal, transverse and shear allowables. Section maxima share a conservative common load envelope. Positive axial section resultants are checked against tensile allowables. Negative resultants drive the compression and Euler checks. Local tows, mandrel/contact slip and interlaminar crack propagation require additional modeling.

Use the smaller of longitudinal and transverse moduli, E*, in the stability screens. The factor κ = 0.25 represents an assumed imperfection knockdown. Compare concentrated, factored loading with each critical load:

    external-pressure shell buckling    pcr = κ E* (t/r)³ / [4(1−ν²)]
    axial cylindrical-shell buckling    σcr = κ E* (t/r) / √[3(1−ν²)]
    pinned-column Euler buckling        Pcr = κ π² E* I_tube / L²

L spans the connected former. These are conservative idealizations of the boundary conditions. For cylindrical walls above a thickness-to-radius ratio of 0.15 use the thick-wall stress solution below. The helical tributary shell retains its membrane-domain check. The conductor strain envelope includes bonded hoop extension, initial preload compression, winding bearing strain and axial tensile extension. The assembly reference state is at operating temperature; a tabulated expansion coefficient alone does not specify cooldown residual strain.

Conductor and matrix volumes are φ and (1−φ) times the geometric pack volume. Matrix density is an explicit engineering assumption of 1500 kg/m³. The full outer sleeve is charged to mass, including the portion hidden by the cutaway visualization. Full annular shape differences determine sleeve and former mass. Physically intersecting winding/support envelopes and intersecting axial bridges are rejected. The spherical separation check for noncoaxial coils is conservative. An independently specified auxiliary mass can represent additional hardware. Auxiliary mass has no inferred load-bearing capacity.

### Critical surface

For the analytical material records set τ(T)=1−(T/Tc)², Bc(T)=Bc(0)τ(T), and Beff = √[Bn² + (Bparallel/γ)²]. The tape face is tangent to its winding cylinder. The phenomenological assumptions are

    Jc = Je0 [τ(T)/τ(Tref)]^(3/2)
         × max(0,1−|B|/Bc(T)) / (1+Beff/B₀)
         × max(0,1−(ε/εlim)²).

Je0 is an engineering density over the stabilized conductor area. The experimental REBCO lookup replaces the thermal, orientation and field factors by trilinear interpolation of its measured reduced surface. The model keeps the strain factor and upper-field cutoff. Temperatures below the lowest measured temperature use the lowest-temperature row conservatively. Fields or temperatures above the measured domain give zero current capacity. Local minimum Jc uses cell centers and extra face samples for coaxial packs. Surface failure, strain-limit failure or temperature at/above Tc excludes the candidate. If Jc vanishes the JSON margin sentinel is −1 and the violation identifies the zero-capacity case.

### Virial interpretation

For a free isolated magnet integrate div σ + f = 0 against position. The surface traction term vanishes. The analytical load-path reconstruction gives ∫tr(σ)dV = Σ r Fr + ∫N(z) dz. The axial integral uses the signed section force between adjacent loaded planes. Radial moments are evaluated at the load radius, accounting for the radial transfer path. This diagnostic shares the Lorentz-force discretization. It does not independently validate local principal stresses. The homogeneous K denominator uses the factored tensile allowable. For mixed structures the capacity-weighted index uses the band's longitudinal tensile allowable and the former's weaker compressive allowable. Only the homogeneous definition is reported as K.

### Reproducibility and resolution

Production coaxial evaluation uses nominal cell level 5. The radial and axial subdivisions scale with the square root of pack aspect ratio to keep cells approximately square. Force and critical-field checks sample the pack faces as well as centers. Search screening uses level 2, increasing to level 3 for reversed axial currents. Coarse screening rejects current exceedance above 20% or stress utilization above 1.35. Fine evaluation rejects a field-energy discrepancy above 10% or a virial discrepancy above 12%. A coarse-to-fine energy change above 8%, critical margin below 15%, stress or buckling utilization above 85%, or conductor strain above 85% of its limit triggers level 7. The level-5 to level-7 changes in energy and peak field must both stay within 8%. The numerical acceptance thresholds are engineering assumptions, not certified error bounds.

The stray-field constraint tests 65 polar positions on an enclosing sphere for coaxial packs and 193 spiral directions for general poses. It is the largest sampled field on that surface. Radius and the common laboratory origin are explicit. Coaxial magnetic field components are harmonic in the source-free exterior but discrete surface sampling does not prove the continuous maximum. Increase spatial accuracy before interpreting a near-active field constraint.

Differential evolution uses a population of clamp(4d,8,24) for d active variables, mutation factor 0.7, crossover 0.85, one forced crossover coordinate, and deterministic current-to-bound projection. It initializes with the bounded working point and seeded uniform proposals. Trials use DE/rand/1/bin with three distinct donors excluding their replacement slot. Integer variables are projected after clamping. Scoring can run out of order. Generation acceptance is sorted by trial ID; ties retain deterministic ordering. Bounded grids enumerate mixed-radix coordinates with the first variable varying fastest. The archive keeps up to eight distinct highest-scoring feasible coordinates, and every nondominated discovered point across Wh/kg, stored energy, mass and sampled stray field. Duplicates do not enlarge the frontier.

## Flexible geometry and helical circuits

Freeform positions are absolute along the common laboratory z axis. A primary coil inherits unspecified dimensions, wall thicknesses, prestress and structural grades. A positive-z mirror adds a physical coil at −z and optionally flips its current. Equal parallel branches split terminal current over the expanded count. Reversing a coaxial axis changes the signed field and mutual inductances. Conversion resolves each preset winding first, then writes its effective dimensions, turns and current into an independent circuit. Overlapping windings, crossing formers and more than 16 physical coils fail the geometry checks.

For a torus of major radius R, minor radius a, integral pitch n and bundle phase δ, let θ = nφ + δ and ρ = R + a cos θ. The centerline is (ρ cos φ, ρ sin φ, a sin θ), 0 ≤ φ ≤ 2π. Each phase-shifted bundle closes after one toroidal revolution. Its electrical turn count multiplies its ampere-turns. Bundle volume is wh times the integrated path length. The admissible pitch is 1–24. A lower bound on centerline separation combines the displacement in the minor circle with the azimuthal displacement at radius R−a. The sampled bound includes a between-node displacement allowance. This check includes neighboring bundles, repeated turns, winding cross-section, walls and bucking-cylinder clearance.

Approximate each poloidal revolution by 12 + 6ℓ straight segments at resolution ℓ. Integrate the softened Biot–Savart kernel along each source segment analytically, with core 0.2235(w+h). For inductance, integrate the vector-potential kernel along the source and use midpoint quadrature on the receiver. Average the two mutual entries to enforce reciprocity. The force at each segment is NI Δl × B. The sampled field for critical current includes a circular-bundle surface self-field allowance. Unknown tape clocking is screened over the angular interpolation knots and the parallel and normal limits. The 3D whole-space quadrature is independent of the inductance calculation. Its finite sampling can dominate the residual for thin bundles. Field visualization uses midpoint streamline integration with seeds on every pack.

## Connected structures and preload

For each coaxial bore, start at its traction-free lower end with N = 0 and integrate N(z) = −Σ Fz below the section. Positive N loads the former in tension. Negative N drives axial crushing and buckling. Coincident load planes are combined before finding the extrema. The thin sleeve is charged along each occupied interval and through the unloaded gaps. Every distinct bore in a stepped assembly reaches a common annular plate above the highest winding. Bore reactions must balance globally. The plate mass is π(ro²−ri²)tρ. Its equivalent annular strip carries half the sum of absolute bore reactions F. Using width b = 2πri and span d = ro−ri, check 6Fd/(bt²) in bending, 1.5F/(bt) in shear and F/(b t_former,min) in bearing. Apply the configured safety and concentration factors. The model assumes full-circumference bonded attachments. The upper plate and bridges contribute to the dimensional limits.

Let kᵢ = Eᵢtᵢ for circumferential extension per unit axial width, with effective conductor thickness φw. Initial bonded winding/former strain is −σ₀t_band/(k_winding+k_former). The incremental energized extension is C(Fout−Fin)/(2πh Σkᵢ), including the band stiffness. The conductor must tolerate both the initial and energized states. The band retains its initial tension. The former and winding must survive initial bearing pressure and shell buckling even when current approaches zero.

## Toroidal structures and signed diagnostics

Canonical toroidal modules route inward sectors into a full bucking cylinder and out-of-plane reactions into two annular diaphragms. Each module has a tributary circumferential width b = 2πr/N. The model checks its inward force over b times vault height, vault hoop compression, local bearing, shell stability and panel shear and bending. Panel demand includes absolute axial and tangential loads and the pack overturning torque divided by its minor radius. Peak module demand governs even for uneven currents. A smaller module needs three stand-offs reaching the common vault and panels. Each has area h t_former, explicit length and mass, and direct stress and pinned-column checks.

Helical bundles share the toroidal shell area 4π²Ra in equal strips. Peak sampled outward and inward normal force densities multiplied by bundle volume and divided by strip area give tributary tractions. Membrane screening uses the larger curvature radius R+a and the weaker of the two in-surface directional strengths. The inner shell receives an external-pressure stability check. The full shell area contributes mass even where the viewer cuts it away. The vault and diaphragms carry major-radius and overturning loads. This approximation assumes bonded transfer and load spreading over a strip. Displaced toroidal modules, unresolved load paths and prestressed helical shells are excluded from the feasible archive.

For coaxial packs split the signed terms rFr and NΔz before summation. For toroidal geometries split ρFρ and zFz in laboratory coordinates. The resulting positive and negative sums give the reported tensile and compressive virial contributions. Their sum is checked against stored energy. Crushing ratio is −W_negative/W. This is a force-moment decomposition for the stated load path and origin. Local compressive stress, buckling and material failure require their separate checks. A low crushing ratio alone cannot establish self-support.

For an axial pack, force imbalance is hypot(Fout−Fin,ΣFz)/(Fout+Fin+Σ|Fz|). For toroids it is hypot(ΣFρ,ΣFz)/Σ|F| per bundle. The reported assembly value is the largest pack index. Signed major-radius force is also reported for the helical circuit. A small major-radius force can coexist with large local shell tractions.

## Evolutionary discovery and replay

A GA trial inherits a parent and may spatially recombine two radius- and z-sorted coil lists. Operators add, delete, split, mirror or reverse a coil, perturb sizes, walls, turns or current, or change a toroidal bundle count or pitch. Axial presets can seed freeform evolution. Explicit trial bounds are applied to the inherited genome. Geometric repair retains explicit local coordinates and projects an intersecting pair onto the nearest available radial or axial separation plane. Unlocked members share displacement equally until one reaches a coordinate bound. Mirror primaries are repaired in the positive half-space. Candidate verification checks the full physical assembly including structural extensions. Full geometry and envelope checks run afterward. A fixed per-pose current coordinate requires independent circuits. Explicit count coordinates must match the physical count.

Feasible trials outrank infeasible trials. An infeasible trial receives negative fitness from the sum of normalized positive constraint excesses or a geometry violation estimate. Structurally unsupported or nonnumeric trials receive a rejection. The force-balance goal uses Wh/kg divided by one plus the crushing ratio and peak compression-or-buckling utilization. The low-stray goal uses Wh/kg divided by one plus stray field in mT. Goal weights are search preferences. The last one eighth of an evolutionary budget, capped at one population, perturbs leading feasible designs locally.

NSGA-II uses nondominated environmental selection and crowding across Wh/kg, capacity, mass, stray field and crushing ratio. MAP-Elites selects parents from occupied niches. The archive bins u = crushing/(1+crushing) into eight equally sized intervals and groups physical coil counts in pairs. Highest feasible Wh/kg wins each cell. The separate reported Pareto frontier compares density, capacity, mass and stray field. Ranked entries, Pareto points and niche occupants retain the configurations that were evaluated. A report can be inspected or replayed without applying mutations again.

## Fourier geometry and finite-core segments

`contour_toroid` uses four harmonics in the poloidal plane. Coefficients are in metres. Omitting `contour` selects a circle of radius `radius`.

    R(θ) = major_radius + Σ [aₖ cos(kθ) + bₖ sin(kθ)]
    z(θ) = Σ [cₖ sin(kθ) + dₖ cos(kθ)]

Discrete coils have fixed azimuths 2πi/count. With `contour.continuous`, set θ = n t + 2πi/count and φ = t + Σ αₖ sin(kθ), for 0 ≤ t ≤ 2π. The three pitch coefficients are angles in radians. Integer n = `pitch_number` ensures closure.

`curve_3d` accepts one to eight primary `curves`. Each has a three-vector `center` and four three-vectors each in `u` and `v`. The centerline is center + Σ[uₖ cos(kt) + vₖ sin(kt)]. Use `rotational_symmetry`, `mirror_z` and `mirror_reverse` to expand copies, up to 16 physical coils. A coincident symmetry copy fails clearance. The sampled polygon has 128 edges per poloidal revolution. The solver checks segment separation, winding half-diagonal, sagitta allowance, sampled bend radius and optional spherical `keep_out` volumes. Minimum bend radius accounts for `strand_thickness` (default 0.1 mm) and the selected conductor strain limit. These sampled geometry tests have finite spatial resolution.

A transported transverse frame closes around each loop. Four equal-area subfilaments represent its rectangular cross-section. The total ampere-turns and cross-sectional area are conserved. Straight-segment fields integrate the GMD-softened Biot–Savart kernel analytically. For a skew pair the symmetric double Neumann integral reduces to the potential of a parallelogram. Four edge integrals and its solid angle give the result. Parallel and self pairs use the second antiderivative of 1/√(z²+e²). The circular GMD approximation limits absolute accuracy for very elongated cells.

Composite four-point Gauss integration applies I dl × B along each receiver segment and distributes forces to its endpoints. The independent whole-space field integral samples Cauchy mixtures centered on the actual paths at core, intermediate and far-field scales. Matrix positivity, mesh refinement, critical current, field-energy and virial checks govern archive admission.

## Truss equilibrium and mass

Fourier windings use `truss_membrane_lp`. Deterministic attachment tripods connect individual Lorentz force nodes to nearby winding cells and support stations. Their forces follow from three scalar equilibrium equations per node. This statically determinate part of the candidate ground structure can be eliminated before solving for the remaining bar forces. Each local attachment contributes its installed mass and signed force moment. Winding beams also carry distributed bending and local bearing.

There are twelve support stations per poloidal revolution and a limit of 512 winding stations per assembly. Candidate members follow the perimeter, span the bore, connect different coils and reach a free tetrahedral bucking core. The solver minimizes Σ L(ρₜ t/σₜ + ρ꜀ c/σ꜀(L)) over nonnegative tension and compression with static equilibrium at the nodes. A two-phase revised primal simplex operates on sparse member columns. Rank-revealing elimination removes dependent equilibrium equations. The final residual includes all stations and all eliminated attachment nodes. This is a finite ground-structure calculation. [Fairclough and Gilbert, truss layout optimization](https://link.springer.com/article/10.1007/s00158-019-02449-7)

Tensile area must satisfy both strength and material strain. Linear compression pricing uses a length-dependent pinned Euler allowable based on a reference radius equal to half the smallest winding dimension. The installed solid rod is enlarged if its actual second moment requires more area. The LP optimum applies to its linear pricing model. Installed mass includes this final stability adjustment and the winding beams. Joints, fabrication and whole-frame elastic stability require separate validation.

A member in tension contributes +L t and a member in compression contributes −L c. Equilibrium requires Σ L(t−c) = Σ x·f. Fluxlab checks that identity independently against the original Lorentz loads, checks relative maximum-component equilibrium residual ≤ 10⁻⁶ and requires the force moment to agree with inductive energy within 12%. Any failed check excludes the design. The equal-energy eight-coil regression holds both centerline radial extrema and the enclosed poloidal area fixed while changing the second harmonic. It compares the crushing ratios of these two modeled structures.

## Structural sizing and diagnostics

Evolution defaults to inner structural sizing. Trial zero retains the bounded baseline dimensions for comparison. Subsequent trials cache the electromagnetic load case, start from hoop-strength and pressure-buckling estimates, and bracket feasible walls and transfer plates. The sizer compares zero preload with bounded fractions of the preload that centers the energized and de-energized conductor strains. It bisects unlocked dimensions six times and retains the lightest feasible result it finds, with 1.5% sizing headroom. The outer solver independently verifies the retained geometry and operating current. This coordinate search supplies an approximate minimum over coupled structural dimensions.

Above t/r = 0.15, cylindrical bands, formers and vaults use the orthotropic plane-stress solution with k = √(Eθ/Er). Radial stress combines the two basis functions r^(k−1) and r^(−k−1). The corresponding hoop terms are multiplied by +k and −k. Enforcing σᵣ(ri) = −pi and σᵣ(ro) = −po determines both coefficients. For isotropic material and internal pressure alone the inner-wall hoop stress is pi(ro²+ri²)/(ro²−ri²), tending to pi ri/t for thin walls. Validation checks this limit, a 30%-thickness wall, and both orthotropic pressure boundaries.

`coupling: "bonded"` shares hoop extension and checks initial preload compression, energized extension and transverse bearing. With `"decoupled"` the external tensile system carries hoop demand. The conductor retains local bending and bearing strain. Realizing this load path requires an independently engineered winding and attachment system.

`diagnostics.waterfall` reports the reinforcement’s allowable specific strength in Wh/kg, its value divided by (1+χ), the density per installed structural kilogram and the final assembly density. For heterogeneous structures the material reference uses the selected assembly reinforcement. `virial_efficiency_k` divides the structural density by this reference. `crushing_tax_fraction` is the installed compression-member mass fraction of truss structure. Shared band/former supports use a labeled estimate based on compression utilization and the cubic pressure-buckling thickness relationship. Conductor and structural mass fractions use total assembly mass. Constraint headroom is 1 − utilization, sorted from smallest to largest.

Global evolutionary bounds constrain per-coil overrides. Set `lock_uniform` to make bounded coordinates shared. CMA-ES adapts a full covariance matrix and step size in normalized coordinates with reflected box boundaries. An empty CMA search on a Fourier family defaults to continuous harmonic bounds. Coordinate names use zero-based array indices such as `contour.a.1`, `contour.alpha.0` and `curves.0.v.2.1`. The tournament schedules the selected families in turn and uses NSGA-II population selection. Family champions and the overall archive use the selected fitness goal. [Hansen, The CMA Evolution Strategy](https://arxiv.org/abs/1604.00772)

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

In an axisymmetric pack fᵣ = Jθ Bz and fz = −Jθ Br. Symmetry gives fθ = 0. Integrate forces over cell volumes. Size-check an outer continuous hoop band, inner tubular former and axial load transfer through the former. The band carries outward load. The former carries inward load and axial section resultants. The hoop membrane stress is Fout/(2πht). Axial resultant at a plane equals the signed sum of body forces above the plane, including forces on other packs in the load path. The isolated assembly is traction-free. The approximation assumes perfectly bonded, axisymmetric winding and continuous load transfer. Check axial bearing and radial compression independently. Superimpose band prestress and its equilibrating former pressure. Apply stress concentration and strength safety factors.

For each load path check longitudinal tensile/compressive allowables. Check transverse crushing of anisotropic supports and interface shear using their own strengths. Limit strain by the constituent limits and screen elastic shell buckling with a conservative imperfection knockdown. Peak values are section estimates. Interlaminar fracture, detailed thermal cooldown, nonlinear contact, local end effects and quench dynamics remain open. Full three-dimensional arrangements with an unmodeled load path cannot enter the feasible optimizer archive.

Taking the first moment of div σ + f = 0 with a free outer boundary gives ∫ tr σ dV = ∫ x·f dV. In an isolated magnet in vacuum this equals W. Reconstruct the radial term from ring load resultants and the axial term from axial section resultants. Compare this equilibrium stress integral to inductive energy. It is a global consistency test, not local stress validation. For a homogeneous isotropic structure K = W ρ/(mₛ σ_allow). A separate capacity-weighted index W/Σ(Vₛ σ_allow,s) is available for mixed laminates. Its denominator uses the stated directional allowables. No universal achievable value is prescribed.

## Optimization and exclusions

Use a bounded, deterministic CPU search with a seed, discrete projection, fixed variables, and finite budgets. Screen geometry analytically, then perform coarse numerical evaluation. Re-evaluate eligible candidates with a finer mesh and retain the best feasible results. Finalists must pass operating, geometry, load-path, resource and numerical checks. Store objective, capacity, mass and sampled stray field for nondominance comparisons. Sampling a boundary does not certify a continuous maximum. Published comparisons and convergence tests precede performance claims. Search output is the best feasible configuration found under the selected budget.

## Numerical validation targets

Use exact on-axis loop fields, the solenoid long-length limit, a reference coaxial mutual integral, magnetic pressure, analytic membrane stress, reciprocity/PSD, independent field energy, virial equilibrium, refinement and the Kozak stack inductance. Test intersecting structures, reverse currents, operating temperature above Tc, parameter ranges, mechanical failure and reproducibility. A helical pitch derivative benchmark can validate reference equations while helical design remains an extension. See REFERENCES.md for sources.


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

Bearing area is the pack annulus. Transfer shear uses half the nominal cylindrical bonded area, an assumed effective engagement. The tube's hoop direction is longitudinal and its axial direction transverse for orthotropic products. The compression/shear screen uses a conservative linear interaction of component-to-allowable ratios; the band and winding are checked separately against longitudinal, transverse and shear allowables. Section maxima share a conservative common load envelope. Maximum absolute axial force is screened in both tension and compression. Local tows, mandrel/contact slip and interlaminar crack propagation require additional modeling.

Use the smaller of longitudinal and transverse moduli, E*, in the stability screens. The factor κ = 0.25 represents an assumed imperfection knockdown. Compare concentrated, factored loading with each critical load:

    external-pressure shell buckling    pcr = κ E* (t/r)³ / [4(1−ν²)]
    axial cylindrical-shell buckling    σcr = κ E* (t/r) / √[3(1−ν²)]
    pinned-column Euler buckling        Pcr = κ π² E* I_tube / L²

L spans the connected former. These are conservative idealizations of the boundary conditions. Reject wall-to-radius ratios above 0.15. The conductor strain estimate is the largest of band extension, combined tube strain and winding bearing strain. The assembly reference state is at operating temperature; a tabulated expansion coefficient alone does not specify cooldown residual strain.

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

Production coaxial evaluation uses nominal cell level 5. The radial and axial subdivisions scale with the square root of pack aspect ratio to keep cells approximately square. Force and critical-field checks sample the pack faces as well as centers. Search screening uses level 2. Coarse screening rejects current exceedance above 20% or stress utilization above 1.35. Fine evaluation rejects field-energy discrepancy above 10%, virial discrepancy above 12%, or coarse-to-fine energy change above 8%. With critical margin below 15%, stress utilization above 85%, or conductor strain above 85% of its limit, repeat at level 7 and require peak-field change below 8%. The numerical acceptance thresholds are engineering assumptions, not certified error bounds.

The stray-field constraint tests 65 polar positions on an enclosing sphere for coaxial packs and 193 spiral directions for general poses. It is the largest sampled field on that surface. Radius and the common laboratory origin are explicit. Coaxial magnetic field components are harmonic in the source-free exterior but discrete surface sampling does not prove the continuous maximum. Increase spatial accuracy before interpreting a near-active field constraint.

Differential evolution uses a population of clamp(4d,8,24) for d active variables, mutation factor 0.7, crossover 0.85, one forced crossover coordinate, and deterministic current-to-bound projection. It initializes with the bounded working point and seeded uniform proposals. Trials use DE/rand/1/bin with three distinct donors excluding their replacement slot. Integer variables are projected after clamping. Scoring can run out of order. Generation acceptance is sorted by trial ID; ties retain deterministic ordering. Bounded grids enumerate mixed-radix coordinates with the first variable varying fastest. The archive keeps up to eight distinct highest-scoring feasible coordinates, and every nondominated discovered point across Wh/kg, stored energy, mass and sampled stray field. Duplicates do not enlarge the frontier.

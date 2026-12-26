# Native axial-shell witnesses

A coaxial stack is a useful control because the original circular-cell field and band/former load path admit an independent calculation. In O1, **four11071 supplies L ≥ 4.367886 Wh/kg on all four levels with fixed hardware**. The shortest name prefixes “four” and “two” indicate how many numerical levels were required in that search. They do not count coils. These are conservative lower bounds for this bounded model, well below the best numerical scores of the Fourier searches.

| Input | Physical packs | Required levels | Minimum Wh/kg | Installed t | Diameter × height, m | Sampled 35 m maximum, mT |
|---|---:|---|---:|---:|---:|---:|
| [four11071](four11071_certificate.json) | 11 graded | 7–10 | 4.367886 | 8,394.743 | 33.8352 × 40.9849 | 515.671 |
| [stack0933](stack0933_certificate.json) | 12 graded | 7–10 | 3.612829 | 10,149.168 | 34.8600 × 41.7596 | 557.381 |
| [stack0931](stack0931_certificate.json) | 12 equal currents | 7–10 | 3.603611 | 10,175.097 | 34.8540 × 40.2196 | 538.601 |
| [two02397](two02397_certificate.json) | 4 graded | 9–10 only | 6.385950 | 5,741.876 | 23.4514 × 39.2785 | 487.903 |

The four-pack example misses the band at levels 7 and 8. All four estimates in its certificate use the same currents, dimensions and walls. The solver has no imposed height cap. The 35 m sphere must still enclose each winding and the supports.

## Input and choices

The [eleven-pack input](native_cases.json) has a 16.423 m bore radius, 0.4285 m build, 3.6899 m winding height, 0.0396 m gaps, 0.2525 m titanium former, carbon bands from 0.0311 to 0.0661 m, 1,000 turns and 5% common fill. Independent co-directed currents are symmetric, from 8,444.7362 A at the ends to 11,832.3332 A in the middle. The winding paths are planar, unlinked and at distinct heights, with no poloidal traversal about a common major ring. The common sleeve and ten bridges form a single load path. Conductor, matrix, bands and Ti supports contribute respectively 772.696, 2,590.803, 347.551 and 4,683.693 t. In the [earlier cases](stack_cases.json) different sleeves can have different thicknesses.

| Level | Grid per pack | Stored MWh | Wh/kg | Margin % | Bearing MPa | Peak T | Worst strength or strain use | Buckling use |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 7 | 2 × 21 | 36.667283 | 4.367886 | 77.76 | 95.822 | 3.056 | 0.9985 | 0.9970 |
| 8 | 3 × 23 | 36.670743 | 4.368299 | 77.59 | 95.836 | 3.101 | 0.9985 | 0.9972 |
| 9 | 3 × 26 | 36.676563 | 4.368992 | 77.54 | 95.868 | 3.112 | 0.9986 | 0.9975 |
| 10 | 3 × 29 | 36.681183 | 4.369542 | 77.48 | 95.890 | 3.124 | 0.9989 | 0.9977 |

The narrowest reserve is strength or strain use near 1. Added system equipment or a tighter field threshold would further restrict this baseline.

## Independent enclosure

[native.py](native.py) verifies this subset of [DOMAIN.md](DOMAIN.md). Inputs are parsed as decimal fractions and checked against a template with the reference materials and independent current overrides. All pack radii and widths are equal, so there is one bore group, no plate and no bore or overlap ambiguity. The exact aspect rule rounds level × √(width/height) and its reciprocal-aspect counterpart by comparing rational squares with half-integer thresholds and checking the caps. No tie occurs in these examples. Cell radii, axial locations and face points are defined by the original grid. Distinct axial planes clear the merging threshold. All cores in a given design and mesh are equal.

[axial_kernel.cpp](axial_kernel.cpp) uses the same [outward binary arithmetic](circular.hpp) as [the wide calculation](WIDE.md). Each per-source-pack coefficient is a sum over equal current fractions. The centered mutual-inductance parameters stay in the direct AGM regime. The probe on the axis uses the exact finite limit. Elsewhere on the probe and the winding points the field is evaluated directly. For each pack check all cell centers and the four face locations at every j/(2 level) for j from zero to twice the level, as in [solver.rs](../../../../src/solver.rs). There is no Fourier-path surface allowance in this shell model. The analysis is axisymmetric. Reflection supplies the other half including the 65-point polar probe. The per-turn pack matrix is positive definite by interval Cholesky, including the scaled pivot check. Multiplying all turns by 1,000 preserves that property. Use the [whole-space field-energy bound](CERTIFICATE.md) with doubled softening as a lower bound. The largest upper estimate of the field discrepancy for four11071 is below 0.54%.

At radius r the ring forces per cell are 2πr i (Bz, −Br) using that cell's ampere-turns i. Sum positive and negative radial forces separately as in the solver. Let s be the cumulative vertical force through a cut. Reflection implies zero total axial force, with zero force on a central plane if it maps to itself. The maximum of s and −s over the gaps and the zero endpoints supplies compression Fc and tension Ft respectively. Telescoping the plane work gives the signed stress integral Σ(r Fr + z Fz). The virial discrepancy is below 0.52% on all four levels of four11071. These symmetry statements are identities, independent of the numerical residual.

For bore radius a, outer winding radius b, sleeve t, band d, height h and full stack span L, the checker implements [BandFormer](../../../../src/mechanics.rs) on its thin-wall branch. Let C = 1.25, S = 1.5 and F = max(Ft,Fc).

    A = π(a²−(a−t)²)                 I = π(a⁴−(a−t)⁴)/4
    pin = inward/(2πah)             pout = outward/(2πbh)
    bearing = C F/(π(b²−a²))        shear = C F/(πah)
    hoop tension = C pout b/d       hoop compression = C pin a/t
    axial compression = C Fc/A      axial tension = C Ft/A

The tested pressure is the maximum of axial bearing, C pin and pout. Check the combined compression and shear interaction, transverse, tensile, winding shear and pressure limits, tube and band strains, external-pressure collapse, axial local buckling and Euler load including the model's 0.25 knockdowns. The conductor strain is the maximum of strand bending, (bearing + C(pin+pout))/65 GPa and axial tensile stress divided by 107 GPa. Peak magnitude and this strain determine the analytic Jc. All inequalities use enclosing intervals, including mass and actual energy. Each bridge has the cross section of the preceding sleeve. The exact band and tube annular volumes are charged.

The interval claims are about the specified finite real equations. Separate integrated floating-point Rust runs, including numerical field integration, are recorded in [evaluations.csv](evaluations.csv). The optional numerical comparison in the checker is a cross-check and has no role in the bounds. These checks do not bound field or stress between samples or certify a continuum coil.

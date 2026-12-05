# Physical-fidelity roadmap

## Qualified operating surfaces
Add measured field–temperature–angle–strain surfaces for each conductor product, tape-width and stabilizer tolerances, hysteretic behavior, calibrated irreversible strain and uncertainty intervals. Distinguish short-sample current from long-length transport data. Collect cryogenic orthotropic coupon measurements and integrated thermal contraction for real supports.

## Electromagnetics
Replace softened cell self terms with adaptive singularity-subtracted area integrals. Add rigorous a posteriori error estimates for peak fields, convergence-controlled three-dimensional cubature, and spatial maximization over a specified keep-out surface. Extend the vacuum model to nonlinear permeability and conducting shields. Validate against field maps and as-built pack positions.

## Structural model replacement
The electromagnetic mesh, material records and pack-load outputs are separate from the section-resultant calculations. Feed a 2D axisymmetric elasticity solver the body-force field and winding/support geometry. Validate stress transfer against thick-cylinder solutions before coupling 3D solid and shell elements. Add contact, insulation shear, transverse cracking, winding tension, cooldown strain, local field perturbation, end effects and global buckling eigenmodes.

## Toroids and helical windings
Validate the implemented bucking cylinder, annular diaphragms, unequal-module ties and helical tributary shells against independent 3D stress fields, strain gauges and measured support reactions. Resolve the local contact area and composite layup at each attachment. Compare finite-core segment predictions with cross-section-resolved helices and the Nomura test article. Extend closure to multiple toroidal revolutions, variable pitch, leads and measured tape orientation. Bound whole-space cubature error independently for tightly wound bundles.

## System boundaries
Add coupled cryogenic heat loads and cooling power, finite quench-detection times, dump resistors and leads, current-sharing transitions, protection energy and electronics mass. Report charge–discharge efficiency, availability and complete-system specific energy only when those subsystems are modeled.

## Search and verification
Use the replaceable geometry builder to extend parameterized families. Preserve seeded reproduction, fixed constraints, immutable trial inputs and separate verification before admitting new families to optimization. Add independent solver comparisons, manufacturing tolerances, uncertainty-aware rankings, and surrogate screening with verified successors. Preserve a measured error budget for each objective and constraint.


# Fluxlab — Next Codex Prompt: Flexible Force-Balanced SMES Architecture Explorer

## Session handoff · 4 December 2026

Resume in `/home/paul/Documents/SuperconductorBatteryProject/fluxlab`. The implementation is partly complete in the working tree on `main` at base commit `dae4d73`. The edits are uncommitted. Run `git status --short` as well as `git diff`. The prompt and three new source files are untracked, so a fresh clone of the base commit would miss them. The original specification follows this handoff.

### What is in the checkout

| Area | Implementation and entry points |
| --- | --- |
| Geometry | `src/model.rs` resolves per-coil dimensions, walls, prestress and material overrides. Freeform uses explicit absolute z coordinates and limits the expanded assembly to 16 physical coils. Positive-z mirror twins can have matched or reversed current. `to_freeform` preserves effective turns, geometry and signed currents. Conversion is available through `/api/freeform` and the Wasm `freeform` operation. Reversed coaxial axes now carry the correct sign in both field and inductance calculations. |
| Electromagnetics | `src/em.rs` discretizes each helical circuit on a common torus. The present geometry uses one toroidal revolution and 1–24 integral poloidal turns for closure. `radius` is the helical centerline minor radius, `major_radius` is R, and `count` is the number of phase-shifted bundles. The matrix, finite-core segment fields and Lorentz loads use this path. A separate whole-space integral samples field energy. `src/solver.rs` returns 3D streamlines, force samples, signed virial contributions and the normalized constraint violation. |
| Structures | `src/mechanics.rs` integrates tension and compression separately along each bore. Stepped formers meet an annular transfer plate above the windings. Its mass, bending, shear and bearing are explicit. The axisymmetric preload model couples the circumferential stiffness of winding, band and former. Toroidal arrays use a bucking cylinder and inter-coil panels. Helices use tributary toroidal shell areas and centering support. These are engineering section models with equilibrium and energy checks. Local stress validation against measurements or finite elements remains open. |
| Optimization | `src/optimizer.rs` and the new `src/evolution.rs` implement feasibility-first selection, topology mutation, spatial crossover, separation repair, optional wall sizing, budgeted finalist refinement, NSGA-II selection and MAP-Elites. The 8 × 8 archive bins by crushing ratio and physical coil count and keeps the highest feasible Wh/kg in each cell. Progress includes best score, feasible count and coverage. Native budgets reach 10,000 evaluations and Wasm budgets reach 2,048. Custom grades are included in discrete material choices. |
| Interface | `Controls.tsx` and the new `web/src/Freeform.tsx` provide conversion, individual coil edits and search settings. `Reports.tsx` has Pareto actions, selectable scatter axes, the archive grid and force diagnostics. `Viewer.tsx`, `scene.ts`, `field.ts` and the new `web/src/viewerGeometry.ts` implement the field and force layers, physical support surfaces, section outlines and stress colors. `Library.tsx` and `main.tsx` handle custom material creation, browser persistence, reset and forwarding the catalog into searches. |

### Verified results

- `cargo test --locked --release` passed all 22 validation tests and both native API tests. New coverage includes signed axial buckling, preload, stepped transfer, reversed axes, mirror expansion, helical loads, custom material indices and repair from intersecting starts. Two legacy toroidal assertions were updated for the new modeled vault. A displaced module still exercises exclusion of an unsupported 3D pose.
- The helical fixture in `src/reference.rs` uses R = 0.9 m, a = 0.3 m, six filaments, 30 turns per filament and 15 A. At pitch 2 the integrated major-radius force was 9.27 N. At pitch 6 it was 1.27 N, with 14.31 J inductive energy, a 10.34% virial residual and a 0.43% field-energy residual. This is a numerical comparison at fixed geometry and current. The independent thin-torus derivative fixture is still present.
- In the two-radius regression at 90 A, the 12 mm plate weighed 46.18 kg and developed about 15 MPa bending stress. Reducing it to 0.2 mm failed the transfer check. Zero thickness failed geometry validation. In the single-coil fixture, 2 MPa band preload reduced energized conductor strain. The 150 MPa preload case failed buckling at 0.001 A.
- The Wasm build script succeeded during development. The TypeScript check and Vite production build passed. The native test that serializes and reverses worker replies runs on the native target. Actual cross-target evolutionary archive parity and the full `npm test` are pending.

### Resume here

1. **Regenerate the startup data before testing the interface.** `public/example.json` still has the old schema. Its baseline lacks `structures` and its report lacks `archive`, both of which the new React components read. `examples/study.json`, `examples/results.json` and `public/validation.json` also predate the changes. Run `cargo run --locked --release -- example` now and repeat after the final solver changes.
2. **Audit genetic bounds and replay.** In `Search::configure`, parameter bounds are applied before `Genome::apply`. The latter overwrites shared geometry and poses, so an explicitly bounded parameter can disagree with the saved trial coordinate. Exercise explicit per-pose bounds, shared helical dimensions, family/connection selection and coil-count limits through proposal, crossover, auto-sizing, scoring and replay. Validate conflicting count bounds. Recheck separation after snapping nearby bores and after resizing walls. Add regressions that compare each archived configuration with the inputs actually scored.
3. **Finish mechanical and geometry edge checks.** Check helical inner-shell clearance at large winding build, mass accounting for mixed supported/unsupported poses, and peak sector loads and attachment stresses for unequal toroidal modules. Check the absolute axial search envelope against the modeled plate extent for assemblies displaced along z. Document the assumptions behind preload, the signed virial split and the 3D force-cancellation metric.
4. **Exercise the packaged runtimes.** Extend `scripts/check-wasm.mjs` with identical seeded GA and MAP-Elites runs on native and actual Wasm. Compare feasible counts, ranked IDs, niche coordinates, occupants and numerical results with tolerances. Include NSGA-II selection if practical. Extend `scripts/check-ui.mjs` to exercise conversion, coil edits, the force layer, Pareto Inspect/Load, a grid-cell load and custom material creation/reset. The production build alone does not exercise these interactions.
5. **Update the documentation and release artifacts.** `docs/MODEL.md`, `docs/ROADMAP.md`, the README and the in-app `Documentation.tsx` still describe the earlier structural and search limits. Refresh the README example numbers from the regenerated report. The packaged Linux executable in `bin/` is also from the previous implementation. Rebuild it if delivering the documented Linux bundle.

The installed Rust toolchain is 1.96.0 and includes `wasm32-unknown-unknown`. Locked Cargo dependencies and `node_modules` were installed. In this shell npm is available through the user's Node 24 installation. Run the final verification from the repository root:

```sh
export PATH="/home/paul/.nvm/versions/node/v24.16.0/bin:$PATH"
cargo fmt --check
cargo test --locked --release
./scripts/build-wasm.sh
cargo run --locked --release -- example
npm run build
npm test
```

---

## Original implementation request

Upgrade Fluxlab from a fixed-template SMES parameter tuner into a flexible, physically rigorous evolutionary architecture explorer capable of discovering diverse, force-balanced, and self-supporting superconducting magnetic energy storage (SMES) designs.

Preserve all existing numerical rigor, reproducibility (seeded native Rayon + Wasm parity), anti-exploit guards, and existing validation tests while making the following upgrades across the Rust solver, optimizer, and React/Three.js frontend.

---

## 1. Flexible Coil Architecture & Per-Coil Structural Sizing (`src/model.rs`)

Move beyond a fixed shape dropdown while keeping existing families as presets/templates:

- Extend `Pose` and `Pack` to support per-coil overrides for:
  - `height: Option<f64>`
  - `band: Option<f64>` (outer tensile reinforcement thickness)
  - `former: Option<f64>` (inner compression/axial support thickness)
  - `prestress_mpa: Option<f64>`
  - Optional per-coil `reinforcement` / `support` material overrides falling back to config defaults.
- Add two new geometry families:
  1. `freeform`: an arbitrary axisymmetric assembly of `1..=16` coils, each with independent `(radius, z, build, height, turns, current, reverse, band, former)` plus an optional `mirror_z: bool` symmetry flag (when enabled, coils with `z > 0` automatically generate mirrored twin coils at `-z` with either matched or reversed polarity so axial equilibrium is preserved cleanly).
  2. `helical`: a parameterized **helically wound force-balanced toroidal coil (FBC)** defined by major radius `R`, minor radius `a`, winding thickness/build, poloidal-to-toroidal pitch/turn ratio (`pitch_number`), number of discrete helical sectors/filaments, and current. Discretize the helical current path into finite-core 3D Biot–Savart segments so inductance, magnetic energy, field-energy cross-check, and Lorentz forces (`J × B`) are computed directly—not only via the thin-torus analytical fixture.
- Fix `Pack::coaxial()` so coils with `axis[2].abs() > 1. - 1e-12` (including `tilt = 180°`) are recognized as coaxial with appropriate current sign.
- Allow converting any preset family (`coaxial`, `pancake`, `concentric`, `opposing`) into an equivalent `freeform` coil list in one click so users can seed freeform edits or evolutionary searches from known shapes.

---

## 2. Mechanical Model Upgrades: Real Force-Balancing, Compression Accounting & 3D Load Paths (`src/mechanics.rs`, `src/solver.rs`)

Ground all force-balancing claims strictly in the magnetic virial theorem (`∫ tr(σ) dV = E_mag`): never allow unmodeled mass or fake "zero-stress" exploits. Instead, accurately model how magnetic field shaping eliminates compressive crushing, buckling, and bending while transferring loads cleanly into high-strength tensile structures:

1. **Fix `BandFormer` physics & enable multi-radius axisymmetric equilibrium**:
   - Track signed axial section forces separately: `axial_tension_n` (max positive tensile resultant) and `axial_compression_n` (max negative compressive resultant). Check buckling (`s_buckle`, `euler_load`) and compressive strength ONLY against `axial_compression_n`, and tensile strength against `axial_tension_n`.
   - Replace the rigid `(packs[j].radius - packs[i].radius).abs() < 1e-9` axial isolation rule with a modeled **inter-radius axisymmetric transfer structure** (end-plates / radial shear webs / tie-rods connecting concentric or stepped-radius formers whenever global `|Σ F_z|` is balanced). Explicitly compute and add the structural mass of these connecting radial webs/plates to `mass.supports`, and check their bending, shear, and bearing stresses against `support` material allowables so the optimizer cannot exploit free load transfer.
   - Fix prestressed overbanding (`prestress_mpa`) using cylindrical radial stiffness coupling (band, winding pack, and inner former): prestress creates initial compression in the winding/former that realistically reduces net tensile conductor strain under energization, while still checking zero-current cooldown/preload compression and buckling on the former and winding.
2. **Add validated structural models for Toroidal Arrays and Helical Force-Balanced Coils**:
   - Implement a `ToroidalStructure` load-path model for `toroidal` arrays: resolve each coil's net inward centering force onto a central bucking cylinder / wedged vault (mass + hoop compression + buckling checks), in-plane bursting forces into coil tension bands, and out-of-plane overturning moments into inter-coil shear panels/struts (mass + shear/bending checks).
   - Implement a `HelicalTorusStructure` load-path model for `helical` FBCs: evaluate minor-radial (`f_a`) and major-radial (`f_R`) Lorentz force distributions along the torus, model toroidal/poloidal tension shells and centering support, and verify virial consistency (`∫ x·f dV ≈ E_mag`) before allowing helical or toroidal designs into the feasible archive.
3. **Add Force-Balance & Self-Crushing Diagnostics to `ResultSet`**:
   - `compression_virial_j` and `tension_virial_j`: separate positive (tensile) and negative (compressive) contributions to the equilibrium virial integral.
   - `crushing_ratio`: `|compression_virial_j| / energy_j` (0 = pure tension, no self-crushing compression waste; higher values indicate energy and mass wasted fighting self-crushing/buckling loads).
   - `force_balance_index`: per-coil and global radial/axial cancellation metrics (e.g., ratio of net unbalanced radial/axial load to gross magnetic pressure load, and stress-uniformity / virial efficiency `K`).

---

## 3. Evolutionary & Quality-Diversity Optimization Engine (`src/optimizer.rs`, `src/wasm.rs`, `src/main.rs`)

Upgrade the optimizer from a single-objective fixed-vector DE into a multi-mode architecture discovery engine while keeping deterministic seeding and Rayon/Wasm parity:

1. **Deb's Feasibility-First Constraint Handling**:
   - Replace the flat `fitness = -1.0` rejection penalty with continuous normalized constraint violation scoring (`violation_score >= 0` across critical current, stress utilization, strain, buckling, geometric overlap, mass/dimension/stray limits).
   - Feasible candidates always beat infeasible ones; among infeasible candidates, lower `violation_score` wins so evolutionary search smoothly repairs overlapping or over-stressed freeform assemblies.
   - Fix the coarse-to-fine 8% energy gate so opposing-current / force-balanced layouts aren't falsely rejected by coarse mesh error (screen opposing layouts at level 3 or verify convergence between levels 5 and 7).
   - Fix `material_choices` so discrete material search includes any user-created custom materials passed in `Search.materials`.
2. **Variable-Topology Genetic Algorithm (`ga`)**:
   - Evolve flexible coil assemblies (`freeform`, `toroidal`, or `helical`) with variable coil count (`1..=16`), independent per-coil geometry, per-coil current/polarity, and per-coil `band`/`former` thickness.
   - Implement domain-specific genetic operators:
     - *Structural mutations*: add a coil, remove a coil, split a coil axially or radially, mirror a coil, flip a coil's current polarity (to discover active shielding / bucking / force-canceling coils), perturb `(r, z, build, height, turns, current)`, and an optional **structural auto-sizing repair** step that adjusts each coil's `band` and `former` thicknesses toward a safe utilization target (~0.85–0.95) before scoring.
     - *Crossover*: spatially sorted (by radius/z) coil-set recombination between two parent designs, followed by non-overlap geometric separation repair.
   - Add **memetic local numerical refinement** (coordinate pattern search or Nelder–Mead) on the top feasible finalists at the end of a run.
3. **Quality-Diversity / Architecture Discovery (`map_elites` and `nsga2`)**:
   - Add an optimization goal selector:
     - `wh_kg`: Maximize gravimetric energy density (Wh/kg).
     - `force_balanced`: Multi-objective / weighted discovery maximizing Wh/kg while minimizing `crushing_ratio` and peak compressive/buckling utilization.
     - `low_stray`: Maximize Wh/kg while minimizing stray field (active magnetic shielding discovery).
     - `diversity` (**MAP-Elites**): Maintain a 2D behavioral archive grid (e.g., X-axis: `crushing_ratio` or `aspect_ratio`, Y-axis: `stray_mt` or `coil_count` / `virial_efficiency`) storing the highest Wh/kg feasible architecture discovered in each niche—so the user gets a gallery of distinct battery concepts rather than a single local optimum.
   - Raise the evaluation budget cap (up to `10_000` in native mode, configurable population size) and stream live best-fitness, feasible count, and diversity archive coverage over SSE / Web Workers.

---

## 4. Interactive Architecture Builder, Force Visualization & UX Fixes (`web/src/`)

1. **Flexible Coil Builder (`web/src/Controls.tsx`)**:
   - Add a **Freeform Architecture** editor tab/drawer alongside presets ("Convert to Freeform" button from any preset):
     - Add, duplicate, mirror (`±z`), delete, and reorder coils.
     - Toggle `z`-mirror symmetry and independent/series/opposing currents.
     - Edit every coil's `(r, z, build, height, turns, current, polarity, band, former)` in consistent units (mm for lengths, A for current), with live per-coil mini force bars showing outward tension vs. inward/axial crushing load.
   - Update `SearchSettings` to select algorithm (`de`, `ga`, `nsga2`, `map_elites`, `grid`), objective mode (`wh_kg`, `force_balanced`, `low_stray`, `diversity`), structural auto-sizing toggle, and topology mutation bounds (min/max coil count, radial/axial envelope).
2. **Interactive Pareto & MAP-Elites Explorer (`web/src/Reports.tsx`)**:
   - Add **Inspect** and **Load** action buttons to every Pareto frontier row (currently missing).
   - Add an interactive **2D Scatter Plot** (Pareto frontier with selectable axes: Wh/kg, kWh, Mass, Stray field, Crushing Ratio, Virial `K`) and a **MAP-Elites Architecture Grid** heatmap where clicking any cell immediately previews/loads that discovered design into the 3D viewport.
   - Display `crushing_ratio`, `tension_virial_j` vs `compression_virial_j`, and per-coil force-balance metrics in `MetricDetails` and `Margins`.
3. **3D & 2D Viewer Upgrades & Bug Fixes (`web/src/Viewer.tsx`, `web/src/scene.ts`, `web/src/field.ts`)**:
   - Add a toggleable **Lorentz Force Vectors** layer in both 3D and 2D section views (color-coded outward tension vs. inward/axial crushing arrows on each coil pack) so users can visually see magnetic force cancellation.
   - Enable field-line rendering for multi-radius, opposing-current, toroidal, and helical assemblies (seed traces around every pack, not only `packs[0].radius`, and support general 3D streamline tracing returned from the Rust solver for non-axisymmetric geometries).
   - Render helical windings, toroidal bucking cylinders, and inter-radius axial support webs/plates accurately in the 3D cutaway and 2D section views.
   - Fix the operator-precedence divide-by-zero bug in `scene.ts:258` (`(mode === "tension" ? r.tensile_pa : r.compressive_pa) || 1`) and fix `canvasScene` stress coloring (`scene.ts:548`) to use the actual stress heatmap instead of flat orange.
4. **Material Library (`web/src/Library.tsx`)**:
   - Add **"Create custom material"** (duplicate any existing superconductor or structural material into a new editable entry with custom ID/name) and **"Reset catalog"** actions, persisted to browser storage and forwarded into optimizer runs.

---

## 5. Validation, Anti-Exploit Tests & Build Artifacts (`tests/validation.rs`, `src/reference.rs`, `docs/MODEL.md`)

- Add automated Rust tests verifying:
  - Multi-radius axisymmetric equilibrium & inter-radius web mass/stress accounting (rejecting designs with zero-mass/undersized webs).
  - Signed axial tension vs. compression (tension does not trigger buckling; compression does).
  - Stiffness-coupled prestress reduces energized conductor tensile strain while still catching unenergized former crushing/buckling.
  - Toroidal centering-force structural model and helical force-balanced torus (confirming reduced radial force near Sato's balanced pitch `balanced_pitch(A)` and virial residual `< 12%`).
  - GA and MAP-Elites determinism under identical seeds, feasibility-first repair from infeasible starts, and Wasm vs. native archive parity.
  - Anti-exploit tests confirming the GA cannot gain fake Wh/kg via intersecting coils, zero structural walls, unmodeled axial webs, or invalid helical pitch.
- Update `docs/MODEL.md` and `docs/ROADMAP.md` to document the new mechanical models, helical discretization, crushing ratio, and evolutionary operators.
- Rebuild the Wasm module (`./scripts/build-wasm.sh`), regenerate reference artifacts (`cargo run --locked --release -- example`), build the frontend (`npm run build`), and verify both `cargo test --locked --release` and `npm test` pass cleanly.

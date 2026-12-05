# Fluxlab — Compute-First 3D Shape Discovery & MCP Engine Prompt

Upgrade Fluxlab from an axisymmetric/template-bounded workbench into a **compute-first, general-shape SMES discovery engine** designed to find the highest physically achievable gravimetric energy density (Wh/kg) for real materials with minimal human intuition—both via high-throughput evolutionary/gradient-free CPU search and via a structured headless CLI + MCP (Model Context Protocol) server that AI agents can drive directly.

Preserve all physical rigor, virial theorem consistency checks (`∫ tr(σ) dV = E_mag`), anti-exploit guards, deterministic seeding, and existing validation tests.

---

## 1. Fix Evolutionary Bugs & Unlock Real Topology Evolution (`src/evolution.rs`, `src/optimizer.rs`)

Fix the concrete bugs that currently cripple shape evolution in 0.2.0:

1. **Stop `repair()` from erasing per-coil mutations (`src/evolution.rs:216-234`)**:
   - Currently, if global `radius`, `build`, or `turns` are present in `s.bounds`, `repair()` sets `p.radius = None`, `p.build = None`, `p.turns = None` on every coil—completely wiping out per-coil shape diversity during `ga`, `nsga2`, and `map_elites`.
   - Fix this so in evolutionary modes (`ga`, `nsga2`, `map_elites`, `cmaes`, `tournament`), global `bounds` define the **allowed envelope/range** for per-coil mutations (e.g., `radius` bound `[0.1, 2.0]` constrains every coil's `p.radius` to `[0.1, 2.0]`) rather than forcing all coils to share one identical scalar value. Only enforce identical shared values if explicitly requested via a `lock_uniform: bool` flag (default `false` in evolutionary modes).
2. **Fix asymmetric overlap repair (`src/evolution.rs:150-196`)**:
   - `separate()` currently pushes every overlapping coil only upward in `+z` (`next = next.max(q.z + spacing)`), breaking `z = 0` symmetry and inducing artificial net axial forces.
   - Replace with symmetric minimal-displacement separation (pushing overlapping pairs apart equally in `±z` or `±r` along the axis of minimum penetration, while strictly preserving `mirror_z` symmetry when active and never allowing coils to drift outside `s.topology.{radial_limit, axial_limit}`).
3. **Allow cross-family tournament evolution (`tournament` algorithm)**:
   - Support evolving and competing multiple distinct physical architecture families (`freeform`, `toroidal`, `helical`, `contour_toroid`, `curve_3d`) inside a single unified `map_elites` or `nsga2` run, tracking the top designs per family and overall.

---

## 2. Decouple Shape Search from Structural Sizing via Inner Minimum-Mass Solver (`src/mechanics.rs`, `src/solver.rs`, `src/evolution.rs`)

Currently the optimizer wastes most evaluations randomly mutating `band`, `former`, `plate_thickness`, and `prestress_mpa` and rejecting infeasible wall thicknesses. Decouple electromagnetic shape search from structural sizing:

1. **Deterministic Inner Structural Sizer (`size_structure`)**:
   - Given any candidate electromagnetic geometry and currents (and computed Lorentz body forces $\mathbf{f} = \mathbf{J} \times \mathbf{B}$), solve deterministically for the **minimum-mass feasible structural dimensions**:
     - Per-coil `band` thickness, `former` thickness, `plate_thickness` (for inter-radius transfer webs/diaphragms), and optimal `prestress_mpa` (solving the cylindrical radial stiffness-coupled system to maximize allowable tensile utilization of high-strength fibers without exceeding the superconductor's strain limit `sc.strain_limit` when energized OR crushing/buckling the former when de-energized!).
     - Use fast analytical closed-form lower bounds followed by 3–6 fixed-point / bisection iterations against the exact `StructuralModel::solve` constraints (stress utilization $\le 1.0$, buckling $\le 1.0$, strain $\le \text{strain\_limit}$, membrane ratio $\le 0.15$ or thick-wall Lamé cylinder extension—see below).
   - Enable `auto_size: true` as the default for evolutionary discovery runs so the outer optimizer focuses 100% of its search budget on **geometry, current distribution, polarity, winding shape, and material selection**.
2. **Lift the thin-wall 15% bottleneck with a validated Thick-Wall Lamé Cylinder option**:
   - High-energy-density SMES designs with high fields (10–25 T) legitimately require `t/r > 0.15` bands or formers.
   - Implement exact axisymmetric **thick-wall Lamé cylinder** radial/hoop stress equations (`σ_θ(r)`, `σ_r(r)`) for bands and formers when `t/r > 0.15` (keeping the thin-wall membrane limit as a cross-check for `t/r <= 0.15`), including orthotropic radial/hoop correction (`k = sqrt(E_θ / E_r)`) for wound carbon/aramid/UHMWPE composites!
3. **Optional Strain-Decoupled Reinforcement Mode**:
   - Explicitly model two selectable mechanical coupling modes on `Config`:
     - `bonded` (default): band and conductor share hoop strain ($\varepsilon_{\text{band}} = \varepsilon_{\text{cond}}$ minus prestress offset), capturing the real carbon-fiber / REBCO strain-compatibility bottleneck.
     - `decoupled` (e.g., rippled/slack winding or sliding external tension rings): conductor carries only local bearing/bending strain while external tension fibers can operate up to their own `reinforcement.strain_limit` and `tensile / safety`, clearly labeled in outputs and diagnostics.

---

## 3. General 3D Parametric Shape Evolution & Virial-Verified Truss/Membrane Structural Solver (`src/model.rs`, `src/em.rs`, `src/mechanics.rs`)

Break out of fixed circular coils so compute can discover genuinely non-obvious optimal magnet geometries (such as constant-tension Princeton D-coils, variable-pitch force-balanced toroids, spherical/ellipsoidal shells, or novel 3D loop architectures):

1. **Two New Parametric 3D Geometry Families**:
   - **`contour_toroid` (Fourier Non-Circular Toroidal & Variable-Pitch Helical Coils)**:
     - Parameterize the poloidal cross-section contour as a truncated Fourier series:
       $$R(\theta) = R_0 + \sum_{k=1}^{4} \left(a_k \cos(k\theta) + b_k \sin(k\theta)\right), \qquad Z(\theta) = \sum_{k=1}^{4} \left(c_k \sin(k\theta) + d_k \cos(k\theta)\right)$$
     - Support both **discrete toroidal coils** ($N$ identical coils spaced azimuthally around $Z$—capable of discovering Princeton constant-tension D-coils, oval, or racetrack coils) AND **variable-pitch continuous helical windings** where toroidal angle is modulated by harmonics:
       $$\phi(\theta) = \frac{\theta}{n_{\text{pitch}}} + \sum_{k=1}^{3} \alpha_k \sin(k\theta)$$
       allowing the optimizer to cancel both major-radial and minor-radial crushing forces simultaneously!
   - **`curve_3d` (General 3D Closed-Loop Filament/Bundle Coils)**:
     - Represent $1..=8$ independent 3D closed space curves using truncated 3D Fourier series $\mathbf{r}_i(t) = \mathbf{c}_i + \sum_{m=1}^{4} (\mathbf{u}_{i,m}\cos(mt) + \mathbf{v}_{i,m}\sin(mt))$, with optional rotational symmetry ($C_n$ around $Z$) and equatorial mirror symmetry ($Z \to -Z$).
     - Discretize each curve into finite-core straight/curved current segments with exact cross-sectional area (`build × height`), enforcing minimum segment-to-segment clearance (no self-intersection or coil-to-coil intersection) and minimum bend radius (to respect conductor strain limits!).
2. **Exact 3D Finite-Core Segment Electromagnetics (`src/em.rs`)**:
   - Generalize `Mesh` to evaluate finite-core 3D filament/bundle segments (using exact analytical finite-core straight-segment Biot–Savart and Neumann mutual inductance formulas, with GMD core regularization for self-inductance), sharing the same PSD inductance matrix check, whole-space field-energy cross-check, and Lorentz body-force quadrature $\mathbf{f}_i = I_i (\Delta \mathbf{l}_i \times \mathbf{B}_i)$.
   - Vectorize/optimize the inner segment loops cleanly for high throughput under Rayon.
3. **General 3D Minimum-Mass Equilibrium Structural Solver (`TrussMembraneModel`)**:
   - To honestly evaluate *any* 3D coil geometry without hand-coding a bespoke structural formula for every shape, implement a **general 3D ground-structure equilibrium solver** (`StructuralModel` implementation) for `contour_toroid` and `curve_3d`:
     - Construct a deterministic 3D structural node/bar ground-structure connecting the discretized coil force nodes (including perimeter tension ties along the coil tangent, chordal/cross-bore tension ties, and central compression/bucking members where needed).
     - Solve the static equilibrium minimum-mass linear program:
       $$\min_{t \ge 0,\; c \ge 0} \;\sum_e L_e \left( \frac{\rho_t}{\sigma_{t,\text{allow}}} t_e + \frac{\rho_c}{\sigma_{c,\text{allow}}(L_e)} c_e \right) \quad \text{subject to} \quad \mathbf{A}(\mathbf{t} - \mathbf{c}) = \mathbf{f}_{\text{Lorentz}}$$
       using a clean, deterministic self-contained Rust LP solver (revised simplex or primal-dual interior-point / ADMM with strict equilibrium residual check $\|\mathbf{A}(\mathbf{t}-\mathbf{c}) - \mathbf{f}\|_\infty \le 10^{-6}\|\mathbf{f}\|_\infty$), charging both tensile mass (`t_e`), compressive + Euler-buckling-adjusted mass (`c_e`), and local conductor bearing/bending reinforcement mass!
     - **Strict anti-exploit & virial verification**:
       - Verify $\sum_e L_e (t_e - c_e) \approx \sum_i \mathbf{x}_i \cdot \mathbf{f}_i \approx E_{\text{mag}}$ (the discrete Michell/virial theorem identity holds *exactly* for every self-equilibrated truss!).
       - Reject any configuration whose equilibrium residual fails, whose force-balance/virial residual exceeds tolerance, or whose bars intersect forbidden keep-out zones if specified.
     - Clearly tag structural results with `"model": "truss_membrane_lp"` vs `"band_former"` so users and agents always know the exact mechanical fidelity level.

---

## 4. High-Throughput Headless Compute Engine, Diagnostics & MCP Server (`src/main.rs`, `src/mcp.rs`, `src/optimizer.rs`)

Make Fluxlab a fast, scriptable, AI-drivable research tool without sacrificing the existing Axum web UI:

1. **Structured Bottleneck Diagnostics (`Diagnostics` on `ResultSet`)**:
   - Compute and serialize a `diagnostics` breakdown on every evaluation:
     - `theoretical_material_wh_kg`: $(\sigma_{t,\text{allow}} / \rho_t) / 3600$ (for the chosen reinforcement material)
     - `virial_efficiency_k`: effective $K_{\text{eff}}$
     - `crushing_tax_fraction`: fraction of structural mass caused by compression/buckling ($\chi$ penalty)
     - `strain_compatibility_utilization`: ratio of actual peak fiber stress to `reinforcement.tensile / safety` (explicitly exposing when superconductor strain limit caps fiber strength!)
     - `conductor_mass_fraction` and `structural_mass_fraction`
     - `active_constraints`: ranked list of the tightest constraints (`critical_current`, `band_tension`, `conductor_strain`, `former_buckling`, `stray_field`, etc.) with exact headroom values.
2. **High-Throughput Headless CLI (`src/main.rs`)**:
   - Add dedicated headless subcommands running across all Rayon threads with up to `100_000+` evaluations and zero web overhead:
     - `fluxlab evolve <study.json> --budget 20000 --checkpoint run.jsonl --resume run.jsonl --out results.json`: runs `ga`, `nsga2`, `map_elites`, `cmaes` (add a clean **CMA-ES** implementation for continuous Fourier/curve optimization!), or `tournament` with periodic JSONL checkpointing, clean `SIGINT` graceful stop, and top-K archive export.
     - `fluxlab batch <configs.jsonl>`: evaluates a batch of candidate configurations in parallel and streams JSONL results + diagnostics.
     - `fluxlab diagnose <config.json>`: prints a detailed energy-density loss waterfall and active constraint report.
3. **Built-in MCP (Model Context Protocol) Stdio Server (`fluxlab mcp` / `src/mcp.rs`)**:
   - Implement a lightweight, spec-compliant JSON-RPC 2.0 MCP server over `stdin`/`stdout` (zero heavy external dependencies; pure Rust `serde_json` + `tokio`) exposing clean, well-typed tools for Codex / AI agents:
     - `list_materials`: returns all superconductors and structural materials with key properties (`σ/ρ`, `strainLimit`, `Tc`, `Bc2`).
     - `evaluate_config`: evaluates any `Config` (including `freeform`, `contour_toroid`, `curve_3d`, `helical`, `toroidal`) with optional `auto_size: true`, returning `ResultSet` + `Diagnostics`.
     - `evaluate_batch`: parallel Rayon evaluation of up to 256 candidate configs in one tool call.
     - `run_evolution`: launches a bounded seeded `ga` / `cmaes` / `map_elites` / `tournament` search and returns ranked finalists, Pareto frontier, MAP-Elites grid summary, and rejection stats.
     - `compare_designs`: side-by-side physics & virial-loss diff between 2–8 candidate configurations.
     - `export_to_workspace`: saves a discovered configuration JSON so the user can open/inspect it immediately in the 3D web workbench (`GET /api/workspace` or drag-and-drop JSON import in the React UI!).
4. **Minimal Web UI Sync (`web/src/`)**:
   - Keep the UI clean and uncluttered:
     - Add **"Import Config / Study JSON"** button in the workspace header so any design discovered via `fluxlab evolve` or `fluxlab mcp` can be loaded straight into the 3D viewer in one click.
     - Render `contour_toroid` and `curve_3d` coils (plus solved truss/membrane members as toggleable structural lines) in `scene.ts` and `viewerGeometry.ts`.
     - Display the **Virial Loss Waterfall / Active Bottlenecks** panel inside `MetricDetails` and `Margins`.
     - Add one-click preset templates in `SearchSettings` for high-energy-density compute runs (e.g., *REBCO + Carbon Fiber Freeform*, *Fourier D-Toroid Discovery*, *Variable-Pitch Helical FBC*, *3D Curve Discovery*).

---

## 5. Validation, Benchmarks & Build Verification (`tests/validation.rs`, `docs/MODEL.md`)

Add rigorous automated Rust tests covering:
- `evolution.rs` regression tests proving `ga`/`map_elites` actually mutate independent per-coil radii/heights/builds even when global bounds are present, and `separate()` preserves `z = 0` symmetry.
- `size_structure` convergence tests verifying minimum-mass feasible sizing and thick-wall Lamé cylinder agreement with thin-wall hoop stress as `t/r -> 0` and exact analytical thick-wall solution at `t/r = 0.3`.
- Strain-compatibility test confirming bonded carbon-fiber + REBCO is capped by REBCO `0.4%` strain unless prestress or `decoupled` mode is used.
- `contour_toroid` & `curve_3d` tests: circular-contour special case matches analytical circular loop & toroidal array inductance/energy within tolerance; Fourier D-coil benchmark achieves lower bending/crushing than a circular toroidal coil of equal bore/energy; `TrussMembraneModel` satisfies exact discrete equilibrium $\|\mathbf{A}(\mathbf{t}-\mathbf{c})-\mathbf{f}\|_\infty < 10^{-6}\|\mathbf{f}\|_\infty$ and virial identity $|\sum L_e(t_e-c_e) / E_{\text{mag}} - 1| < 0.12$.
- CMA-ES and `tournament` determinism tests under identical seeds.
- MCP JSON-RPC protocol tests (`initialize`, `tools/list`, `tools/call` for `evaluate_config`, `evaluate_batch`, `run_evolution`, and invalid input error handling).
- Update `docs/MODEL.md` and `README.md` (including how to register `fluxlab mcp` with Codex / Claude / MCP clients).
- Rebuild Wasm (`./scripts/build-wasm.sh`), regenerate fixtures (`cargo run --locked --release -- example`), build frontend (`npm run build`), and verify `cargo test --locked --release` and `npm test` pass cleanly.

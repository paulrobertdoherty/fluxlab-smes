# Fluxlab — SMES Configuration Optimizer

Fluxlab is an interactive theoretical research workbench for superconducting magnetic energy storage. It searches a bounded, reproducible design space for the highest stored magnetic energy per kilogram of modeled magnet assembly.

The [magnet optimization study](discoveries/headroom/optimality/campaign/README.md) records the latest design comparisons, verification steps and open questions. See the [progress graph](discoveries/headroom/progress/progress.png) for earlier milestones.

## Run the application

Use Rust 1.88 or newer, Node.js 22 or newer, and npm. The lockfiles pin the Rust and JavaScript dependencies. The repository includes a built WebAssembly engine, a numerical reference suite and a reproducible demonstration study.

```sh
npm ci
npm run build
cargo run --locked --release
```

The downloadable Linux x86-64 bundle also includes the built frontend and native executable. From its extracted project directory, run `./bin/fluxlab-linux-x86_64`.

Open **http://127.0.0.1:3000**. The Axum server serves the built React application, evaluates the Rust model and streams Rayon search progress over Server-Sent Events. Set `FLUXLAB_ADDR` to choose another bind address. Set `RAYON_NUM_THREADS` to limit native CPU parallelism. The server is designed for trusted local use.

For a standalone frontend, run `npm run dev:web`, or serve `dist/` with any static HTTP host. Static hosting uses the same Rust numerical library compiled to WebAssembly, with a controller worker and up to four independent scoring workers. The browser detects the native API from its health response. No remote compute, fonts or chart services are required by the static edition.

### Rebuild the numerical artifacts

```sh
rustup target add wasm32-unknown-unknown
./scripts/build-wasm.sh
cargo run --locked --release -- example
npm run build
```

The example command regenerates the reference study, its archive, the initial field raster and streamlines, numerical benchmark results, and the native evolutionary parity fixtures in `examples/evolution-validation.json`. Rebuild the Wasm and reference files after changing solver or catalog code. Material edits made inside the application stay in browser storage and in exported studies.

## Verification

```sh
cargo test --locked --release
npm test
```

The Rust tests cover circular-loop fields, long-solenoid fields and inductance, mutual inductance, reversal, reciprocity, matrix positivity, magnetic pressure, hoop stress, integral energy, virial consistency, mesh refinement, the Kozak stack, REBCO angular data and a force-balanced reference derivative. Other tests exercise 3D toroidal integration, resultant balance, crossing envelopes, zero structural thickness, critical limits, infeasible archives, homogeneous K, deterministic parallel reproduction, bounded grids and fixed inputs. Axum requests run through the real router in process, including SSE completion and cancellation.

The web suite type-checks and bundles the production application, then compares the compiled Wasm and native search archives with reversed worker completion order. DOM integration tests exercise the built React application, software-rendered geometry, field and section views, material editing, parameter controls, data export, optimization and inspection. The DOM suite uses an in-process document and real CPU drawing surface; hardware WebGL, browser layout and native download dialogs require a browser.

## Use the workbench

1. Select a family in **Design parameters**. A change of family loads that family's nominal winding arrangement. Edit dimension fields in mm and commit them with Enter or by leaving the field. The solver API uses SI.
2. Choose a conductor, tension band and compression former in **Materials**. The material library allows edits to directional properties, operating conditions and normalized angular critical-current data. Each numerical parameter has a provenance label.
3. Set any mass, envelope, capacity or sampled stray-field constraints. **Advanced parameters** controls outer radius, electrical connection, fill, component thickness, prestress and per-coil position, orientation, direction, turns and winding overrides.
4. Open **Convert to Freeform** on an axial preset to edit individual coils, material grades, polarity or mirror symmetry. **Helical torus** starts with six 30-turn bundles at 15 A. The **Material library** can duplicate a selected grade into a custom ID and reset the browser catalog.
5. Use the chevron beside **Run optimization** to choose differential evolution, grid, GA, NSGA-II, MAP-Elites, CMA-ES or a cross-family tournament. The discovery presets load material, geometry and search bounds together. Set primary coordinate bounds, minimum/maximum physical coil counts, absolute radial and axial limits, population, budget and seed. Explicit per-pose current coordinates require independent circuits. The native web workbench accepts 10,000 trials, browser workers accept 2,048 and headless native runs accept 1,000,000.
6. Run the search. Cancellation takes effect at a generation boundary and retains fully evaluated generations. Results include a ranked archive, four-objective Pareto frontier, verification residuals and rejection reasons. Inspect or load a Pareto point, compare scatter axes, or click an occupied architecture-grid cell to load the highest-density design found in that niche. The best accepted result is loaded if the working configuration has not changed during the run.
7. Drag the model to orbit, scroll to zoom, click a pack to inspect it, or toggle components in the legend. The viewer shows cutaway reinforcement and representative winding courses. Rust integrates 3D field traces for each pack. Force arrows show normalized directions, and the section viewer intersects the surfaces with the x–z plane. The stress color modes show per-pack section estimates. **Calculated quantities** opens all metrics, component masses, coil forces and the inductance matrix.
8. Export a study JSON, full results JSON, ranked CSV or frontier CSV. Full results contain both the current working evaluation and the archived search's own settings. Candidate IDs are zero-based internally and one-based in the UI and CSV.

## Headless discovery

Build once with `cargo build --locked --release`. Run these commands from the repository root. The first starts a Fourier-contour study. Ctrl-C finishes the current generation and writes the partial archive. The second command resumes from the last complete generation.

```sh
target/release/fluxlab evolve examples/contour-study.json --budget 20000 --top-k 12 --checkpoint run.jsonl --out results.json
target/release/fluxlab evolve examples/contour-study.json --budget 20000 --top-k 12 --resume run.jsonl --out results.json
target/release/fluxlab diagnose examples/helical.json
target/release/fluxlab batch configs.jsonl > evaluations.jsonl
```

Each batch line accepts a raw config or an object with `config` and optional `auto_size`. Outputs retain input order and line numbers, including individual input errors. A journal records the study and completed generation scores. Resume uses the same seed, bounds, budget and archive size. A partial final line is recoverable. New checkpoint files must have a fresh name. Archive size defaults to eight.

Use `algorithm: "tournament"` to compete freeform, toroidal, helical, Fourier toroidal and spatial-curve windings. A `families` array selects a subset for tournament, NSGA-II or MAP-Elites. Results contain the overall ranking, top feasible design per family, Pareto frontier, occupied cells and rejection counts. `diagnose` returns machine-readable material, crushing, structural and assembly density stages with ranked constraint headroom.

**Import Config / Study JSON** accepts a config, study, CLI archive or exported workbench report. Dropping the file into the workspace also imports it. CLI archives open their highest-ranked design. A study imported into the browser uses the local engine’s evaluation cap.

### MCP clients

From this directory, register the release binary with either local client. Both examples assign the same workspace file to Fluxlab. Start the web workbench from this directory or set `FLUXLAB_WORKSPACE` to that file when starting it.

```sh
codex mcp add fluxlab --env "FLUXLAB_WORKSPACE=$PWD/fluxlab-workspace.json" -- "$PWD/target/release/fluxlab" mcp
claude mcp add --env "FLUXLAB_WORKSPACE=$PWD/fluxlab-workspace.json" --transport stdio fluxlab -- "$PWD/target/release/fluxlab" mcp
```

Other stdio clients can launch the absolute binary path with `args` set to `["mcp"]`. The server negotiates the protocol version at initialization and reserves stdout for newline-delimited JSON-RPC. [Codex MCP configuration](https://developers.openai.com/codex/mcp) · [Claude Code stdio configuration](https://code.claude.com/docs/en/mcp#option-3-add-a-local-stdio-server) · [MCP lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)

| Tool | Inputs and output |
| --- | --- |
| `list_materials` | Catalog, specific tensile strengths and a complete starter config |
| `evaluate_config` | `config`, optional `auto_size`. Returns the effective config and verified result |
| `evaluate_batch` | `configs` with 1–256 entries and optional `auto_size`. Returns ordered outcomes |
| `run_evolution` | `study` with up to 10,000 evaluations. Returns the search report |
| `compare_designs` | 2–8 `configs`. Returns results and differences from the first design |
| `export_to_workspace` | `config`. Saves it for **Load MCP design** in the native workbench and `GET /api/workspace` |

## Reproducible example

```sh
cargo run --locked --release -- search examples/study.json > reproduced.json
cargo run --locked --release -- search examples/freeform-study.json > freeform-results.json
cargo run --locked --release -- evaluate examples/helical.json > helical-results.json
```

The supplied study uses three coaxial coils, NbTi, a high-strength steel band and a stainless-steel former. Four active variables are inner radius, winding build, operating current and turns. Differential evolution uses seed 42 and 64 evaluations.

| Quantity | Reference configuration | Best feasible configuration discovered |
| --- | ---: | ---: |
| Stored energy | 0.05173 kWh | 0.16642 kWh |
| Modeled magnet mass | 488.06 kg | 593.22 kg |
| Gravimetric density | 0.105995 Wh/kg | 0.280534 Wh/kg |
| Sampled peak winding field | 1.630 T | 3.110 T |

The native example accepts 46 of 64 evaluations. Its highest-ranked configuration is C–016. Its field-energy residual is 0.45% and its equilibrium virial residual is 1.55%. Repeating the seed and inputs reproduces the trial sequence. Small platform-dependent floating-point differences are possible. Rankings apply to the selected budget and modeled assembly. [Full archive](examples/results.json)

The six-bundle helical fixture has R = 0.9 m, a = 0.3 m, 30 turns per bundle and 15 A. The integrated major-radius force decreases from 9.45 N at pitch 2 to 1.34 N at pitch 6. At pitch 6 the inductive energy is 14.87 J. The force-moment and field-energy residuals are 9.29% and 7.03%. This tests a pitch trend and the numerical consistency thresholds. Local shell and attachment stress predictions need independent validation.

To regenerate the downloadable Linux release after a source change, build the native executable for Linux x86-64, rebuild the Wasm, regenerate the example and build the frontend. Run `python3 scripts/package-release.py --binary target/release/fluxlab` from the project root. This creates `public/downloads/fluxlab-smes.zip` and copies it to the built site. The distribution contains the executable, built web application, source, lockfiles, tests and references. The extracted copy omits a nested ZIP. To add its download button locally, run `npm run bundle` using the included executable.

## Physical scope

The optimizer supports single, coaxial, pancake, concentric, opposing-current and mirrored freeform axial assemblies. Stepped bores transfer load through massed annular plates. Canonical toroidal arrays use a bucking cylinder, diaphragms and attachment checks. Closed helical circuits use a finite-core 3D electromagnetic model, tributary shells and centering support. Fourier contours and general closed curves use spatial segment fields and a free, pin-jointed ground structure. Reports identify the structural model and mechanical coupling. Unsupported poses are excluded. Model admission requires thermal, strain, load-path, structural, envelope and numerical checks. Local stress predictions still require independent validation against measurements or finite-element analysis.

Reported density is **magnet-assembly energy density**. The mass model includes stabilized conductor, winding matrix, reinforcement, the connected former and optional auxiliary mass. Complete-system density requires independent mass accounting for refrigeration, shielding, conversion electronics, quench protection, insulation vessels and installation. Material assumptions and discretization tolerances limit the interpretation of every feasible result. Fluxlab is a theoretical simulation tool.

## Sources and numerical model

- [Mathematical model and discretization](docs/MODEL.md)
- [Referenced material properties and published comparisons](docs/REFERENCES.md)
- [Physical-fidelity roadmap](docs/ROADMAP.md)
- [Editable material database](data/materials.json)
- [Release benchmark measurements and tolerances](public/validation.json)

## Architecture and API

| Path | Responsibility |
| --- | --- |
| `src/model.rs` | Material validation, bounded geometry families, pack poses and envelope checks |
| `src/shapes.rs`, `src/truss.rs` | Fourier centerlines, clearance and bending checks, ground-structure equilibrium and member sizing |
| `src/cma.rs`, `src/headless.rs`, `src/mcp.rs` | Covariance adaptation, native compute commands, generation journals and stdio tools |
| `src/em.rs` | Finite-cell Biot–Savart fields, elliptic integrals, inductance matrix, all-space field-energy integration |
| `src/mechanics.rs` | Body-force input contract, replaceable structural model, hoop and axial load paths, failure and buckling checks |
| `src/solver.rs` | Coupling, critical surfaces, numerical gates, field raster and physical quantities |
| `src/evolution.rs` | Coil-set crossover, mutation, separation repair, wall sizing and NSGA-II selection |
| `src/optimizer.rs` | Seeded proposals, bounded numerical search, parallel scoring and feasible archives |
| `src/wasm.rs` | Length-prefixed JSON ABI and independent worker-local search state |
| `src/main.rs` | Axum HTTP/SSE, cancellation, CLI entry points and example generation |
| `web/src/` | React/TypeScript workbench, Three.js viewer, software projection, calculated rasters and comparison tools |

A new structural implementation implements `StructuralModel::solve` and can be passed to `evaluate_with`. The interface provides pack geometry, sector/ring forces, cell volumes, positions and radial unit vectors. It returns section response, supported-domain status, mass and stress integral. The screening mass assumption must be updated when registering a new mechanical model with the optimizer.

| Method | Route | Input or output |
| --- | --- | --- |
| GET | `/api/health`, `/api/defaults` | Runtime identity, default reproducible search |
| POST | `/api/evaluate` | Configuration → verified physical quantities and violations |
| POST | `/api/freeform` | Axial preset → explicit freeform assembly with equivalent signed currents |
| POST | `/api/map` | Configuration → x–z field raster, in-plane vectors and full field magnitude |
| POST | `/api/jobs` | Search settings → job ID |
| GET | `/api/jobs/{id}/events` | SSE JSON progress snapshots and terminal archive |
| POST | `/api/jobs/{id}/cancel` | Request cancellation at the next generation boundary |

A study JSON contains `config`, `bounds`, `algorithm`, `budget` and `seed`, with optional edited material records. A raw configuration can also be evaluated with `cargo run --release -- evaluate config.json`. Invalid input returns HTTP 422. A valid but physically infeasible design returns its violations. Native jobs and snapshots are held in bounded process memory.


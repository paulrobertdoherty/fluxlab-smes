# Fluxlab — SMES Configuration Optimizer

Fluxlab is an interactive theoretical research workbench for superconducting magnetic energy storage. It searches a bounded, reproducible design space for the highest stored magnetic energy per kilogram of modeled magnet assembly.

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

The example command regenerates the immutable reference study, its results, the initial field raster and the published verification fixtures. Rebuild the Wasm and reference files after changing solver or catalog code. Material edits made inside the application stay in browser storage and in exported studies.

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
4. Use the chevron beside **Run optimization** to edit the search method, seed, budget and active variables. Unlisted parameters are fixed. Add material, connection and family indices for discrete search. Individual coil variables use zero-based pack indices. A fixed pack override takes precedence over a shared variable.
5. Run the search. Cancellation takes effect at a generation boundary and retains fully evaluated generations. Results include a ranked archive, four-objective Pareto frontier, verification residuals and rejection reasons. The best accepted result is loaded if the working configuration has not changed during the run.
6. Drag the model to orbit, scroll to zoom, click a pack to inspect it, or toggle components in the legend. The viewer shows cutaway reinforcement and representative winding courses. Field traces are integrated from a calculated meridional raster. The stress color modes show per-pack section estimates. **Calculated quantities** opens all metrics, component masses, coil forces and the inductance matrix.
7. Export a study JSON, full results JSON, ranked CSV or frontier CSV. Full results contain both the current working evaluation and the archived search's own settings. Candidate IDs are zero-based internally and one-based in the UI and CSV.

## Reproducible example

```sh
cargo run --locked --release -- search examples/study.json > reproduced.json
```

The supplied study uses three coaxial coils, NbTi, a high-strength steel band and a stainless-steel former. Four active variables are inner radius, winding build, operating current and turns. Differential evolution uses seed 42 and 64 evaluations.

| Quantity | Reference configuration | Best feasible configuration discovered |
| --- | ---: | ---: |
| Stored energy | 0.05173 kWh | 0.16594 kWh |
| Modeled magnet mass | 488.06 kg | 593.22 kg |
| Gravimetric density | 0.105995 Wh/kg | 0.279725 Wh/kg |
| Sampled peak winding field | 1.630 T | 3.058 T |

The native example accepts 46 of 64 evaluations. The highest-ranked configuration is C–016. Its field-energy residual is 1.75% and equilibrium virial residual is 2.65%. The full numerical values are in [examples/results.json](examples/results.json). Repeating the seed and inputs reproduces trial order; last-bit elementary-function differences across platforms can occur. The archive concerns this budget and these material assumptions. Global optimality has not been established.

## Physical scope

The optimizer ranks single cylindrical solenoids, multiple coaxial solenoids, stacked pancakes, concentric solenoids and opposing-current axial configurations. Toroidal circular arrays and general isolated coil poses support electromagnetic inspection, including mutual inductance, net forces, torques and an independent 3D field-energy integral. Three-dimensional bending, centering-force support and overturning load transfer must be solved before such configurations can enter the feasible archive. The helical torus reference check is an analytical extension benchmark.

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
| `src/em.rs` | Finite-cell Biot–Savart fields, elliptic integrals, inductance matrix, all-space field-energy integration |
| `src/mechanics.rs` | Body-force input contract, replaceable structural model, hoop and axial load paths, failure and buckling checks |
| `src/solver.rs` | Coupling, critical surfaces, numerical gates, field raster and physical quantities |
| `src/optimizer.rs` | Seeded proposals, bounded numerical search, parallel scoring and feasible archives |
| `src/wasm.rs` | Length-prefixed JSON ABI and independent worker-local search state |
| `src/main.rs` | Axum HTTP/SSE, cancellation, CLI entry points and example generation |
| `web/src/` | React/TypeScript workbench, Three.js viewer, software projection, calculated rasters and comparison tools |

A new structural implementation implements `StructuralModel::solve` and can be passed to `evaluate_with`. The interface provides pack geometry, sector/ring forces, cell volumes, positions and radial unit vectors. It returns section response, supported-domain status, mass and stress integral. The screening mass assumption must be updated when registering a new mechanical model with the optimizer.

| Method | Route | Input or output |
| --- | --- | --- |
| GET | `/api/health`, `/api/defaults` | Runtime identity, default reproducible search |
| POST | `/api/evaluate` | Configuration → verified physical quantities and violations |
| POST | `/api/map` | Configuration → x–z field raster, in-plane vectors and full field magnitude |
| POST | `/api/jobs` | Search settings → job ID |
| GET | `/api/jobs/{id}/events` | SSE JSON progress snapshots and terminal archive |
| POST | `/api/jobs/{id}/cancel` | Request cancellation at the next generation boundary |

A study JSON contains `config`, `bounds`, `algorithm`, `budget` and `seed`, with optional edited material records. A raw configuration can also be evaluated with `cargo run --release -- evaluate config.json`. Invalid input returns HTTP 422. A valid but physically infeasible design returns its violations. Native jobs and snapshots are held in bounded process memory.


# Fluxlab — Weekend Autonomous SMES Shape Discovery Campaign

You are an autonomous computational physicist and optimization engineer using **Fluxlab** (via its `fluxlab` MCP server and its native headless CLI `./bin/fluxlab-linux-x86_64`) to discover the highest physically feasible **gravimetric energy density (Wh/kg)** superconducting magnetic energy storage (SMES) designs achievable with **existing, real-world materials**.

**DO NOT edit any solver, physics, material-database, or test code.** Treat the Rust physics engine as ground truth. Your job is strictly to explore, hypothesize, run large compute searches, analyze bottleneck diagnostics, iterate, and save every distinct winning design as a standalone file ready for 3D inspection in the Fluxlab web viewer.

---

## Ground Rules & Scientific Integrity

1. **Real materials only:** Call `list_materials` first and use ONLY existing real-world catalog materials (`nbti`, `nb3sn`, `rebco`, `mgb2` × `carbon`, `aramid`, `uhmwpe`, `titanium`, `steel`, `stainless`). Do not invent hypothetical super-materials or relax `safety` below `1.5` or `concentration` below `1.25`.
2. **Track both mechanical coupling regimes separately:**
   - **Track A (`coupling: "bonded"`)**: Realistic bonded winding where superconductor strain limits reinforcement fiber strain (must exploit prestress, force-balancing, and high-modulus support).
   - **Track B (`coupling: "decoupled"`)**: Strain-decoupled reinforcement (e.g., rippled/slack winding or sliding external tension rings) where high-strength fibers can operate near full tensile allowable.
3. **Track two practical size regimes (since SMES Wh/kg scales strongly with stored energy):**
   - **Compact / Mobile Scale:** Total magnet mass $\le 1{,}000\text{ kg}$ (and also note the best design $\le 500\text{ kg}$).
   - **Unconstrained / Utility Scale:** No mass cap (reasonable physical envelope up to e.g. 20 m radius) to find the true asymptotic Wh/kg ceiling for real materials.
4. **Verify every finalist:** Every design you save must pass `evaluate_config` with `feasible: true`, valid virial and field-energy residuals, and zero constraint violations. Never report an infeasible or unverified number.
5. **Compute efficiency:** Use MCP tools (`list_materials`, `evaluate_config`, `evaluate_batch`, `compare_designs`, `run_evolution`) for rapid hypothesis testing and diagnostics, and use the native headless CLI (`./bin/fluxlab-linux-x86_64 evolve ... --checkpoint ... --out ...`) for heavy compute runs (`10,000`–`50,000+` evaluations) so all CPU cores stay saturated and progress is safely checkpointed.

---

## Campaign Plan

### Phase 1 — Material & Coupling Landscape Scan
1. Call `list_materials` and inspect `specificTensileJPerKg`, `strainLimit`, `young`, `compressive`, and `Je(B, T, θ)` for every conductor and structural grade.
2. Run a structured `evaluate_batch` sweep (`auto_size: true`) across top material pairs (especially `rebco` + `carbon` / `aramid` / `uhmwpe` / `titanium` / `steel`, and `nb3sn` / `mgb2` where high fields exceed REBCO's 8 T measured curve cutoff!) at multiple physical scales (`R = 0.2 m, 0.5 m, 1.5 m, 5.0 m`).
   - *Important check:* Check `rebco`'s measured curve field limit (8 T) vs `nb3sn` (higher `Bc2` at 4.2 K) and `rebco` operating temperature (15–20 K). Determine which conductor + reinforcement combinations actually dominate at compact vs. large scales!
3. Record the `diagnostics` breakdown (`theoretical_material_wh_kg`, `virial_efficiency_k`, `crushing_tax_fraction`, `strain_compatibility_utilization`, `active_constraints`) for each material pair.

### Phase 2 — Broad Cross-Family Architecture Tournament
Run large, seeded multi-family searches (`tournament` and `map_elites`) with `auto_size: true` across ALL flexible geometry families:
- `freeform` (multi-coil asymmetric & `mirror_z` axisymmetric stacks, graded radii, opposing-current shaping/shielding coils)
- `toroidal` (multi-coil discrete toroidal arrays)
- `helical` (force-balanced helical toroids across pitch numbers)
- `contour_toroid` (Fourier-parameterized non-circular toroidal D-coils AND variable-pitch helical contours)
- `curve_3d` (general 3D closed Fourier curves with $C_n$ / equatorial symmetry)

Run separate tournaments for:
1. **Track A (`bonded`) — Compact ($\le 1{,}000\text{ kg}$)**
2. **Track A (`bonded`) — Unconstrained scale**
3. **Track B (`decoupled`) — Compact ($\le 1{,}000\text{ kg}$)**
4. **Track B (`decoupled`) — Unconstrained scale**

Use budgets of `5,000`–`25,000` trials per study via headless `evolve` with checkpoints saved under `discoveries/checkpoints/`.

### Phase 3 — Diagnostics-Driven Deep Refinement (Iterate!)
After each major search round, run `./bin/fluxlab-linux-x86_64 diagnose` (or inspect `diagnostics` from `evaluate_config`) on the top designs of each family and ask:
- *Is `strain_compatibility_utilization` low?* → Optimize `prestress_mpa`, coil radius/aspect ratio, or test stiffer reinforcement (`carbon` vs `titanium` vs `steel`).
- *Is `crushing_tax_fraction` high?* → Optimize Fourier harmonics (`contour_toroid`), variable pitch (`alpha`), `mirror_z` multi-radius freeform layouts, or `curve_3d` shapes with `goal: "force_balanced"` to shift compressive/buckling loads into pure biaxial/triaxial tension.
- *Is `conductor_mass_fraction` dominating?* → Increase scale/current/field or switch conductor/temperature (`rebco` at 15 K vs `nb3sn` at 4.2 K) to minimize conductor mass per joule.
- *Is a continuous Fourier shape (`contour_toroid` or `curve_3d`) promising?* → Launch dedicated **CMA-ES** (`algorithm: "cmaes"`) refinement runs from the best tournament seeds with `10,000`–`30,000` evaluations to polish the exact curve harmonics and currents.
- Also run at least one **Low-Stray Active Shielding** search (`goal: "low_stray"` or explicit `stray_mt` limit) and one **Minimum Crushing / Force-Balanced** search (`goal: "force_balanced"`) to see the true engineering trade-off against peak Wh/kg.

Repeat hypothesis → search → diagnose → refine for at least 3–5 deep iterations across the most promising families until improvements plateau.

---

## Required Deliverables (Multiple Files in `discoveries/`)

Create a `discoveries/` directory in the repository root and save **each distinct discovered design as its own standalone Fluxlab Config JSON file** (so the user can load any of them directly via **Import Config / Study JSON** or drag-and-drop in the web viewer):

1. `discoveries/01_champion_overall_decoupled.json` — Highest feasible Wh/kg overall (Track B, unconstrained scale)
2. `discoveries/02_champion_overall_bonded.json` — Highest feasible Wh/kg with bonded conductor strain compatibility (Track A, unconstrained scale)
3. `discoveries/03_champion_compact_decoupled_1000kg.json` — Best $\le 1{,}000\text{ kg}$ (Track B)
4. `discoveries/04_champion_compact_bonded_1000kg.json` — Best $\le 1{,}000\text{ kg}$ (Track A)
5. `discoveries/05_best_freeform.json` — Best `freeform` axisymmetric architecture
6. `discoveries/06_best_contour_toroid.json` — Best Fourier non-circular / variable-pitch `contour_toroid` architecture
7. `discoveries/07_best_helical.json` — Best `helical` force-balanced torus
8. `discoveries/08_best_curve_3d.json` — Best general `curve_3d` architecture
9. `discoveries/09_lowest_crushing_force_balanced.json` — Highest Wh/kg design achieving near-zero self-crushing (`crushing_ratio` minimized)
10. `discoveries/10_best_low_stray_shielded.json` — Best high-density design with tight stray magnetic field
11. Add any additional surprising or novel architectures discovered (e.g., `discoveries/11_...json`) if they occupy a genuinely distinct niche in the MAP-Elites grid or Pareto frontier.

Also save:
- `discoveries/archives/*.json` — Full search reports from the major headless `evolve` runs.
- `discoveries/REPORT.md` — A clear, data-rich summary report containing:
  - A master comparison table of all saved designs (`File`, `Family`, `Coupling`, `Materials`, `Wh/kg`, `Structural Wh/kg`, `Energy (kWh)`, `Total Mass (kg)`, `Peak Field (T)`, `Crushing Ratio χ`, `Virial K`, `Active Bottleneck`).
  - A short physics synthesis explaining *which* shapes won and *why* (how much gain came from shape/force-balancing vs. scale vs. materials vs. strain decoupling, and how close the best designs got to the theoretical material virial ceiling).
  - Exact CLI commands / seeds used so every winner is 100% reproducible.
- Call `export_to_workspace` on `01_champion_overall_decoupled.json` (or whichever single design you recommend inspecting first) so it is immediately ready under **Load MCP design** in the web viewer.

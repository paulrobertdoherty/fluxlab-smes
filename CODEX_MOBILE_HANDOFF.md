# Continue the FluxLab toroid study from mobile

Open `paulrobertdoherty/fluxlab-smes` on `main` in a Codex session with a Linux workspace. The research inputs and results are in the repository. No previous chat, local log or saved build directory is needed.

## Prompt for the next session

> Read CODEX_MOBILE_HANDOFF.md. Explore whether changing the winding shape can reduce compression and increase Wh/kg at the same stored energy. Start with the 512-station design and keep the 480-station design as a control. Reproduce the baseline, try a small controlled search, and verify the most promising candidates with the full solver. Save inputs, results and a short comparison under discoveries/headroom/force_balance/. Explain which loads changed, what failed and whether any improvement survives mesh refinement. Keep the application solver unchanged for this experiment.

## Where the research stands

The [graph](discoveries/headroom/progress/progress.png) shows eight milestones. Compare the last four at about 36.68 MWh. The first four also changed capacity, conductor or numerical resolution. Results measure stored magnetic energy per kilogram of modeled magnet assembly. Auxiliary mass is zero. Installed performance would also depend on the cryostat, refrigeration, shielding, protection and power electronics.

| Level 10 full solve | 512 stations, start here | 480 stations, control |
|---|---:|---:|
| [Study inputs](discoveries/headroom/independent_supports/) | [4 bundles × 128](discoveries/headroom/independent_supports/study_512.json) | [3 bundles × 160](discoveries/headroom/independent_supports/study_480.json) |
| Specific energy | 17.596 Wh/kg | 17.726 Wh/kg |
| Magnet mass | 2,084.4 t | 2,069.2 t |
| Peak field | 14.74 T | 15.34 T |
| Current margin | 20.5% | 22.6% |
| Peak bearing stress | 75.9 MPa | 92.3 MPa |
| Highest estimated bearing stress across screens 7–10 | 81.7 MPa | 99.0 MPa |
| Compression force × length divided by energy, C/E | 0.431 | 0.361 |

The 512-station design gives up only 0.13 Wh/kg and has more room below the 100 MPa bearing limit. The two designs switch rank at level 7. Both have full solves at levels 7 and 10 and approximate screens at 8 and 9. A 468-station alternative reached 17.93 Wh/kg but exceeded the bearing limit in intermediate screens.

**The open question is whether the winding can reduce the load the supports have to carry.** Shorter spans already saved 106.8 t on the same three-bundle winding. Both finalists have zero pitch modulation. The earlier [pitch-only trial](discoveries/headroom/variable_pitch/README.md) reduced peak field while increasing strut mass. A small resultant force on a whole bundle can hide high local loads.

The [limit calculations](discoveries/headroom/progress/README.md) show why 20 Wh/kg remains a research target. The 480-station design needs to lose 235.3 t at fixed energy. Removing all extra strut mass needed for buckling saves at most 47.2 t at unchanged loads and spans. Increasing current alone would exceed the modeled critical current in both designs.

## Start from a clean checkout

Run from the repository root. Python 3 alone can reproduce the current sensitivity table and inspect the [saved full evaluations](discoveries/headroom/independent_supports/evaluations.csv).

```sh
python3 -B discoveries/headroom/progress/current_limits.py
cat discoveries/headroom/progress/current_limits.csv
```

The experimental runner needs Rust 1.88+, Cargo, Python 3, g++, jq and the COIN-OR CLP library with 32-bit indices (`libClp.so.1`, tested with Debian CLP 1.17.10). Use the default Cargo target directory. The [builder](discoveries/headroom/independent_supports/build.py) creates a study-only truss model under `target/support/`. A quick screen should report about 75.9 MPa for the 512-station case.

```sh
study=discoveries/headroom/independent_supports
cargo build --locked --release --lib --jobs 1
python3 -B "$study/build.py"
jq '.mode = "screen"' "$study/study_512.json" | target/support/study | jq -e '.cases[0] // error(.error)'
```

Use **study_512.json** and **study_480.json** for full evaluations. The runner takes the number of stations **per bundle** in `counts`. Loading just `winding_512.json` or `winding_480.json` into the stock app assigns 480 or 360 stations respectively. The app cannot reproduce the independent counts.

```sh
study=discoveries/headroom/independent_supports
target/support/study < "$study/study_512.json" > target/support/baseline_512.json
jq -e 'if .error then error(.error) else
  {feasible, violations, energy_kwh, mass_kg, wh_kg, diameter, current_margin,
   peak_t, field_residual, virial_residual, compression_ratio: (-.compression_virial_j / .energy_j)}
  end' target/support/baseline_512.json
```

Repeat with 480 in both filenames. A full run can take several minutes. Save each result before starting another. The [study notes](discoveries/headroom/independent_supports/README.md) explain the search, load replay and CLP checks. The generated files in `target/` are ignored by Git. Keep compact results and reproducible scripts in the new study directory.

## First experiment

1. **Separate winding effects from support spacing.** Start with four bundles, ten poloidal turns and 128 stations per bundle. Change one of `config.contour.alpha` (pitch) or `a` and `c` (contour) at a time around the baseline. Try small positive and negative changes. Recompute the magnetic loads after every winding change. Load replay applies only to an unchanged winding.
2. **Compare at matched energy.** Target 36,674.233 kWh within 0.02%, diameter at most 40 m and current margin at least 15%. Retain Nb₃Sn at 4.2 K, 1,000 electrical turns per bundle, series current, decoupled mechanics, carbon ties and beams, solid titanium struts, safety factor 1.5 and stress concentration factor 1.25. Retune current and fill per candidate, then hold them fixed across meshes. See [search.py](discoveries/headroom/independent_supports/search.py) for the existing tuning rule.
3. **Screen cheaply, rank by full assembly Wh/kg.** The screen omits the global truss. Only full solves provide a candidate score and C/E, calculated as `-compression_virial_j / energy_j`. Compare strut, tie, beam, conductor and matrix mass. The earlier 512-station case would need C/E near 0.288 or less to reach 20 Wh/kg if winding and beam masses and the stress integral stayed fixed and all members were ideally sized. This is a diagnostic under those assumptions.
4. **Check the leading cases.** Screen levels 7–10 and run full solves at 7 and 10. Resolve borderline or conflicting results at intermediate levels. Check solver violations, equilibrium, buckling, bearing pressure, current margin, field and virial residuals. Report the sampled stray field at 35 m. No external-field limit was imposed. Each mesh resizes the structure, so a follow-up should integrate loads over spans and verify a single fixed structure across meshes. Include joint and bracing mass sensitivity before claiming savings from extra stations.

If compute is limited, compare the [saved screens](discoveries/headroom/independent_supports/screening.csv) against the full evaluations and prepare a small batch of candidate inputs. Label unevaluated designs and approximate scores clearly.

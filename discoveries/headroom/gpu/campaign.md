# Search several winding harmonics together

Start with [the build instructions](README.md) and [the numerical comparisons](benchmark.md). Before spending time on a search, check both screen and full parity on the intended GPU. The search driver can also run on a CPU. All examples run from the repository root. No command provisions, releases or pays for a machine.

## Start small

This example uses the existing CPU study runner. It requests up to 16 screens, one provisional full solve and four independent CPU checks. Even with `--backend cpu`, the final stage repeats level 10 in a fresh worker.

```sh
gpu=discoveries/headroom/gpu
python3 -B "$gpu/test_campaign.py"
python3 -B "$gpu/campaign.py" --backend cpu --out target/gpu/pilot \
  --seed 123 --generations 1 --population 4 --shortlist 1 --finalists 1
```

Use `--backend host` for the FP64 mirror or `--backend cuda` for a GPU worker. The default backend is CUDA. To test screening by itself, pass `--shortlist 0 --finalists 0`. Use a separate empty directory for each experiment.

## Run independent structural solves together

Set `--workers N` to allow up to N full requests in flight. The default is one. Each worker is a persistent native process with private CLP state. A CUDA worker uses the same visible GPU for its electromagnetic work and runs the truss on the CPU. Independent trusses can overlap each other and the GPU work of other candidates. Each individual linear program still uses the original single-threaded algorithm.

Screening stays on the first worker. Only the current generation’s shortlist runs together. The next generation waits for all provisional scores. CPU verification distributes the frozen finalist and mesh pairs across a fresh CPU-only pool. The driver restores submission order before selection and ranking, regardless of completion order. Only the driver writes SQLite.

Start with two or three workers on one GPU. Additional workers need CPU capacity, memory and a CUDA context each. Choose a count that fits your allocation. Worker processes set OpenMP, OpenBLAS and MKL thread counts to one to avoid nested pools. Use the [concurrent benchmark](benchmark.md) to measure throughput on that machine.

## Split the GPU and CPU work

A search with G generations, P variants per generation, S shortlist places per generation and F total finalists has an upper bound of **4GP screens + GS full solves + 4F CPU solves**. Estimate the cost from your own benchmark times, including the CLP solve. Plan for host time, checkpoint writes and the provider’s billing increments.

```sh
gpu=discoveries/headroom/gpu
# Use a durable, writable location and keep the directory after the instance stops.
run=/results/harmonics-123
python3 -B "$gpu/campaign.py" --stage search --backend cuda --out "$run" \
  --seed 123 --generations 4 --population 64 --shortlist 4 --finalists 3 --workers 3 \
  --seconds 1800
```

That search runs up to 1,024 screens and 16 provisional solves with up to three concurrent workers. With a completed search, copy the **whole run directory** to a CPU machine with the same source checkout and the original independent-support worker built. The next command runs at most 12 CPU solves. The verification stage needs no GPU binary. It gets the parameters from the checkpoint. Without a `--stage` argument the two stages run in sequence on one machine.

```sh
python3 -B "$gpu/campaign.py" --stage verify --workers 4 --out "$run"
```

### Interruption and recovery

- `--seconds` is a **soft limit per invocation**. The driver drains and records all in-flight solves, which can run past it. The driver checks before starting another solve and returns 75 when paused. SIGINT or SIGTERM delivered to the driver also requests a pause. Instance shutdown and billing limits are separate.
- Repeat the same command, optionally changing `--seconds` or `--workers`, to resume. A worker exception stops new submissions. Other in-flight successes are still checkpointed. The next invocation replays completed observations from SQLite and retries the uncommitted request. A model rejection returned by a running solver is recorded as a rejected evaluation.
- Use one writer and a local filesystem that supports file locks and SQLite transactions. Stop the writer before copying. A new search pins the settings, Python major/minor, base input, reference table, driver sources, worker digest and device description. Changing these during a search requires a new directory. Verification pins the CPU worker digest separately. Keep the binaries or container with your checkpoint.
- Keep bulky outputs in ignored `target/` or on a durable volume outside the checkout. The scripts only store compact results, with no raw truss dumps.

## How the search works

The [four-bundle reference](../independent_supports/study_512.json) fixes the real materials, 4.2 K temperature, 1.5 safety factor, 1.25 concentration factor, 1,000 turns per series bundle, decoupled support model, ten poloidal revolutions and 128 stations per bundle. The two starting shapes are this reference and [the −15 mm third radial change](../force_balance/README.md). Each new variant changes multiple coordinates together.

| Coefficients | One search step, harmonics 1–3 |
|---|---|
| Radial `a` | 40, 20, 15 mm |
| Vertical `c` | 50, 20, 15 mm |
| Pitch `alpha` | 5, 2.5, 5/3 mrad |

Each coordinate stays within two steps of the unmodified reference. Initial variants alternate between the two centers. Each mutation draws independent Gaussian changes in two to five coordinates with a common standard deviation of 0.6 steps. In later generations, every fourth slot starts near a reference again. The rest cross two parents by choosing one value per coordinate, then mutate at 0.15, 0.35 or 0.6 steps. Parents include the four best passing level-10 results by Wh/kg and the four lowest by compression force × length divided by energy (C/E). When none have passed, the search breeds from up to eight promising screens.

1. Screen levels 7–10 for each shape, stopping early on a model error. Use the [existing screening rule](../independent_supports/search.py) of at most 99.65 MPa bearing, less than 0.948 estimated fill and at most 40 m diameter. Shortlist by the sum of worst pack mass and worst combined beam and attachment mass. This estimate excludes the global truss.
2. Set current to 1.0001 times the level-7 estimate rounded to 0.001 A. Add 0.0006 to the maximum estimated fill and round upward to 0.001. Freeze both across meshes. Run an integrated level-10 field and truss solve on each shortlisted design. Only feasible results inform the provisional Wh/kg ranking.
3. Select the top F passing designs across generations by provisional Wh/kg. Independently solve each on CPU at levels 7–10. All four must pass the [matched-energy and mechanical checks](../optimality/campaign/DOMAIN.md), including 36,674.233 kWh ±0.02%, 40 m maximum diameter, 15% minimum current margin, 100 MPa bearing and solver residual limits. Rank survivors by CPU level-10 Wh/kg. Each mesh resizes support members, so these results still require a fixed-structure study.

## Read the outputs

- `search.json` records the settings, device, ten leading partial mass estimates and provisional finalists. `study_<id>.json` contains each selected request, including its catalog data. Selection alone does not establish a verified result.
- `summary.json` reports completed call counts and summed worker times (overlapping calls count separately), CPU results and a `ranking` of verified candidate IDs. A missing summary during a split run means verification is pending. An empty ranking means no verified candidate. The signed `delta_base512` and `delta_base480` values subtract the [published controls](../force_balance/evaluations.csv) on the same mesh. `improved_all_levels` requires both higher Wh/kg and lower C/E against the 512 reference at every level.
- `checkpoint.sqlite3` contains the complete history. Candidate IDs start at zero and equal generation × population + slot. The `meta` table stores the baseline and provenance. For each row in `solves`, overlay `request.config` onto the baseline configuration to reconstruct the full request. The remaining top-level request fields are stored verbatim. Inspect individual records with Python alone.

```sh
python3 - "$run" <<'PY'
import json, pathlib, sqlite3, sys
db = sqlite3.connect(pathlib.Path(sys.argv[1]) / "checkpoint.sqlite3")
for i, stage, level, result in db.execute("SELECT id,stage,level,result FROM solves WHERE stage != 'screen'"):
    r = json.loads(result)
    print(i, stage, level, r.get("study_pass"), r.get("wh_kg"), r.get("error") or r.get("violations"))
PY
```

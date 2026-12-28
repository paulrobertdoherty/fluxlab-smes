# Compare the accelerated and reference workers

Run from the repository root after building the [study workers](README.md). The quick screen checks the 512- and 480-station references and the −15 mm third radial change at level 7. The full comparison also repeats the integrated field and truss solves. Use a fresh report path for each run, preferably on a persistent volume.

```sh
gpu=discoveries/headroom/gpu
python3 -B "$gpu/benchmark.py" --backend host --output target/gpu/host-screen.json
python3 -B "$gpu/benchmark.py" --backend cuda --output target/gpu/cuda-screen.json
python3 -B "$gpu/benchmark.py" --backend cuda --mode both --levels 7 10 \
  --warmups 1 --repeats 3 --output target/gpu/parity.json
```

For a smaller full check, use `--mode full --cases 512 --levels 7`. Each warmup and repeat performs a complete request for each applicable worker. In the last example, budget for **24 CPU and 24 GPU-backed full solves** plus the three workers' screens. Use `--levels 7 8 9 10` for all meshes. The default is one request without warmup, useful for catching large errors before measuring sustained performance.

## Measure concurrent full solves

```sh
gpu=discoveries/headroom/gpu
python3 -B "$gpu/benchmark.py" --backend cuda --cases 512 --levels 10 \
  --mode full --workers 3 --output target/gpu/parallel.json
```

For each backend this adds one batch of three identical integrated requests after the serial measurement. With the defaults that is four CPU and four CUDA-assisted full solves. Processes share one visible GPU. Every response must pass the same checks against the serial references. Screens always run serially.

The `parallel` record reports wall time for the whole batch, hourly throughput projected from that batch, and `speedup_vs_single` equal to worker count × serial median / batch wall time. The timer excludes process launch and postprocessing, and includes the first request on extra workers, so CUDA initialization can contribute. Repeat on the same machine for sustained measurements. Compare concurrent CPU and GPU wall times at the same worker count. A throughput gain across independent trusses does not shorten one CLP optimization.

## Interpret the report

- A zero exit code and `passed: true` mean that **every** comparison in that report passed, including warmups. A screen alone tests the shortlist calculation. Use both modes before relying on a new build for full ranking.
- The original CPU screen uses single-precision SIMD. Relative tolerance is 0.02% except for the local attachment mass estimate. Small load changes can switch which three links carry a node. Across the twelve original-versus-FP64 control screens the largest difference in this estimate was 0.128%, so the legacy comparison reports it separately with a 0.2% limit. It influences shortlisting only. CUDA must still agree with the host FP64 screen to 1e−8 relative, including attachment mass. The host accumulates source j in lane j modulo 32 and reduces partial sums at offsets 16, 8, 4, 2 and 1. Matching this order prevents tiny field differences from changing discrete attachment choices. Each check allows the absolute floor in `limits_relative_absolute` near zero.
- Full solves compare against the original CPU worker. The checks cover the full inductance matrix, magnetic and integrated field energies, peak and stray fields, positions and signed forces at solver samples, and bundle force and torque sums. Near-zero force and torque components use absolute allowances of 1 mN and 0.02 N m. Each solve must pass all study limits. Structural metrics use 0.1% relative tolerance because different optimal truss members can incur different buckling mass. That allowance approaches the size of some observed gains. Re-evaluate finalists on CPU.
- `max_abs_difference` records the largest absolute difference within each group across the comparisons. Values in a group may have different units. A failed comparison identifies the individual quantity and both values. The worker ID and binary digest identify the implementation used.
- `median_seconds` measures a synchronous JSON request and response including transfers, CPU work, serialization and decoding. It excludes worker startup, warmups and analysis of the decoded response. Stage medians cover instrumented phases only. `speedup_vs_cpu` compares one request at a time with the original CPU worker on this machine. Test concurrent CPU throughput separately before making a rental decision.
- Supply `--hourly-usd` with the actual instance price to estimate the target worker's cost per request at the measured cadence. This assumes continuous use. Startup, CPU reference runs, idle time, provider billing increments and final independent verification also consume time. The script never provisions or releases rented hardware.

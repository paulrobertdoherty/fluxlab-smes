# Validation before a GPU rental

This historical report predates the change to the host screening order. See the [H100 follow-up](H100.md) for the current measurements.

The [measurements](validation.json) are from CPU execution. The CUDA path compiled for SM 90 and stopped at its device probe on this machine, which had no usable NVIDIA driver. The pilot returned nonzero and started no search. There are **no measured GPU speedups, costs or device parity results** in this report.

## Integrated comparisons

We compared the original independent-support runner with the FP64 C++ host implementation on the same requests. The two columns of times are single wall-clock observations on a shared machine with other jobs active. Both workers used the CPU. Use the timings to locate expensive stages, not to estimate H100 performance.

| Winding | Level | CPU Wh/kg | FP64 host Wh/kg | CPU s | Host s |
|---|---:|---:|---:|---:|---:|
| 512 reference | 7 | 17.738119 | 17.738119 | 40.27 | 42.24 |
| 512 reference | 10 | 17.595617 | 17.595617 | 47.19 | 55.03 |
| 480 control | 7 | 17.706718 | 17.706718 | 24.68 | 25.16 |
| Third radial −15 mm | 7 | 17.748071 | 17.748071 | 37.61 | 41.29 |

All four comparisons passed. The largest absolute difference in specific energy was below 1.2 × 10⁻¹² Wh/kg. Reported force samples and bundle force components agreed exactly. The largest inductance matrix difference was below 1.83 × 10⁻¹¹ H. These checks exercise the formulas, layout and adapter. CUDA parallel reductions and device math still need the [hardware checks](benchmark.md).

The level-10 host solve spent 33.10 s integrating field energy, 5.88 s on inductance, 4.68 s computing loads and 10.77 s on the CPU truss. Even a very fast electromagnetic calculation leaves that truss solve and other serial work. Report end-to-end throughput including transfers.

## How a screen changed the shortlist

The three geometries above each received four screens, one per level from 7 to 10. The original SIMD screen uses float internally. Its largest relative discrepancy against the double implementation was 0.00035% for fill and 0.128% for attachment mass. The first 0.02% screen tolerance failed on attachment mass. The [benchmark](benchmark.py) now reports this approximate quantity separately with a 0.2% allowance for the legacy comparison. The FP64-to-CUDA and full-solve limits are unchanged.

To see whether this mattered for selection we ran one generation with seed 123, four designs, one shortlist place and one finalist on each backend. The original screen placed candidate 2 only 40.69 kg ahead of 1 in estimated partial mass. The FP64 screen put 1 ahead of 2 by 565.96 kg. Both included the same two designs in their top two. This is why [pilot.py](pilot.py) carries two places into provisional solves.

| Screening worker | Candidate | CPU Wh/kg at 7 | At 8 | At 9 | At 10 | C/E at 10 |
|---|---:|---:|---:|---:|---:|---:|
| Original CPU | 2 | 17.67837 | 17.65260 | 17.62289 | 17.57870 | 0.43452 |
| FP64 host | 1 | 17.68497 | 17.63790 | 17.63646 | 17.58213 | 0.43081 |

Both finalists passed all four independent CPU evaluations. Neither improved on the 512 reference at level 10. This was a pipeline check with a small sample. The [study](../force_balance/README.md) still requires a fixed-structure comparison to establish a hardware benefit.

## Reproduce

The source baseline was `a075da4`. Native runs used Debian 13, Rust 1.91.1, g++ 14.2 and CLP 1.17.10. CUDA 13.1 compiled the native SM 90 worker. The [Dockerfile](Dockerfile) compiled with CUDA 12.8.1 on Debian 12. This workspace needed its HTTPS proxy CA mounted temporarily as a BuildKit secret for the NVIDIA and Cargo downloads. The image ran the 512 level-7 host screen and 480 level-7 integrated CPU comparison successfully.

```sh
gpu=discoveries/headroom/gpu
python3 -B "$gpu/build.py"
python3 -B -m unittest discover -s "$gpu"
python3 -B "$gpu/benchmark.py" --backend host --levels 7 8 9 10 --output target/gpu/screens.json
python3 -B "$gpu/benchmark.py" --backend host --mode both --cases 512 --levels 7 10 --output target/gpu/full512.json
python3 -B "$gpu/benchmark.py" --backend host --mode both --cases 480 radial --levels 7 --output target/gpu/full7.json
for backend in cpu host
do
  python3 -B "$gpu/campaign.py" --backend "$backend" --out "target/gpu/check-$backend" \
    --generations 1 --population 4 --shortlist 1 --finalists 1 --seed 123
done
```

The automated tests cover analytic fields, Lorentz direction and magnitude, density integration, Neumann pairs, invalid inputs, rejection of parity failures, pause and resume across stages, changed settings, lost workers, CPU-only final selection and time limits. A real CPU screen run also paused, resumed, replayed without new solves and rejected a changed seed. Discrete truss choices and close screen ranks can vary with compiler, hardware and CLP builds.

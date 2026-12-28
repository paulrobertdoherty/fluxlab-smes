# Five-ring O2d search

[Hardware results and verification](H100.md) • [Original split-strut model](../../optimality/campaign/FORK.md) • [Study rules](../../optimality/campaign/DOMAIN.md)

The GPU calculates how each winding contributes to each receiving cell. The CPU chooses currents and sizes the frame. A separate CPU calculation checks a single set of integer dimensions and currents, with no credit for the screen score. This is an axisymmetric O2d research model with decoupled windings. It allows many more stations than the O1 reference study.

## Reproduce the design on CPU

Use Linux, Python 3.11 or later with NumPy and SciPy, and g++ with C++20 support. Run from the repository root with assertions enabled. No GPU, account or job submission is needed to regenerate the evidence.

```bash
g=discoveries/headroom/gpu/o2d
d=discoveries/headroom/optimality/campaign
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
sh "$g/build.sh"
python3 -B "$g/test_o2d.py"
python3 -B "$g/verify.py"
```

[verify.py](verify.py) defaults to the first entry of [the saved shortlist](results/search.json). For the other inputs see [the results table](H100.md). The script generates the geometry-keyed interval tables under `target/optimality/`, assembles the installed schedule and rewrites the corresponding `wheel_*` evidence in the campaign directory. Table generation on a cold cache can take several minutes. The parity CSV compares all source and receiver cells with interval midpoints. Its hash column indicates exact FP64 agreement with a saved CUDA batch where a device hash is available. The numerical tolerances in [search.py](search.py) allow for compiler and library differences.

To check the published hardware directly without refitting or building the search kernel, run the existing campaign programs and the extra ramp check.

```bash
name=wheel_h100
python3 -B "$d/wheel_verify.py" "$name"
python3 -B "$d/wheel_split_routes.py" "$name"
python3 -B "$d/wheel_check.py" "$name"
python3 -B "$d/wheel_takeup.py" "$name"
python3 -B "$g/ramp.py" "$name"
```

## Reproduce the search

A small host-only run checks batching, current grading, selection and output. It uses coarse grids and cannot produce a certified result. Use an empty output directory for each run.

```bash
python3 -B "$g/search.py" --backend host --smoke --workers 2 --output target/o2d-smoke
```

For a full search on a local H100 with the NVIDIA container runtime, build and run the image below. It fetches the pinned CUDA 12.8.1 tools, compiles SM 90, checks the exported library functions and runs the host regressions before the GPU stage. These commands do not provision any hardware.

```bash
docker build -t fluxlab-o2d -f "$g/Dockerfile" .
mkdir -p target/o2d-search
docker run --rm --gpus '"device=0"' --user "$(id -u):$(id -g)" \
  -v "$PWD/target/o2d-search:/output" -e GMN_OUTPUT_DIR=/output fluxlab-o2d
python3 -B "$g/verify.py" --results target/o2d-search/search.json --name wheel_replay
```

For a native build, use `sh "$g/build.sh" --cuda` and `python3 -B "$g/search.py" --workers 10 --output target/o2d-search`. Set `CUDA_ARCH` at compile time for a different supported device. The CUDA mode fails on device errors. CPU and GPU use the same algebra with fused multiply-add contraction disabled. Record the library versions, seed and shortlist because tiny numerical differences can change selection order.

## What the search optimizes

* [circles.cu](circles.cu) evaluates the softened circular kernel using the arithmetic-geometric mean, with the common core from [graded.py](../../optimality/campaign/graded.py). Equal pack heights give just 2k−1 distinct axial separations for each pack pair on a k × k transverse grid. Each GPU thread sums one radial row. A second kernel assembles the receiving cells. Reflection reconstructs the top two rings and reverses the radial field sign. Inputs are integer micrometres, ordered by z, with five mirrored rings.
* [screen.py](screen.py) solves two independent equations to equalize conductor demand in the outer pair, inner pair and center. At each trial it checks the split frame, estimates the eight steps of each rib, prices the crossheads and estimates space for conductor motion. It checks harmonics 0–9 at coarse resolution and all harmonics at k = 128. It uses the free-length tangent coefficient EA + N. Negative or zero stiffness rejects the candidate.
* [search.py](search.py) uses four starting geometries per objective and Gaussian mutations around the surviving parents and their mean. The vector contains three widths, one height, three inward offsets, two pack gaps, hub radius, spoke share, outer spoke bias, sectors and sizing multiplier. Each step keeps up to 16 parents and re-evaluates them at the next grid before further mutation. Targets for stiffness, hub gap and winding window are soft ranking penalties in kg. The saved finalists contain up to three proposals per start. The logged progress counts every reevaluation.
* [freeze.py](freeze.py) uses fresh interval table midpoints, fixes one symmetric drive by balancing the extreme energies, rounds it to integer ampere-turns, and sizes the frame at k = 128. The fill allowance, 3 mm registration, 1.008 beam factor, 1.012 rib factor and 1.02 crosshead factor follow the original fit. It adds 2 mm to the original fork offset and charges increased depth for the longer arm and reduced pitch. The fixed schedule is then subject to the unchanged verifier, including the buckling test of each individual leg.
* [ramp.py](ramp.py) checks 14 nonzero currents on each of the five grids under fixed-shape magnetic loading proportional to current squared. It encloses the nonlinear solution at each load by contraction, rechecks bar loads, buckling and crosshead utilization, and applies the original interval stiffness and capsule checks. These are discrete loads. The conductor motion test is kinematic. Neither calculation certifies transient dynamics, zero-current handling or the strand guides.

# GPU-assisted winding search for FluxLab

**Five-ring O2d.** The [split-strut search](o2d/H100.md) verified **21.14792 Wh/kg** and a second option at **21.01721 Wh/kg** with greater loaded stiffness and clearance. [Replay the fixed designs on CPU or run the O2d search](o2d/README.md). The instructions below cover the separate 512-station model.

Use this study to test whether a GPU can search the [512-station winding](../force_balance/README.md) economically. It targets one NVIDIA H100 at a time. All files in this directory are independent of the application build.

**Hardware status.** [H100 measurements and CPU verification](H100.md) cover the corrected screen, integrated solves and parallel truss throughput. The [original CPU validation](validation.md) documents the earlier serial FP64 screen. The host mirror and automated tests can run without a GPU or cloud account.

## First run on SF Compute

Build ahead of the rental on a Linux x86-64 machine with Docker and BuildKit. Run from the repository root. The image pins Rust and Debian base images, uses the locked Cargo dependencies and checks SHA-256 for the three NVIDIA CUDA 12.8.1 archives. The final stage contains the compiled workers and Python tools. It runs as a non-root user.

```sh
gpu=discoveries/headroom/gpu
docker build -f "$gpu/Dockerfile" -t fluxlab-gpu:pilot .
docker run --rm fluxlab-gpu:pilot benchmark.py --backend host --cases 512 --levels 7
```

Transfer the same image to the GPU host using a private registry or `docker save fluxlab-gpu:pilot | gzip > fluxlab-gpu.tar.gz` and `docker load -i fluxlab-gpu.tar.gz`. For a rented Linux instance use a machine with a CUDA 12.8-compatible driver, NVIDIA Container Toolkit and enough CPU capacity for CLP. Check `nvidia-smi` on the host. Reserve a writable directory on storage that survives instance shutdown. These examples assume the instance offers Docker. A native build is described below.

```sh
# Set RESULTS to a persistent absolute path on the rented instance.
: "${RESULTS:?Set RESULTS to the mounted results directory}"
mkdir -p "$RESULTS"
docker run --rm --gpus '"device=0"' --user "$(id -u):$(id -g)" \
  --mount "type=bind,src=$RESULTS,dst=/results" \
  fluxlab-gpu:pilot pilot.py --out /results/first --seconds 1800
```

The [pilot](pilot.py) first compares a level-10 screen and integrated full solve for the 512 control. It saves `first/parity.json` and stops if a worker fails or the results disagree outside tolerance. When the comparisons pass it estimates the search time and screens four joint perturbations on levels 7–10, then runs up to two provisional level-10 solves. Add `--hourly-usd` with the quoted **whole instance** rate for a search-only cost estimate. The estimate assumes one worker, uses level-10 times for all screens and excludes startup, validation, verification and idle time.

With `--workers 3`, the pilot also checks a three-request full batch on each backend and runs its two provisional truss solves concurrently. For the separate CPU verification command, choose a worker count that fits that machine.

**The timer is a soft limit.** The initial comparison and in-flight solves can run past it. A pause returns status 75. Repeat the same pilot command to recheck parity and resume. These scripts never start, purchase or shut down an instance. Set provider-side spending limits separately and release rented capacity once the outputs are safe.

When `first/run/search.json` is present, copy the whole stopped run directory to a CPU machine. Use the same image, with the local parent directory mounted as `RESULTS`. This stage works without GPU access.

```sh
docker run --rm --user "$(id -u):$(id -g)" \
  --mount "type=bind,src=$RESULTS,dst=/results" \
  fluxlab-gpu:pilot campaign.py --stage verify --out /results/first/run
python3 -m json.tool "$RESULTS/first/run/summary.json"
```

Only finalists passing fresh CPU solves on **all four meshes** enter `ranking`. Check `improved_all_levels` for simultaneous improvement in compression and specific energy. Each mesh sizes the structure independently. A fixed-structure check remains necessary before claiming a physical saving.

## Native Linux build

Use Python 3.10+, Rust 1.91.1, Cargo, g++, a compatible host compiler for nvcc, and the 32-bit-index CLP ABI (`libClp.so.1`, Debian package `coinor-libclp1`). Use Cargo's default target directory. Python needs only its standard library including SQLite. Use a matching toolkit and system C library. For example, the container pairs CUDA 12.8 with Debian 12. On Debian 13 with glibc 2.41, CUDA 13.1 compiled successfully while 12.8 and 12.9 encountered incompatible math declarations.

```sh
gpu=discoveries/headroom/gpu
python3 -B "$gpu/build.py" --cuda --arch 90
python3 -B -m unittest discover -s "$gpu"
target/gpu/cuda --info
python3 -B "$gpu/test_kernels.py" --backend cuda --arch 90
python3 -B "$gpu/pilot.py" --out "$RESULTS/first" --seconds 1800
```

Omit `--cuda --arch 90` to build just the CPU workers. Use `--backend host` with the pilot or benchmark for CPU-only validation. Use `--portable` for a build that may move between CPU models. The builder regenerates the stock study using its existing build script. It also creates the study adapter under ignored `target/gpu/`. A change to the CPU electromagnetic or evaluation source triggers a build error so the port can be reviewed before reuse.

## How the workers divide the calculation

| Worker | Purpose |
|---|---|
| `target/support/study` (`cpu`) | Original independent-support study. Fast SIMD float screen, Rust full evaluation and CLP truss. Sole authority for final scores. |
| `target/gpu/host` (`host`) | C++ FP64 implementation of the accelerator formulas on CPU. Useful for testing signs, units, numerical stability and the Rust interface. |
| `target/gpu/cuda` (`cuda`) | Same formulas compiled by nvcc. A failed CUDA call exits with an error. No fallback to CPU. |

Each [persistent worker](runner.py) reads study requests as JSON lines. Use the existing `study_512.json` and `study_480.json` requests with independent station counts. The stock app assigns different support counts.

1. The [screen](kernels.cu) evaluates the two-point magnetic approximation with one warp per receiving point. The CPU FP64 mirror reproduces the same 32 partial sums and reduction order. It omits the global truss. Screen mass is a shortlist estimate only.
2. The full pass computes lower-triangular segment-pair Neumann integrals, including the near-parallel limit. It combines partial sums per segment and source bundle without storing a dense segment-pair matrix.
3. The [Rust bridge](bridge.rs) batches Gauss points, segment midpoints and whole-space field samples. CUDA computes finite-core magnetic fields, weighted Lorentz forces and the Cauchy mixture density. The field kernel tiles sources in shared memory. The build disables fused multiply-add contraction and fast math. The CPU scatters forces to endpoints in solver order, integrates the field-energy estimate and samples the 35 m stray field.
4. FluxLab geometry, material laws, truss sizing, CLP optimization and residual checks remain on the CPU. The [adapter](build.py) uses checked copies of the original routines in the build directory. The search changes winding coefficients, current and fill within the real-catalog experiment.

Before a larger allocation, use the [benchmark instructions](benchmark.md) for repeated comparisons over all controls and the [campaign guide](campaign.md) for budgets, recovery, constraints and interpreting results. Compare total validated designs per dollar against a parallel CPU baseline. For several GPUs run independent campaigns with one visible device, unique seed and separate output directory per process. There is no cross-device synchronization or shared checkpoint.

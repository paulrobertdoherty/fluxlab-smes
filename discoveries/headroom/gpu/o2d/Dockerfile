# Build from the repository root. Only the O2d numerical screen runs on the GPU.
FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e AS build
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl xz-utils g++ && rm -rf /var/lib/apt/lists/*
# NVIDIA CUDA 12.8.1 redistributables. Compile ahead of time for Hopper.
# SHA-256 values come from NVIDIA's redistrib_12.8.1.json.
RUN set -eu; mkdir -p /opt/cuda; \
    install_cuda () { \
      curl -fsSL --retry 3 "https://developer.download.nvidia.com/compute/cuda/redist/$1/linux-x86_64/$1-linux-x86_64-$2-archive.tar.xz" -o /tmp/archive.tar.xz; \
      echo "$3  /tmp/archive.tar.xz" | sha256sum -c -; \
      tar -xJf /tmp/archive.tar.xz -C /opt/cuda --strip-components=1; \
      rm /tmp/archive.tar.xz; \
    }; \
    install_cuda cuda_nvcc 12.8.93 9961b3484b6b71314063709a4f9529654f96782ad39e72bf1e00f070db8210d3; \
    install_cuda cuda_cccl 12.8.90 0740e9e01e4f15e17c5ab8d68bba4f8ec0eb6b84edccba4ac45112d2d2174e4b; \
    install_cuda cuda_cudart 12.8.90 8d566b5fe745c46842dc16945cf36686227536decd2302c372be86da37faca68
ENV PATH="/opt/cuda/bin:${PATH}"
WORKDIR /fluxlab
COPY discoveries/headroom/gpu/o2d/ discoveries/headroom/gpu/o2d/
RUN sh discoveries/headroom/gpu/o2d/build.sh --cuda

FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-scipy python3-numpy libstdc++6 && rm -rf /var/lib/apt/lists/*
ENV NVIDIA_DRIVER_CAPABILITIES=compute,utility OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /fluxlab
COPY --from=build /fluxlab/target/optimality/ target/optimality/
COPY discoveries/headroom/ discoveries/headroom/
# Resolve both exported functions before renting a device.
RUN python3 -B -c 'import ctypes; lib = ctypes.CDLL("./target/optimality/circles_cuda.so"); lib.device_name; lib.response'
RUN chmod -R a+rX /fluxlab && python3 -B discoveries/headroom/gpu/o2d/test_o2d.py
CMD ["python3", "-B", "-u", "/fluxlab/discoveries/headroom/gpu/o2d/search.py", "--workers", "10"]

# Build from the repository root. Only the runtime stage is needed on a rented GPU.
FROM rust:1.91.1-slim-bookworm@sha256:8514999d4786ef12efe89239e86b3d0a021b94b9d35108c8efe6c79ca7dc1a65 AS build
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl xz-utils g++ python3 coinor-libclp1 && rm -rf /var/lib/apt/lists/*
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
COPY Cargo.toml Cargo.lock ./
COPY src/ src/
COPY data/materials.json data/
RUN cargo build --locked --release --lib --jobs 1
# Dockerfile.dockerignore includes only the three study directories.
COPY discoveries/headroom/ discoveries/headroom/
ARG CUDA_ARCH=90
RUN python3 -B discoveries/headroom/gpu/build.py --portable --cuda --arch "$CUDA_ARCH" && \
    python3 -B -m unittest discover -s discoveries/headroom/gpu

FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
RUN apt-get update && apt-get install -y --no-install-recommends \
    libstdc++6 python3 coinor-libclp1 && rm -rf /var/lib/apt/lists/*
ENV NVIDIA_DRIVER_CAPABILITIES=compute,utility
WORKDIR /fluxlab
COPY --from=build /fluxlab/target/support/study target/support/study
COPY --from=build /fluxlab/target/gpu/cuda /fluxlab/target/gpu/host target/gpu/
COPY --from=build /fluxlab/discoveries/headroom/ discoveries/headroom/
RUN chmod -R a+rX /fluxlab
WORKDIR /fluxlab/discoveries/headroom/gpu
USER 65532:65532
RUN /fluxlab/target/gpu/host --info && python3 -B -c 'import sqlite3, runner, benchmark, campaign, pilot'
ENTRYPOINT ["python3", "-B"]
CMD ["benchmark.py", "--help"]

#!/bin/sh
# Compile from any working directory. Set CUDA_ARCH=90 for H100.
set -eu
cd "$(dirname "$0")"
out=../../../../target/optimality
mkdir -p "$out"
g++ -std=c++17 -O3 -Wall -Wextra -fno-math-errno -ffp-contract=off -fPIC \
    -shared -x c++ circles.cu -o "$out/circles_host.so"
if [ "${1-}" = "--cuda" ]; then
    nvcc -std=c++17 -O3 --fmad=false --cudart=static -arch="sm_${CUDA_ARCH:-90}" \
        -Xcompiler=-fPIC -L/opt/cuda/lib -shared circles.cu -o "$out/circles_cuda.so"
fi

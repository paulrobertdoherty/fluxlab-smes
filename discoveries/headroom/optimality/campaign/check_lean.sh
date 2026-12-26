#!/usr/bin/env bash
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
tree="$here/../../../../target/optimality/lean"
export PATH="$tree/lean-4.19.0-linux/bin:$PATH"
export LEAN_NUM_THREADS=2
cd "$tree/mathlib4"
lean --version
git rev-parse HEAD
lake env lean "$here/Attainment.lean"

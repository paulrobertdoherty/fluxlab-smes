#!/bin/bash
# Run after inspecting the previews. Use "bash render.sh animation" to resume a batch.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p cache scenes renders/{preview,frames,raw,annotated} logs
export PYTHONDONTWRITEBYTECODE=1
runner=( "${BLENDER:-$HOME/.local/bin/blender}" --background --factory-startup --python-exit-code 1 --python build_scenes.py -- --mode final )
if [[ ${1:-all} != animation ]]; then
    "${runner[@]}" --uhd 2>&1 | tee logs/stills.log
fi
if [[ ${1:-all} != stills ]]; then
    "${runner[@]}" --anim 2>&1 | tee -a logs/animation.log
fi

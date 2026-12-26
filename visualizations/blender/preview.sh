#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p cache scenes renders/{preview,frames,raw,annotated} logs
blender -b --factory-startup --python-exit-code 1 --python build_scenes.py -- --mode preview "$@"
blender -b --factory-startup --python-exit-code 1 --python build_scenes.py -- --mode preview --anim "$@"

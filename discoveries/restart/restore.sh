#!/usr/bin/env bash
# Reconstruct the published journals from the handoff and any appended generations.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
destination=${1:-"$here/../checkpoints"}
manifest="$here/completion/JOURNALS.sha256"

if [[ -e "$destination" ]]; then
  if [[ -f "$manifest" && -d "$destination" ]] && (cd "$destination" && sha256sum --quiet -c "$manifest"); then
    echo "Published journals already verified in $destination"
    exit 0
  fi
  echo "Supply a new destination directory to restore the published journals." >&2
  exit 1
fi

parent=$(dirname "$destination")
mkdir -p "$parent"
stage=$(mktemp -d "$parent/.fluxlab-restore.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
(cd "$here/../.." && sha256sum --quiet -c discoveries/restart/SHA256SUMS)
cat "$here"/checkpoints.tar.zst.[0-9][0-9][0-9] | zstd -dc | tar -C "$stage" -xf -
if [[ -f "$manifest" ]]; then
  shopt -s nullglob
  for first in "$here"/completion/*.jsonl.zst.000; do
    journal=$(basename "$first" .zst.000)
    cat "$here"/completion/"$journal".zst.[0-9][0-9][0-9] | zstd -dc >> "$stage/checkpoints/$journal"
  done
  (cd "$stage/checkpoints" && sha256sum --quiet -c "$manifest")
fi
mv -nT -- "$stage/checkpoints" "$destination"
if [[ -d "$stage/checkpoints" ]]; then
  echo "The destination appeared during the restore. Supply a new directory." >&2
  exit 1
fi
echo "Restored the published journals in $destination"

# Discovery campaign handoff

All local search workers were stopped at the user's request. The numbered configs and REPORT.md reflect the last published verification snapshot. The checkpoints contain later generations as well. The native binary and the studies in this commit are the versions used for these runs.

## Restore on a fresh checkout

Run from the repository root. This restores the original journals, which the native engine needs for exact resume. The existing laptop checkout already has these files.

```bash
sha256sum -c discoveries/restart/SHA256SUMS
cat discoveries/restart/checkpoints.tar.zst.[0-9][0-9][0-9] | zstd -dc | tar -C discoveries -xf -
```

## Continue the unfinished work

Five native studies had a checkpoint and no final archive at shutdown. The two utility-scale tournaments had inputs prepared and had yet to start. The following commands run them sequentially. Set `RAYON_NUM_THREADS` to the desired number of workers on the restart machine.

```bash
set -e
export RAYON_NUM_THREADS=4
for study in decoupled_compact_map_elites decoupled_utility_map_elites bonded_utility_map_elites polish_contour_toroid polish_curve_symmetric bonded_utility_tournament decoupled_utility_tournament; do
  archive="discoveries/archives/$study.json"
  journal="discoveries/checkpoints/$study.jsonl"
  if [ -f "$archive" ] && jq -e '.cancelled == false and .evaluated == .search.budget' "$archive" >/dev/null; then
    continue
  fi
  flag=--checkpoint
  if [ -f "$journal" ]; then
    flag=--resume
  fi
  ./bin/fluxlab-linux-x86_64 evolve "discoveries/studies/$study.json" "$flag" "$journal" --out "$archive"
done
python3 -B discoveries/studies/snapshot.py --export
```

The last command re-evaluates the selected designs, regenerates the report and exports the decoupled leader to the workbench.

# Discovery campaign complete

All 62 native studies finished with `cancelled == false` at their published budgets. The journals contain 130,216 trials and 48,829 native feasible results. The four structured scans contain 3,072 cases, of which 1,219 passed. The 16 numbered designs passed independent fixed level-7 verification and the web viewer import. [Campaign results](REPORT.md) · [Finalist measurements](archives/verified_selections.json) · [Viewer checks](archives/viewer_verification.json)

## Neon’s seven unfinished studies and the two symmetry journals

| Study | Completed / budget | Native feasible | Seed |
|---|---:|---:|---:|
| [decoupled_compact_map_elites](archives/decoupled_compact_map_elites.json) | 5,000 / 5,000 | 621 | 61101 |
| [decoupled_utility_map_elites](archives/decoupled_utility_map_elites.json) | 5,000 / 5,000 | 763 | 61102 |
| [bonded_utility_map_elites](archives/bonded_utility_map_elites.json) | 5,000 / 5,000 | 768 | 61102 |
| [polish_contour_toroid](archives/polish_contour_toroid.json) | 10,000 / 10,000 | 1 | 64001 |
| [polish_curve_symmetric](archives/polish_curve_symmetric.json) | 10,000 / 10,000 | 8,451 | 64003 |
| [bonded_utility_tournament](archives/bonded_utility_tournament.json) | 5,000 / 5,000 | 612 | 61002 |
| [decoupled_utility_tournament](archives/decoupled_utility_tournament.json) | 5,000 / 5,000 | 490 | 61002 |
| [curve_symmetry_mirrored](archives/curve_symmetry_mirrored.json) | 128 / 128 | 13 | 65002 |
| [curve_symmetry_rotational](archives/curve_symmetry_rotational.json) | 128 / 128 | 15 | 65001 |

Both 128-trial curve symmetry journals reproduced their published archives. Neon's original compressed package supplied 56,816 trials. Surviving reconstruction journals were matched to those prefixes and replayed with the bundled executable. The remaining budgets and follow-ups were run from those inputs. The complete original Astra bundle was unavailable.

## Restore and verify

The base package and 41 compressed completion chunks reconstruct 62 journals (4.65 GiB uncompressed). The completion data occupies 285.0 MiB. The restore script checks the base package, applies the suffixes in numeric order and checks the full journal hashes. Supply a new directory name or a directory already matching the manifest. [Full-journal checksums](restart/completion/JOURNALS.sha256)

```bash
# From the repository root, using GNU coreutils, tar and zstd
bash discoveries/restart/restore.sh
# For an independent copy at another path
bash discoveries/restart/restore.sh /tmp/test-restore
manifest="$PWD/discoveries/restart/completion/JOURNALS.sha256"
(cd /tmp/test-restore && sha256sum --quiet -c "$manifest")
```

To rebuild the completion package itself, unpack the original handoff alone and run the packer against the verified complete journals. The published 24 MiB chunks and manifest were reproduced byte-for-byte with Python 3.11+ and Zstandard 1.5.7.

```bash
mkdir -p /tmp/fluxlab-base
sha256sum --quiet -c discoveries/restart/SHA256SUMS
cat discoveries/restart/checkpoints.tar.zst.[0-9][0-9][0-9] | zstd -dc | tar -C /tmp/fluxlab-base -xf -
python3 -B discoveries/restart/pack_completion.py /tmp/fluxlab-base/checkpoints /tmp/test-restore /tmp/repacked
diff -qr discoveries/restart/completion /tmp/repacked
```

## Reproduce the results

A completed journal can recreate its native archive without evaluating further trials. Each saved study includes its catalog configuration, search bounds, seed, population and budget. Use a new checkpoint path with `--checkpoint` to recompute a study from scratch.

```bash
export RAYON_NUM_THREADS=$(nproc)
study=decoupled_utility_map_elites
./bin/fluxlab-linux-x86_64 evolve "discoveries/studies/$study.json" \
  --resume "discoveries/checkpoints/$study.jsonl" --out "/tmp/$study.json"
cargo build --locked --release --example campaign_mesh
python3 -B discoveries/studies/snapshot.py --complete --export
node discoveries/studies/viewer_check.mjs
```

The following commands regenerate the deterministic transfer, packing and fixed-mesh follow-ups. The native `transfer_*` and `utility_packing_*` inputs can be run with the same `evolve` command. Run the operating tracks before packing so the opposite coupling’s parent is available. Each refinement has a study JSON under `studies/` and measured trials under `archives/`.

```bash
python3 -B discoveries/studies/transfer.py
python3 -B discoveries/studies/shape_refinement.py
for mode in bonded decoupled; do
  for size in utility 1000 500; do
    python3 -B discoveries/studies/operating_point.py "${mode}_${size}"
  done
done
for mode in bonded decoupled; do
  for size in utility 1000 500; do
    python3 -B discoveries/studies/operating_point.py "${mode}_${size}" --packing
  done
  python3 -B discoveries/studies/current_trim.py "$mode"
  python3 -B discoveries/studies/low_fill.py "$mode"
done
python3 -B discoveries/studies/basin_refine.py high-field
python3 -B discoveries/studies/basin_refine.py architectures
python3 -B discoveries/studies/basin_refine.py installed-drives
```

The high-field and utility architecture scripts preserve the seed filename or parent study and zero-based trial in `*_origin.json`. The architecture rounds need the four completed utility archives. Design 01 is also exported as the [viewer workspace](../fluxlab-workspace.json).

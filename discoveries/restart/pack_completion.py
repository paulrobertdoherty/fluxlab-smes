"""Recreate journal completion chunks from the original handoff and a complete campaign."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


def pack(base, final, destination):
    discovery = Path(__file__).resolve().parents[1]
    inputs = {}
    for path in (discovery / "studies").glob("*.json"):
        study = json.loads(path.read_bytes())
        if "config" in study and "budget" in study:
            inputs[path.stem] = study
    names = {p.stem for p in final.glob("*.jsonl")}
    if not inputs or names != set(inputs):
        raise ValueError("Final directory must contain exactly one journal per native study")
    if not base.is_dir() or not any(base.glob("*.jsonl")):
        raise ValueError("Base directory must contain the original handoff journals")
    if not {p.stem for p in base.glob("*.jsonl")} <= names:
        raise ValueError("Final directory is missing a handoff journal")
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        work = Path(temp)
        chunks = work / "completion"
        chunks.mkdir()
        manifest = []
        for name, study in sorted(inputs.items()):
            archive = json.loads((discovery / f"archives/{name}.json").read_bytes())
            if (archive["cancelled"] or archive["evaluated"] != study["budget"] or
                    archive["search"]["budget"] != study["budget"] or archive["search"]["seed"] != study["seed"]):
                raise ValueError(f"Incomplete or mismatched archive for {name}")
            path = final / f"{name}.jsonl"
            original = base / path.name
            prefix_size = original.stat().st_size if original.exists() else 0
            if prefix_size:
                subprocess.run(["cmp", "-sn", str(prefix_size), original, path], check=True)
            with path.open("rb") as journal:
                digest = hashlib.file_digest(journal, "sha256").hexdigest()
                manifest.append(f"{digest}  {path.name}\n")
                if path.stat().st_size == prefix_size:
                    continue
                journal.seek(prefix_size)
                compressed = work / "suffix.zst"
                with compressed.open("wb") as out:
                    subprocess.run(["zstd", "-q", "--long=26", "-10", "-T1", "-c"],
                                   stdin=journal, stdout=out, check=True)
                subprocess.run(["split", "-d", "-a", "3", "-b", "24M", compressed,
                                chunks / (path.name + ".zst.")], check=True)
                compressed.unlink()
        (chunks / "JOURNALS.sha256").write_text("".join(manifest))
        chunks.rename(destination)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path, help="Original handoff checkpoints directory")
    cli.add_argument("final", type=Path, help="Completed raw journals directory")
    cli.add_argument("destination", type=Path, help="New directory for the compressed deltas and manifest")
    options = cli.parse_args()
    pack(options.base, options.final, options.destination)

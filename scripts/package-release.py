"""Package the source, built static frontend and Linux executable for offline use."""
import argparse
import os
from pathlib import Path
import shutil
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--binary", type=Path, default=root / "bin/fluxlab-linux-x86_64")
parser.add_argument("--output", type=Path, default=root / "public/downloads/fluxlab-smes.zip")
args = parser.parse_args()
for required in (args.binary, root / "dist/index.html", root / "dist/solver.wasm"):
    if not required.is_file():
        parser.error(f"Build artifact missing: {required}")

roots = ["data", "docs", "examples", "public", "scripts", "src", "tests", "web", "dist"]
files = [(root / name, name) for name in (
    "Cargo.toml", "Cargo.lock", "index.html", "package.json", "package-lock.json",
    "README.md", "tsconfig.json", "vite.config.ts", ".gitignore",
)]
for name in roots:
    for path in sorted((root / name).rglob("*")):
        rel = path.relative_to(root)
        if path.is_file() and "downloads" not in rel.parts and "__pycache__" not in rel.parts:
            files.append((path, rel.as_posix()))
files.append((args.binary, "bin/fluxlab-linux-x86_64"))
output = args.output.resolve()
output.parent.mkdir(parents=True, exist_ok=True)
with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as temp:
    staging = Path(temp.name)
try:
    with ZipFile(staging, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for path, name in files:
            info = ZipInfo("fluxlab/" + name, date_time=(2020, 1, 1, 0, 0, 0))
            info.create_system = 3
            executable = name.startswith("bin/") or name.endswith(".sh")
            info.external_attr = (0o100755 if executable else 0o100644) << 16
            archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    os.replace(staging, output)
finally:
    staging.unlink(missing_ok=True)
if output == root / "public/downloads/fluxlab-smes.zip":
    destination = root / "dist/downloads" / output.name
    destination.parent.mkdir(exist_ok=True)
    shutil.copyfile(output, destination)
print(output)

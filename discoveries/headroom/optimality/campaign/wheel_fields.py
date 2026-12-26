"""Independent interval field tables keyed by the full integer geometry."""

from pathlib import Path
from hashlib import sha256
import argparse
import subprocess

from common import HERE, WORK, read
from wide_fields import decode, HEADER, GRIDS, compile_kernel

SRC = HERE / "wheel_kernel.cpp"
BIN = WORK / "wheel_kernel"


def key_data(packs, k):
    assert all(len(row) == 4 and all(type(x) is int for x in row) for row in packs)
    key = "\n".join([" ".join(map(str, row)) for row in [[len(packs), k], *packs]])
    return (key + "\n").encode()


def path(packs, k):
    payload = key_data(packs, k)
    n = len(packs)
    tag = sha256(payload).hexdigest()[:24]
    file = WORK / f"wheel_{k}_{tag}.bin"
    if not BIN.exists() or BIN.stat().st_mtime_ns < max(
        SRC.stat().st_mtime_ns, HEADER.stat().st_mtime_ns
    ):
        compile_kernel(SRC, BIN)
    size = ((n + 1) // 2 * k * k + 97) * n * 64
    if (
        not file.exists()
        or file.stat().st_mtime_ns < BIN.stat().st_mtime_ns
        or file.stat().st_size != size
    ):
        part = file.with_suffix(".partial")
        with part.open("wb") as f:
            subprocess.run([BIN], input=payload, stdout=f, check=True)
        assert part.stat().st_size == size
        part.replace(file)
    return file


def rows(packs, k):
    n = len(packs)
    return decode(path(packs, k), (n + 1) // 2 * k * k + 97, n)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    ap = argparse.ArgumentParser()
    ap.add_argument("design", type=Path)
    ap.add_argument("k", type=int, nargs="*", default=GRIDS)
    args = ap.parse_args()
    g = read(args.design)["packs_um"]
    for k in args.k:
        print(k, path(g, k), flush=True)

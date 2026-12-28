"""Batched FP64 influences for the O2d search. No device fallback."""
import ctypes as ct
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
CAMPAIGN = HERE.parents[1] / "optimality/campaign"
sys.path.insert(0, str(CAMPAIGN))
from common import WORK


def check(error):
    if error:
        raise RuntimeError(error.decode())


class Circles:
    def __init__(self, backend):
        if backend not in ("host", "cuda"):
            raise ValueError("Unknown backend")
        self.path = WORK / f"circles_{backend}.so"
        self.lib = ct.CDLL(str(self.path))
        self.lib.device_name.argtypes = [ct.c_char_p, ct.c_int]
        self.lib.device_name.restype = ct.c_char_p
        message = ct.create_string_buffer(256)
        check(self.lib.device_name(message, len(message)))
        self.name = message.value.decode()
        if not self.name.startswith("CUDA " if backend == "cuda" else "CPU "):
            raise RuntimeError(f"Unexpected backend {self.name}")
        array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
        self.lib.response.argtypes = [ct.c_int, ct.c_int, array, array]
        self.lib.response.restype = ct.c_char_p

    def __call__(self, packs_um, k):
        packs = np.asarray(packs_um)
        if not np.issubdtype(packs.dtype, np.integer):
            raise ValueError("Expected integer micrometres")
        packs = np.ascontiguousarray(packs, dtype=np.float64) / 1e6
        if packs.shape[1:] != (5, 4) or packs.ndim != 3 or not 1 <= len(packs) <= 256:
            raise ValueError("Expected 1–256 five-ring geometries")
        if (not np.isfinite(packs).all() or np.any(packs[:, :, 0] <= packs[:, :, 2])
                or np.any(packs[:, :, 2:] <= 0) or np.any(np.diff(packs[:, :, 1]) <= 0)
                or np.any(packs[:, :, 3] != packs[:, :1, 3])
                or np.any(packs != packs[:, ::-1] * [1, -1, 1, 1])):
            raise ValueError("Need mirrored rings, ordered in z, with equal heights")
        if k not in range(16, 129, 16):
            raise ValueError("Expected k=16,32,...,128")
        out = np.empty((len(packs), 3, 5, 3, k, k))
        check(self.lib.response(len(packs), k, packs, out))
        if not np.isfinite(out).all():
            raise ArithmeticError("Nonfinite circular response")
        return out


def expand(packs_um, half):
    """Reflect the two lower receiver layers into graded.field's full layout."""
    r, z, w, h = np.array(packs_um).T / 1e6
    k = half.shape[-1]
    d = (np.arange(k) + .5) / k - .5
    x = r[:, None, None] + w[:, None, None] * d
    y = z[:, None, None] + h[:, None, None] * d[:, None]
    p = np.stack(np.broadcast_arrays(x, y), axis=3)
    data = np.empty((5, 5, 3, k, k))
    data[:3] = half
    data[3:] = half[1::-1, ::-1, :, ::-1, :]
    data[3:, :, 1] *= -1
    return r, z, w, h, p, data

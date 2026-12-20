"""Exercise the native C API without Rust, CLP or a prior build.

Run with Python 3 for the CPU mirror, or pass --backend cuda on a CUDA host.
"""
import argparse
import ctypes as ct
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


def library(directory, backend, arch):
    if backend == "host":
        compiler = ["g++", "-x", "c++", "-fPIC", "-ffp-contract=off", "-fno-math-errno"]
    else:
        nvcc = shutil.which("nvcc")
        if not nvcc:
            raise RuntimeError("CUDA tests need nvcc on PATH")
        compiler = [nvcc, "-Xcompiler=-fPIC", "--fmad=false", "--cudart=static", f"-arch=sm_{arch}"]
        # Standalone NVIDIA toolkit archives may place static libraries in lib/.
        libs = Path(nvcc).resolve().parents[1] / "lib"
        if (libs / "libcudart_static.a").exists():
            compiler.append(f"-L{libs}")
    output = Path(directory) / "kernels.so"
    subprocess.run(compiler + ["-O3", "-std=c++17", "-shared", Path(__file__).with_name("kernels.cu"),
                               "-o", output], check=True)
    lib = ct.CDLL(str(output))
    i, p = ct.c_int, ct.POINTER(ct.c_double)
    lib.gpu_info.argtypes = [ct.c_char_p, i]
    lib.gpu_error.restype = ct.c_char_p
    lib.gpu_fields.argtypes = lib.gpu_pdf.argtypes = lib.gpu_loads.argtypes = [i, p, i, p, p]
    lib.gpu_matrix.argtypes = [i, p, i, p]
    lib.gpu_screen.argtypes = [i, p, ct.c_double, p, p]
    return lib


def array(values):
    return (ct.c_double * len(values))(*values)


# A straight segment of length 2 running along x with core radius 0.2.
SEGMENT = [0, 0, 0, 1, 0, 0, 2, .2, 1, 3, 0, 2, 0, 0]
SIZES = (1, 31, 32, 33, 127, 128, 129)  # straddle warp and tile boundaries


class NativeKernels(unittest.TestCase):
    backend = "host"
    arch = 90

    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.lib = library(directory.name, cls.backend, cls.arch)
        label = ct.create_string_buffer(256)
        if cls.lib.gpu_info(label, len(label)):
            raise RuntimeError(cls.lib.gpu_error().decode())
        if not label.value.startswith(b"CUDA " if cls.backend == "cuda" else b"CPU "):
            raise RuntimeError(f"Unexpected device {label.value}")
        print(label.value.decode(), flush=True)

    def check(self, status):
        self.assertEqual(status, 0, self.lib.gpu_error().decode())

    def close(self, actual, expected):
        self.assertTrue(math.isclose(actual, expected, rel_tol=2e-11, abs_tol=1e-18),
                        (actual, expected))

    def test_invalid_inputs(self):
        self.assertNotEqual(self.lib.gpu_fields(1, None, 0, None, None), 0)
        self.assertTrue(self.lib.gpu_error())
        self.assertNotEqual(self.lib.gpu_pdf(0, None, 0, None, None), 0)
        self.assertNotEqual(self.lib.gpu_screen(1, None, .2, None, None), 0)
        bad = SEGMENT.copy()
        bad[10] = 1  # coil index out of bounds
        self.assertNotEqual(self.lib.gpu_matrix(1, array(bad), 1, array([0])), 0)

    def test_fields_and_density(self):
        frame = [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1, 2, 3]
        for n in SIZES:
            for m in (1, 127, 128, 129):
                # At (0,1,0) the field is purely axial. The last probe has no core.
                points = array([0, 1, 0, .1]*(m-1) + [0, 1, 0, 0])
                pdf = array([0]*m)
                field = array([0]*(3*m))
                self.check(self.lib.gpu_pdf(n, array(frame*n), m, points, pdf))
                self.check(self.lib.gpu_fields(n, array(SEGMENT*n), m, points, field))
                for i in range(m):
                    self.close(pdf[i], 1/math.pi * (2/(math.pi*5)) * (3/(math.pi*9)))
                    h2 = 1 + (.04 if i == m-1 else .025)
                    self.close(field[3*i], 0)
                    self.close(field[3*i+1], 0)
                    self.close(field[3*i+2], 3e-7*n*2 / math.sqrt(1+h2) / h2)

    def test_lorentz(self):
        # x-directed dl crossed with +z field gives a negative y force.
        samples = array([0, 1, 0, .1, 2, 0, 0, 5, 0, 1, 0, 0, 0, 0, 0, 0])
        result = array([0]*6)
        self.check(self.lib.gpu_loads(1, array(SEGMENT), 2, samples, result))
        self.close(result[1], -10 * 6e-7 / math.sqrt(2.025) / 1.025)
        self.close(result[5], 6e-7 / math.sqrt(2.04) / 1.04)
        for k in (0, 2, 3, 4):
            self.close(result[k], 0)

    def test_screen(self):
        # Two parallel lines, a unit distance apart. Only the other line
        # contributes to B, while both lines contribute to the energy.
        geom = array([0, 0, 0, 2, 0, 0, 0, 1, 0, 2, 0, 0])
        field, energy = array([0]*18), ct.c_double()
        self.check(self.lib.gpu_screen(2, geom, .2, field, ct.byref(energy)))
        self.close(energy.value, 4*sum(1/math.sqrt(h2) + 1/math.sqrt(h2+4/3) for h2 in (.04, 1.04)))
        for i, sign in enumerate((-1, 1)):
            for k, dx2 in enumerate(((0, 4/3), (0, 4/3), (1/3, 1/3))):
                start = i*9 + k*3
                self.close(field[start], 0)
                self.close(field[start+1], 0)
                self.close(field[start+2], sign*sum((x+1.04)**-1.5 for x in dx2))
        for n in SIZES:
            # A line repeated n times has n² times the energy.
            self.check(self.lib.gpu_screen(n, array(geom[:6]*n), .2, array([0]*(9*n)), ct.byref(energy)))
            self.close(energy.value, n*n*(10 + 2/math.sqrt(.04+4/3)))

    def test_matrix(self):
        # Coincident, reversed and perpendicular segments with interleaved coils.
        anti = [0, 0, 0, -1, 0, 0, 2, .2, 1, 3, 1, -2, 0, 0]
        orth = [0, 0, 0, 0, 1, 0, 2, .2, 1, 3, 2, 0, 2, 0]
        inductance = 2e-7*(2*math.asinh(10) - math.hypot(2, .2) + .2)
        matrix = array([0]*9)
        self.check(self.lib.gpu_matrix(4, array(SEGMENT+anti+SEGMENT+orth), 3, matrix))
        for actual, k in zip(matrix, [4, -2, 0, -2, 1, 0, 0, 0, 1]):
            self.close(actual, k*inductance)
        for n in SIZES:
            self.check(self.lib.gpu_matrix(n, array(SEGMENT*n), 1, matrix))
            self.close(matrix[0], inductance*n*n)

    def test_skew_mutual(self):
        # For two lines at fixed vertical separation, integrate the smoothed
        # Neumann potential directly with tensor-product Simpson quadrature.
        skew = [0, 0, 2, .6, .8, 0, 2, .2, 2, 1, 1, 1.2, 1.6, 0]
        matrix = array([0]*4)
        self.check(self.lib.gpu_matrix(2, array(SEGMENT+skew), 2, matrix))
        steps = 256
        h = 2/steps
        rule = [(i*h-1, 1 if i in (0, steps) else 4 if i % 2 else 2) for i in range(steps+1)]
        integral = math.fsum(a*b/math.sqrt((x-.6*y)**2 + (.8*y)**2 + 4.04)
                             for x, a in rule for y, b in rule) * (h/3)**2
        self.close(matrix[1], 1e-7*2*.6*integral)
        self.assertEqual(matrix[1], matrix[2])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("host", "cuda"), default="host")
    parser.add_argument("--arch", type=int, default=90, help="CUDA SM number")
    args, rest = parser.parse_known_args()
    NativeKernels.backend = args.backend
    NativeKernels.arch = args.arch
    unittest.main(argv=[sys.argv[0], *rest])

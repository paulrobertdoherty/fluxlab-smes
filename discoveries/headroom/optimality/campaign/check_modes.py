"""Regression check. Compare a direct complex Cartesian sum with the verifier."""

from math import tau, sin, cos
import numpy as np

from common import HERE
from certificate import exact
from tangent import prepare, block, braced_bars
from braced import PINS, flip, M, layout, MODULUS
from modes import num


def direct(pins, m, bars, k):
    n = len(pins)
    A = np.zeros((3 * n, 3 * n), complex)
    for i, j, h, N, EA in bars:
        a = tau * h / m
        rot = np.array([[cos(a), -sin(a), 0.0], [sin(a), cos(a), 0.0], [0.0, 0.0, 1.0]])
        ri, zi = pins[i]
        rj, zj = pins[j]
        d = np.array([ri, 0.0, zi]) - rot @ np.array([rj, 0.0, zj])
        L = np.linalg.norm(d)
        terms = ((EA - N) * np.outer(d, d) / L**2 + N * np.eye(3)) / (1e6 * L)
        T = np.zeros((3, 3 * n), complex)
        T[:, 3 * i : 3 * i + 3] += np.eye(3)
        T[:, 3 * j : 3 * j + 3] -= np.exp(1j * k * a) * rot
        A += T.conj().T @ terms @ T
    return A


def check():
    design = exact(HERE / "braced.json")
    bars = list(braced_bars())
    points = [tuple(map(num, pair)) for pair in PINS]
    reps = [(i, j, h, num(N), num(EA)) for i, j, h, N, EA in bars[:68]]
    for key, group, area in layout(design):
        for i, j, h in group:
            weight = num(area) / len(group)
            reps.append((i, j, h, design["tie_stress_Pa"] * weight, MODULUS * weight))
    entries = prepare(PINS, M, bars)
    for k in (0, 1, 2, 3, 7, 17, 32, 43, 63, 64):
        A = direct(points, M, reps, k)
        if k < 2:
            t = np.tile([1.0, 1j, 0] if k else [0.0, 0.0, 1.0], len(points))
            assert np.max(abs(A @ t)) < 1e-7
        projected = []
        for p in (-1, 1):
            U = np.zeros((96, 48), complex)
            for j in range(32):
                i = min(j, flip(j))
                U[3 * j : 3 * j + 3, 3 * i : 3 * i + 3] = np.diag(
                    [1.0, 1j, 1.0] if i == j else [p, p * 1j, -p]
                )
            if (k, p) == (0, -1):
                U = np.delete(U, 2, axis=1)
            if (k, p) == (1, 1):
                U = np.delete(U, 0, axis=1)
            projected.append(U)
            B = block(PINS, M, flip, entries, k, p)
            interval = np.array([[num(x) for x in row] for row in B])
            err = np.max(abs(U.conj().T @ A @ U - interval))
            assert err < 1e-7, (k, p, err)
        assert np.max(abs(projected[0].conj().T @ A @ projected[1])) < 1e-7
    print("Cartesian projection, parity and translation checks passed.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    check()

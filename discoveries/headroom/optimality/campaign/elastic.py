"""O2c displacement compatibility at constant magnetic dead loads.

Solve in the reflection-symmetric, axisymmetric subspace. All orbit images
have the same strain. An unconstrained negative mode is tested separately.
"""

from math import tau, pi
import numpy as np

from common import HERE, read, table, save
from certificate import exact, SIGC, SIGT
from braced import PINS, M, flip, layout, MODULUS
from modes import num


def data():
    config = exact(HERE / "braced.json")
    primary = read(HERE / "braced_certificate.json")["comparison_N_EA"]
    A = read(HERE / "wide.json")["installed"]
    area = A["hoop_m2"] + A["radial_m2"] + A["vertical_m2"]
    edges = [tuple(e[:3]) for e in primary]
    counts = [M] * len(edges)
    mod = [MODULUS] * 16 + [107e9] * 52
    for key, group, total in layout(config):
        edges.append(key)
        counts.append(M * len(group) // 2)
        area.append(num(total) * 2 / len(group))
        mod.append(MODULUS)
    return edges, np.array(counts), np.array(area), np.array(mod)


def midpoint(pair):
    return (float(pair[0]) + float(pair[1])) / 2


def geometry(pins, edges, m, mirror):
    # Each physical bar length is ||D @ (X+u)||.
    n = len(pins)
    T = np.zeros((n, 2, n))
    assert all(mirror(i) != i for i in range(n))
    for i in range(n):
        j = min(i, mirror(i))
        T[i, 0, 2 * j] = 1.0
        T[i, 1, 2 * j + 1] = 1.0 if i == j else -1.0
    a, b, h = np.asarray(edges).T
    c, s = np.cos(tau * h / m)[:, None], np.sin(tau * h / m)[:, None]
    D = np.stack([T[a, 0] - c * T[b, 0], -s * T[b, 0], T[a, 1] - T[b, 1]], axis=1)
    x = np.array(pins)[: n // 2].ravel()
    assert np.max(np.abs(T @ x - pins)) < 1e-12
    return T, D, x


class Model:
    def __init__(self):
        self.edges, self.count, self.area, self.mod = data()
        self.T, self.D, self.x = geometry(
            [(num(r), num(z)) for r, z in PINS], self.edges, M, flip
        )
        self.w = self.count / M
        self.EA = self.area * self.mod
        self.L, self.G = self.geom(np.zeros_like(self.x))
        self.carbon = self.mod == MODULUS
        self.brace = np.arange(len(self.edges)) >= 68
        self.prestress = self.brace * 1e6
        # A balanced alternative. Solve for the minimum complementary energy
        # forces in the primaries to close the installation reactions.
        g = self.G[:68]
        k = self.EA[:68] / self.L[:68]
        self.balanced = self.prestress.copy()
        load = self.G.T @ (self.prestress * self.w * self.area)
        N = -k * (g @ np.linalg.solve((g.T * k) @ g, load))
        self.balanced[:68] = N / self.area[:68]
        assert np.max(np.abs(self.G.T @ (self.balanced * self.w * self.area))) < 1e-4

    def geom(self, u):
        line = self.D @ (self.x + u)
        L = np.linalg.norm(line, axis=1)
        G = np.einsum("bi,bij->bj", line / L[:, None], self.D)
        return L, G

    def response(self, u, F, initial, nonlinear, taut):
        if nonlinear:
            L, G = self.geom(u)
            dl = L - self.L
        else:
            G = self.G
            dl = G @ u
            L = self.L
        # Exact affine axial law at installation, with spring rate EA/L.
        trial = initial + self.mod * dl / self.L
        active = (trial > 0) | (~self.carbon) if taut else np.ones(len(trial), bool)
        N = self.area * trial * active
        g = G.T @ (N * self.w) - F
        t = N * self.w / L if nonlinear else np.zeros(len(N))
        K = G.T @ (G * (self.w * active * self.EA / self.L - t)[:, None])
        if nonlinear:
            D = self.D.reshape(-1, len(F))
            K += D.T @ (D * np.repeat(t, 3)[:, None])
        U = (
            0.5 * np.sum(self.w * active * trial**2 * self.area * self.L / self.mod)
            - F @ u
        )
        return g, K, U, trial, N, L

    def solve(self, F, initial, nonlinear, taut, start=None):
        u = np.zeros_like(F) if start is None else start.copy()
        for iteration in range(101):
            g, K, U, trial, N, L = self.response(u, F, initial, nonlinear, taut)
            relative = np.linalg.norm(g) / max(np.linalg.norm(F), 1e6)
            if relative < 3e-9:
                break
            step = -np.linalg.solve(K, g)
            if g @ step >= 0:
                lam = np.linalg.eigvalsh(K)[0]
                step = -np.linalg.solve(K + np.eye(len(F)) * (1.0e4 - lam), g)
            for count in range(42):
                v = u + 2.0**-count * step
                grad, _, val, *_ = self.response(v, F, initial, nonlinear, taut)
                if val < U + 0.0001 * g @ (v - u) or np.linalg.norm(
                    grad
                ) < 0.5 * np.linalg.norm(g):
                    u = v
                    break
            else:
                raise ValueError(("line search", relative))
        assert relative < 1.0e-6, (iteration, relative)
        return u, trial, N, L, relative, np.linalg.eigvalsh(K)[0]

    def analyze(self, label, k, F, init, nonlinear, taut, start=None):
        u, trial, N, L, res, mineig = self.solve(F, init, nonlinear, taut, start)
        ur, uz = (self.T @ u).T
        e = N / self.area
        mask = self.brace
        rod = ~self.carbon
        slack = (trial <= 0) & mask
        el = (
            -4 * N[rod] * L[rod] ** 2 * 1.5 / (pi * self.mod[rod] * self.area[rod] ** 2)
        )
        radial = e[16:40:3]
        rec = dict(
            k=k,
            case=label,
            residual=res,
            min_reduced_N_m=mineig,
            dr_min_mm=ur.min() * 1000,
            dr_max_mm=ur.max() * 1000,
            dz_max_mm=max(abs(uz)) * 1000,
            trial_min_MPa=trial[mask].min() / 1e6,
            trial_max_MPa=trial[mask].max() / 1e6,
            slack=int(self.count[slack].sum()),
            overstress=int(self.count[(trial > SIGT) & mask].sum()),
            peak_hoop_MPa=e[:16].max() / 1e6,
            slack_hoops=int(self.count[:16][trial[:16] <= 0].sum()),
            peak_rod_compression_MPa=max(0.0, -min(e[rod])) / 1e6,
            peak_rod_tension_MPa=max(0.0, max(e[rod])) / 1e6,
            overloaded_rods=int(self.count[(abs(e) > SIGC) & rod].sum()),
            euler=max(el),
            crosslink_abs_MPa=max(abs(radial)) / 1e6,
        )
        if nonlinear:
            rec.update(
                max_length_change_mm=1000 * max(abs(L - self.L)),
                max_brace_shortening_mm=1000 * max((self.L - L)[mask]),
                max_brace_extension_mm=1000 * max((L - self.L)[mask]),
            )
        print(
            k,
            label,
            rec["slack"],
            rec["overstress"],
            round(rec["trial_min_MPa"], 2),
            round(rec["trial_max_MPa"], 2),
            round(rec["euler"], 3),
            flush=True,
        )
        detail = dict(
            radial_axial_m=(self.T @ u).tolist(),
            trial_MPa=(trial / 1e6).tolist(),
            signed_actual_N=N.tolist(),
        )
        return rec, detail, u


def run():
    model = Model()
    details = dict(
        edges=model.edges,
        count=model.count.tolist(),
        balanced_initial_MPa=(model.balanced / 1e6).tolist(),
        cases={},
    )
    rows = []

    def test(label, k, *args):
        rec, detail, u = model.analyze(label, k, *args)
        rows.append(rec)
        details["cases"][f"{k}_{label}"] = detail
        return u

    test("installed_free", 0, np.zeros_like(model.x), model.prestress, True, True)
    for k, d in read(HERE / "braced_loads.json").items():
        f = np.array([[midpoint(x) for x in pair] for pair in d["meridian_N"]]) / M
        F = np.einsum("ijk,ij->k", model.T, f)
        # Reconstruct actual original static equilibrium before solving compatibility.
        target = np.array(
            list(map(midpoint, d["primary_N"])) + (model.area[68:] * 1e6).tolist()
        )
        assert np.max(np.abs(model.G.T @ (model.w * target) - F)) < 1e-3
        for label, initial in [("free", model.prestress), ("balanced", model.balanced)]:
            test(label + "_linear_signed", k, F, initial, False, False)
            seed = test(label + "_linear_unilateral", k, F, initial, False, True)
            test(label + "_finite_signed", k, F, initial, True, False, seed)
            test(label + "_finite_unilateral", k, F, initial, True, True, seed)
    table(HERE / "braced_elastic.csv", rows)
    save(HERE / "braced_displacements.json", details)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    run()

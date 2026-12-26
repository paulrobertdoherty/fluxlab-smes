"""Numerical selection of a single installed schedule. No numerical pass earns credit."""

import argparse
from math import ceil
import numpy as np
from scipy.optimize import minimize

from common import HERE, read, table, save
from graded import field, reflect
from wheel import schedule, em_price
from wheel_search import rib_areas, estimate
from wheel_fields import path, GRIDS
from axis_model import E0


def cache(packs, k):
    n = len(packs)
    r, z, w, h = np.array(packs).T / 1e6
    d = (np.arange(k) + 0.5) / k - 0.5
    x = r[:, None] + w[:, None] * d
    y = z[:, None] + h[:, None] * d
    p = np.stack(np.broadcast_arrays(x[:, None, :], y[:, :, None]), axis=3)
    lines = np.fromfile(path(packs, k), dtype="<f8").reshape(-1, n, 4, 2)
    raw = lines[:-97, :, :3, :].mean(-1).reshape((n + 1) // 2, k, k, n, 3)
    A = np.empty((n, n, 3, k, k))
    A[: (n + 1) // 2] = raw.transpose(0, 3, 4, 1, 2)
    A[n - n // 2 :] = A[: n // 2][::-1, ::-1, :, ::-1, :]
    A[n - n // 2 :, :, 1] *= -1
    return r, z, w, h, p, A


def grade(c, m, start=None):
    n = len(c[0])
    if start is None:
        start = [0.965] + [1.0] * ((n + 1) // 2 - 2)

    def score(x):
        u = reflect(np.r_[x, 1.0], n)
        s = field(c, u)
        p = em_price(s, m)
        return p["required"] + 10.0 * max(0.0, s["pressure"] / 1.0e8 - 0.94)

    res = minimize(
        score,
        start,
        method="Nelder-Mead",
        bounds=[(0.82, 1.14)] * len(start),
        options={"maxiter": 120, "xatol": 1.0e-8, "fatol": 1.0e-8},
    )
    return reflect(np.r_[res.x, 1.0], n)


def drives(caches, m):
    # Normalize on both extrema. One drive is kept thereafter.
    grade_guess = None
    for c in (caches[0], caches[-1]):
        ratio = grade(c, m, grade_guess)
        grade_guess = ratio[: (len(ratio) + 1) // 2 - 1]
    raw = [field(c, ratio, False)["energy"] for c in caches]
    return np.rint(ratio * np.sqrt(2 * E0 / (min(raw) + max(raw)))).astype(int).tolist()


def write_design(name, packs, m, hub, share, gain, registration, grids, split=False):
    caches = [cache(packs, k) for k in grids]
    a = drives(caches, m)
    states = [field(c, a, False) for c in caches]
    p = [em_price(v, m) for v in states]
    # Nominal state is the finest available field grid. The free shape
    # and all sections are rounded once and used at every resolution.
    best = schedule(states[-1], m, hub, share, gain, all_modes=True, split=split)
    assert best and min(best["ev"]) > 0

    def rounded(x, scale):
        return np.ceil(x * scale).astype(int)

    def symmetric(x):
        return np.maximum(x, x[::-1])

    X = np.rint(best["X"] * 1e6).astype(int)
    E = [[i, j, h, ceil(A * 1.0e7)] for i, j, h, N, A, Y, L in best["edges"]]
    ribs = np.max([rib_areas(s, m)[0] for s in states], axis=0)
    ribs = rounded(np.maximum(ribs, ribs[::-1, [0, 1, 3, 2]]) * 1.018, 1.0e7)
    # Allow for a small load-line offset in the bending check.
    need = []
    for v, em in zip(states, p):
        delta = 6 * registration * 1.0e-6 * v["gross"] / (m * v["w"] * 1312.0e6)
        need.append(np.sqrt(em["depth"] ** 2 + delta))
    depths = rounded(symmetric(np.max(need, axis=0)) * 1.008, 1.0e5)
    fill = ceil((max(x["required"] for x in p) + 0.0018) * 10000) / 10000
    design = dict(
        model="O2d",
        packs_um=packs,
        turns=1000,
        drives_At=a,
        fill=fill,
        materials="DOMAIN.md",
        sectors=m,
        hub_um=int(1.0e6 * hub),
        registration_um=registration,
        rest_rz_um=X.tolist(),
        depth_10um=depths.tolist(),
        bars_i_j_halfstep_area_01mm2=E,
        ribs_area_01mm2=ribs.tolist(),
        fit=dict(grids=list(grids), share=share, gain=gain),
    )
    print(name, a, fill, "fit min", min(best["ev"]), flush=True)
    if split:
        from wheel_joint import size_joint

        size_joint(design, grids)
    save(HERE / f"{name}.json", design)
    ledger = []
    for k, v in zip(grids, states):
        row = estimate(v, m, hub, share, gain=gain, all_modes=True)
        if split:
            row["estimate_scope"] = "unsplit comparison only"
        print(
            k,
            round(v["energy"] / 3.6e6, 4),
            row["protected"],
            row["min_MN_m"],
            row["issue"],
            flush=True,
        )
        ledger.append(dict(k=k, energy_kWh=v["energy"] / 3.6e6, **row))
    table(HERE / f"{name}_fit.csv", ledger)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--source", default="wheel_control")
    ap.add_argument("--m", type=int, default=304)
    ap.add_argument("--hub", type=float, default=10.0)
    ap.add_argument("--share", type=float, default=0.85)
    ap.add_argument("--gain", type=float, default=1.03)
    ap.add_argument("--offset", type=int, default=3000)
    ap.add_argument("--grids", nargs="+", type=int, default=GRIDS)
    ap.add_argument("--split", action="store_true")
    args = ap.parse_args()
    write_design(
        args.name,
        read(HERE / f"{args.source}.json")["packs_um"],
        args.m,
        args.hub,
        args.share,
        args.gain,
        args.offset,
        args.grids,
        args.split,
    )

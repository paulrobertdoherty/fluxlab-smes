"""Choose a single rounded O2d schedule from a proposed geometry, using CPU tables."""

import argparse
from math import ceil

import numpy as np

from screen import REGISTRATION_UM, EXTRA_ARM_UM, frame, geometry, grade, spectrum
from axis_model import E0
from common import HERE, read, save
from graded import field
from wheel import em_price, schedule
from wheel_fields import GRIDS
from wheel_fit import cache
from wheel_joint import size_joint


def freeze(x):
    packs = geometry(x)
    params = frame(x)
    m = params["m"]
    caches = [cache(packs, k) for k in GRIDS]
    ratio = grade(caches[-1], m)
    raw = [field(c, ratio, False)["energy"] for c in caches]
    amps = np.rint(ratio * np.sqrt(2 * E0 / (min(raw) + max(raw)))).astype(int).tolist()
    states = [field(c, amps, False) for c in caches]
    v = schedule(states[-1], all_modes=None, **params)
    if v is None or min(spectrum(v, m, True)) <= 0:
        raise ValueError("Unstable nominal frame")
    required = []
    need = []
    for s in states:
        price = em_price(s, m)
        required.append(price["required"])
        delta = 6 * REGISTRATION_UM * 1e-6 * s["gross"] / (m * s["w"] * 1312e6)
        need.append(np.sqrt(price["depth"]**2 + delta))
    depth = np.max(need, axis=0)
    design = dict(
        model="O2d", packs_um=packs, turns=1000, drives_At=amps,
        fill=ceil((max(required) + .0018) * 10000) / 10000,
        materials="DOMAIN.md", sectors=m, hub_um=round(params["hub"] * 1e6),
        registration_um=REGISTRATION_UM,
        rest_rz_um=np.rint(v["X"] * 1e6).astype(int).tolist(),
        depth_10um=np.ceil(np.maximum(depth, depth[::-1]) * 1.008e5).astype(int).tolist(),
        bars_i_j_halfstep_area_01mm2=[
            [i, j, h, ceil(area * 1e7)] for i, j, h, n, area, e, length in v["edges"]
        ],
        fit=dict(grids=list(GRIDS), share=params["share"], gain=params["gain"], bias=params["bias"]),
    )
    size_joint(design, GRIDS)
    # Increase separation, paying for both longer arms and thicker crossheads.
    # Scale linearly for the moment increase and compensate for reduced pitch.
    arm = design["fork_um"]
    enlarged = arm + EXTRA_ARM_UM
    design["fork_um"] = enlarged
    design["crosshead_10um"] = [
        ceil(d * enlarged / arm * (p[0] - arm) / (p[0] - enlarged))
        for d, p in zip(design["crosshead_10um"], packs)
    ]
    return design


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--name", default="wheel_h100")
    args = ap.parse_args()
    finalist = read(args.results)["finalists"][args.index]
    save(HERE / f"{args.name}.json", freeze(finalist["x"]))

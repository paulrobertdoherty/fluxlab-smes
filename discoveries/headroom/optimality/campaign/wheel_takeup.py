"""Kinematic strand take-up and a bonded countercheck, separate from O2d scoring.

Map each radial lane to a vertical sine wave with a zero at every attachment.
The wave flattens as the radius increases. No guide, friction or force law is
asserted. This bounds length, strand curvature and travel of the centerlines.
"""

import argparse

from certificate import V, TAU, LIMIT, exact, pos, imax, imin
from common import HERE, save
from wheel_equilibrium import read_bars
from wheel_magnetic import geometry
from wheel_verify import print_intervals


def budget(q):
    rest, _ = read_bars(q)
    packs, _ = geometry(q["packs_um"])
    intervals = []
    sizes = []
    m = q["sectors"]
    for (r, z, w, h), (r0, z0) in zip(packs, rest):
        # Any radius in [R0+u,R+u], u in [-w/2,w/2], and remaining
        # expansion D in [0,R-R0]. A single solution is needed per lane.
        change = r - r0
        inner = r0 - w / 2
        outer = r + w / 2
        pos(change)
        pos(inner)
        # F(q) = mean sqrt(1+q^2 cos^2). Jensen and the second-order
        # Taylor minorant enclose the excess on a full period.
        target = change / inner

        def lower(q):
            y = q.sq()
            return y / 4 - 3 * y.sq() / 64

        lo, hi = 0, 500000
        while hi - lo > 1:
            mid = (hi + lo) // 2
            if lower(V(mid) / 10**6).lo > target.hi:
                hi = mid
            else:
                lo = mid
        slope = V(hi) / 10**6
        pos(lower(slope) - target)
        amplitude = slope * outer / m
        curvature = (1 + (m * slope).sq()).sqrt() / inner
        bending = V(".0001") * curvature / 2
        pos(LIMIT - bending)
        bonded_min = change / (r0 + w / 2)
        pos(bonded_min - LIMIT)
        # A(q)=rho q/m has fixed-D derivative in [0,q/m], by
        # convexity of F. This bounds lane-to-lane variation of A.
        gradient = (slope.sq() + (slope / m).sq()).sqrt()
        stretch = (1 + gradient.sq()).sqrt()
        # Clearance budget for an enlarged lane window. Its center follows
        # z between z0 and z. No contact or packing analysis is inferred.
        window = h * stretch + 2 * amplitude
        diag = (w.sq() + window.sq()).sqrt()
        pos(20 - r - diag / 2)
        intervals.append(
            dict(
                growth_m=change,
                circumference_change_m=TAU * change,
                bonded_min_strain=bonded_min,
                bonded_max_strain=target,
                max_slope=slope,
                max_amplitude_m=amplitude,
                max_curvature_per_m=curvature,
                max_bend_strain=bending,
                max_lane_radial_slope=slope / m,
                max_axial_window_m=window,
                max_envelope_radius_m=r + diag / 2,
            )
        )
        sizes.append((r, z, z0, diag))
    gaps = []
    for (r, z, a, d), (s, y, b, e) in zip(sizes, sizes[1:]):
        # Use only vertical separation. Both levels interpolate with
        # the same scalar fraction. Keep the centerline chord allowance.
        gap = imin(y - z, b - a) - (d + e) / 2 - imax(r, s) * (TAU / 1024).sq() / 4
        pos(gap)
        gaps.append(gap)
    return dict(waves=m, rings=intervals, min_window_gap_m=imin(*gaps))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    ap = argparse.ArgumentParser()
    ap.add_argument("design")
    name = ap.parse_args().design
    report = print_intervals(budget(exact(HERE / f"{name}.json")))
    print(name, report["min_window_gap_m"], report["rings"][0], flush=True)
    save(HERE / f"{name}_takeup.json", report)

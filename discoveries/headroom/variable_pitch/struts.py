"""Screen tube alternatives at fixed truss forces from a FluxLab evaluation.

Pass the input config and the JSON output from fluxlab evaluate. No optimization
results are modified. The estimate does not check load redistribution, joints,
local contact, tube imperfections, packing or overall frame stability.
"""
import argparse
import json
import math
from pathlib import Path


def screen(config, result, cap=1.25, end_diameters=1.0):
    if result["model"] != "truss_membrane_lp" or not result["feasible"]:
        raise ValueError("Expected a feasible truss_membrane_lp result")
    material = config["support"]
    density = material["density"]
    modulus = min(material["young"], material["transverseYoung"])
    strength = min(material["compressive"], material["transverseCompressive"])
    gauge = min(config["build"], config["height"]) / 2
    limit = config["limits"]["diameter"] / 2
    saved, converted, total = 0., 0, 0.
    for part in result["structures"]:
        if part["kind"] != "compression strut":
            continue
        radius, length = part["outer"], part["height"]
        total += part["mass"]
        area = math.pi * radius**2
        force = abs(part["stress_pa"]) * area * config["safety"]
        # Retain the linear program's original stress and reference gauge limits.
        stress = min(strength, math.pi**2 * modulus * gauge**2 / (4 * length**2))
        euler_area = math.sqrt(4 * force * length**2 / (math.pi * modulus))
        stock_area = max(force / stress, euler_area)
        if not math.isclose(stock_area, area, rel_tol=1e-7):
            raise ValueError("Reconstructed solid section disagrees with the solver")
        reach = max(math.hypot(x, y) for x, y, _ in part["link"])
        best = part["mass"]
        for ratio in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
            # For fixed area the factor multiplying I is (1 + ratio²)/(1 - ratio²).
            factor = (1 + ratio**2) / (1 - ratio**2)
            section = max(force / stress, euler_area / math.sqrt(factor))
            outer = math.sqrt(section / (math.pi * (1 - ratio**2)))
            if outer > min(cap * radius, gauge, limit - reach):
                continue
            if outer * (1 - ratio) < .002:
                continue
            solid_length = min(length, 4 * outer * end_diameters)
            volume = section * (length - solid_length) + math.pi * outer**2 * solid_length
            best = min(best, volume * density)
        if best < part["mass"]:
            converted += 1
            saved += part["mass"] - best
    if not math.isclose(total, result["mass"]["supports"], rel_tol=1e-7):
        raise ValueError("Strut mass differs from support mass")
    return dict(radius_cap=cap, end_diameters=end_diameters, converted=converted,
                strut_kg=total, saved_kg=saved,
                estimated_wh_kg=1000 * result["energy_kwh"] / (result["mass_kg"] - saved))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("evaluation", type=Path)
    args = parser.parse_args()
    c, r = (json.loads(p.read_text()) for p in (args.config, args.evaluation))
    for radius_limit, end_length in [(1, 1), (1.25, 0), (1.25, 1), (1.25, 2)]:
        print(json.dumps(screen(c, r, radius_limit, end_length)))

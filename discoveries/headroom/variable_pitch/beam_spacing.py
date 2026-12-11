"""Reprice the winding beams at fixed magnetic loads and different station counts.

Only for these decoupled contour toroids. The truss, ties and attachment
members would have to be solved again to score a new support layout.
"""
import argparse
import json
import math
from pathlib import Path


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def add_scaled(a, b, s):
    return tuple(x + s * y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y*w - z*v, z*u - x*w, x*v - y*u


def interpolate(path, phase):
    i = int(phase) % len(path)
    return add_scaled(path[i], sub(path[(i + 1) % len(path)], path[i]), phase % 1)


def recover(result):
    # FluxLab emits one beam per station followed by three signed attachment
    # reactions per force node. Each pair of linked force nodes shares a load.
    parts = result["structures"]
    beams = [part for part in parts if part["kind"] == "winding beam"]
    n = result["mesh_cells"]
    links = parts[len(beams):len(beams) + 3*n]
    points = [tuple(link["link"][1]) for link in links[::3]]
    forces = dict.fromkeys(points, (0., 0., 0.))
    if len(forces) != n or len(links) != 3*n:
        raise ValueError("Expected one attachment tripod per force node")
    for i, link in enumerate(links):
        a, b = map(tuple, link["link"])
        if b != points[i//3] or link["coil"] != i * len(result["packs"]) // (3*n):
            raise ValueError("Unexpected attachment order or missing tripod member")
        signed = link["stress_pa"] * math.pi * link["outer"]**2
        scale = signed / link["height"]
        forces[b] = add_scaled(forces[b], sub(b, a), scale)
        if a in forces:
            forces[a] = add_scaled(forces[a], sub(b, a), -scale)
    for sample in result["force_samples"]:
        force = forces[tuple(sample["position"])]
        if math.dist(force, sample["force"]) > 1e-7 * max(1., math.hypot(*force)):
            raise ValueError("Recovered force disagrees with solver output")
    return list(forces.items()), beams


def price(config, result, loads, stations):
    packs = result["packs"]
    count = len(loads) // (4 * len(packs))
    if stations % len(packs) or count * 4 * len(packs) != len(loads):
        raise ValueError("Expected equal numbers of cells and stations per pack")
    n = stations // len(packs)
    mat = config["reinforcement"]
    strength = min(mat["tensile"] / config["safety"], mat["young"] * mat["strainLimit"])
    width = config["build"]
    mass, pressure = 0., 0.
    for i, pack in enumerate(packs):
        path = pack["path"]
        nodes = [interpolate(path, j * len(path) / n) for j in range(n)]
        gross = [0.] * n
        moments = [(0., 0., 0.)] * n
        for k in range(count):
            phase = k * n / count
            j = int(phase)
            foot = interpolate(nodes, phase)
            for position, force in loads[4*(i*count+k):4*(i*count+k+1)]:
                gross[j] += math.hypot(*force)
                moments[j] = add_scaled(moments[j], cross(sub(position, foot), force), 1)
        for j in range(n):
            span = math.dist(nodes[j], nodes[(j+1) % n])
            load = gross[j] * config["concentration"]
            pressure = max(pressure, load / (width * span))
            moment = load * span / 4 + math.hypot(*moments[j])
            depth = math.sqrt(6 * moment / (width * strength))
            mass += depth * span * width * mat["density"]
    return dict(stations=stations, beam_kg=mass, bearing_mpa=pressure / 1e6)


def compare(config, result, counts=(216, 360)):
    if (config["coupling"] != "decoupled" or result["model"] != "truss_membrane_lp"
            or not result["feasible"]):
        raise ValueError("Expected a feasible decoupled truss result")
    loads, beams = recover(result)
    original = price(config, result, loads, len(beams))
    if not math.isclose(original["beam_kg"], sum(b["mass"] for b in beams), rel_tol=1e-7):
        raise ValueError("Beam mass differs from the solver")
    return [dict(original_stations=len(beams), **price(config, result, loads, n)) for n in counts]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("evaluation", type=Path)
    args = parser.parse_args()
    for row in compare(json.loads(args.config.read_text()), json.loads(args.evaluation.read_text())):
        print(json.dumps(row))

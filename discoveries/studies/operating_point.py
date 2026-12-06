"""Refine single-winding current and dimensions without automatic sizing."""
import argparse
import itertools

from mesh import mesh_reader, passes_refinement
from refine import bound, read
from scan import Fluxlab, OUT, verified, write_json
from transfer import dimensions_bounds, installed, rescale, TRACKS, SIZES


STEPS = (.32, .22, .15, .09, .05)
FILLS = (.05, .10, .15, .25, .35, .50, .72, .85, .95)
PARENTS = {
    "bonded_utility": ("density_bonded_utility_r4", "transfer_bonded_utility"),
    "decoupled_utility": ("transfer_decoupled_1000", "density_decoupled_utility_r3"),
}


def neighbors(center, step):
    yield "center", center
    for keys in (("build",), ("height",), ("band",), ("former",), ("build", "height")):
        for direction in (-1, 1):
            factor = (1 + step) ** direction
            c = dict(center)
            c[keys[0]] *= factor
            if len(keys) == 2:
                c[keys[1]] /= factor
            yield "/".join(keys) + ("+" if direction == 1 else "-"), c
    if center["coupling"] == "bonded":
        for direction in (-1, 1):
            yield f"prestress {direction:+}", dict(
                center, prestress_mpa=max(0, center["prestress_mpa"] + direction * 200 * step))


def endpoint(config, cap, evaluate, server):
    if cap:
        measured = evaluate(config)
        if "mass_kg" not in measured:
            return None
        config = rescale(config, (.995 * cap / measured["mass_kg"]) ** (1/3))
    c = dict(config, limits=dict(config["limits"], mass=cap))
    current = c["current"]
    low, high = 0., current
    for factor in (1., .8, .6, .4):
        guess = current * factor
        if verified(evaluate(dict(c, current=guess))):
            low = guess
            break
        high = guess
    if not low:
        return None
    if low == high:
        while high < 1e7:
            high = min(1e7, high * 1.25)
            if not verified(evaluate(dict(c, current=high))):
                break
            low = high
    for _ in range(10):
        middle = (low + high) / 2
        if verified(evaluate(dict(c, current=middle))):
            low = middle
        else:
            high = middle
    c["current"] = low
    native = server.call("evaluate_config", config=c, auto_size=False)["result"]
    if verified(native) and passes_refinement(native, evaluate(c)):
        return c, native
    return None


def previous(mode, size):
    archive = read(OUT / f"archives/operating_{mode}_{size}.json")
    return archive["trials"][archive["round_winners"][-1]]


def packing_moves(center, alternate, step, first, carbon):
    if first:
        parents = (("same", center), ("opposite", alternate))
    else:
        yield from neighbors(center, step)
        parents = (("same", center),)
    for source, parent in parents:
        fills = FILLS if first else (max(.05, parent["fill"] / (1 + step)),
                                    min(.95, parent["fill"] * (1 + step)))
        for fill in fills:
            c = dict(parent, coupling=center["coupling"], fill=fill)
            if c["coupling"] == "decoupled":
                c["prestress_mpa"] = 0.
            yield f"{source} fill {fill:g}", c
            if c["coupling"] == "bonded" and fill < parent["fill"]:
                stiffness = (parent["band"] * parent["reinforcement"]["young"] +
                             (parent["fill"] - fill) * parent["build"] * parent["sc"]["young"])
                yield f"{source} fill {fill:g} with carbon band", dict(
                    c, band=max(.0002, stiffness / carbon["young"]), reinforcement=carbon)


def control(center, server, evaluate):
    configs = [dict(center, fill=fill) for fill in FILLS]
    batch = server.call("evaluate_batch", configs=configs, auto_size=False)["results"]
    rows = []
    for c, response in zip(configs, batch, strict=True):
        native = response["result"]
        fixed = evaluate(c)
        row = dict(fill=c["fill"], verified=verified(native) and passes_refinement(native, fixed),
                   violations=native["violations"] or fixed["violations"])
        if row["verified"]:
            row.update({key: native[key] for key in
                        ("wh_kg", "energy_kwh", "mass_kg", "peak_t", "current_margin")})
        rows.append(row)
    return rows


def study_input(mode, size, packing, parents):
    spec = dict(algorithm="fixed_mesh_current_bracketing", coupling=mode,
                mass_cap_kg=None if size == "utility" else int(size),
                parents=parents, steps=STEPS, current_bisections=10)
    if packing:
        peer = "decoupled" if mode == "bonded" else "bonded"
        spec.update(fills=FILLS, alternate_parent=dict(
            study=f"operating_{peer}_{size}", trial=previous(peer, size)["id"]))
    return spec


def run(mode, size, packing):
    name = f"{mode}_{size}"
    cap = None if size == "utility" else int(size)
    sources = PARENTS.get(name, (f"transfer_{name}",))
    if packing:
        parent = previous(mode, size)
        centers = [(f"operating_{name}", parent["id"], parent["config"])]
    else:
        centers = []
        for source in sources:
            for trial in read(OUT / f"archives/{source}.json")["candidates"][:3]:
                c = installed(trial["config"])
                c["limits"].update(mass=cap, diameter=40, probe_radius=35)
                if cap is None:
                    c = rescale(c, 9.5 / c["radius"])
                centers.append((source, trial["id"], c))
    prefix = "packing" if packing else "operating"
    parents = [{"study": source, "trial": idx} for source, idx, _ in centers]
    write_json(OUT / f"studies/{prefix}_{name}.json", study_input(mode, size, packing, parents))
    server = Fluxlab()
    trials, winners, calls = [], [], 0
    extra = {}
    try:
        catalog = server.call("list_materials")
        with mesh_reader() as mesh:
            def evaluate(c):
                nonlocal calls
                calls += 1
                return mesh(c)

            center = centers[0][2]
            if packing:
                peer = "decoupled" if mode == "bonded" else "bonded"
                alternate = previous(peer, size)["config"]
                carbon = next(m.copy() for m in catalog["structures"] if m["id"] == "carbon")
                del carbon["specificTensileJPerKg"]
                extra["fixed_winding_control"] = control(center, server, evaluate)
            for number, step in enumerate(STEPS, 1):
                if packing:
                    moves = packing_moves(center, alternate, step, number == 1, carbon)
                elif number == 1:
                    moves = itertools.chain(
                        ((f"{source} trial {index} {move}", c) for move, c in neighbors(seed, step))
                        for source, index, seed in centers)
                    moves = itertools.chain.from_iterable(moves)
                else:
                    moves = neighbors(center, step)
                feasible = []
                for label, config in moves:
                    row = dict(id=len(trials), round=number, move=label)
                    trials.append(row)
                    measured = endpoint(config, cap, evaluate, server)
                    if measured:
                        c, r = measured
                        row.update(config=c, **{k: r[k] for k in
                            ("wh_kg", "energy_kwh", "mass_kg", "peak_t", "level", "diagnostics")})
                        feasible.append(row)
                if not feasible:
                    raise RuntimeError(f"No verified endpoint in {name} round {number}")
                best = max(feasible, key=lambda r: r["wh_kg"])
                center = best["config"]
                winners.append(best["id"])
                print(name, "packing" if packing else "operating", number, best["wh_kg"], flush=True)
    finally:
        server.close()

    write_json(OUT / f"archives/{prefix}_{name}.json",
               dict(parents=parents, steps=STEPS, mesh_evaluations=calls,
                    round_winners=winners, trials=trials, **extra))
    if packing and size == "utility":
        bounds = dimensions_bounds(center, (("radius", .90, 1.18), ("height", .65, 1.45),
                                   ("build", .57, 1.65), ("current", .75, 1.27),
                                   ("band", .55, 1.55), ("former", .62, 1.44)))
        bounds.append(bound("fill", .06, .30))
        if mode == "bonded":
            bounds.append(bound("prestress_mpa", 0, 160))
        write_json(OUT / f"studies/utility_packing_{mode}.json",
                   dict(config=center, bounds=bounds, algorithm="cmaes", goal="wh_kg",
                        seed=68001 + TRACKS.index(mode), population=40, budget=10000,
                        top_k=16, auto_size=False, lock_uniform=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track", choices=tuple(f"{m}_{s}" for m, s in itertools.product(TRACKS, SIZES)))
    parser.add_argument("--packing", action="store_true")
    args = parser.parse_args()
    run(*args.track.split("_"), args.packing)

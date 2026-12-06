"""Recheck dense utility proposals at fixed mesh and optimize their installed operating point."""
import argparse
from itertools import product
from mesh import mesh_reader
from operating_point import endpoint, neighbors
from refine import read
from scan import Fluxlab, OUT, write_json
from transfer import installed


def parent_check(candidate, mesh):
    native = candidate["result"]
    fixed = mesh(installed(candidate["config"]))
    fields = ("level", "feasible", "violations", "energy_j", "peak_t", "field_residual", "virial_residual")
    return dict(trial=candidate["id"], native={k: native[k] for k in fields},
                fixed={k: fixed[k] for k in fields})


def run(mode):
    name = f"current_trim_{mode}"
    packing = read(OUT / f"archives/packing_{mode}_utility.json")
    native = read(OUT / f"archives/utility_packing_{mode}.json")
    winner = packing["trials"][packing["round_winners"][-1]]
    seeds = [(f"packing_{mode}_utility", winner["id"], installed(winner["config"]))]
    for candidate in native["candidates"][:2]:
        seeds.append((f"utility_packing_{mode}", candidate["id"], installed(candidate["config"])))
    steps = [.24, .16, .10, .06, .035, .02]
    inputs = dict(algorithm="pattern_search_fixed_mesh", coupling=mode, steps=steps,
                  parents=[dict(study=n, trial=i) for n,i,c in seeds],
                  initial_fills=[.07,.085,.10,.13,.16], current_bisections=10)
    write_json(OUT / f"studies/{name}.json", inputs)
    server = Fluxlab()
    trials, rounds = [], []
    calls = 0
    try:
        server.call("list_materials")
        with mesh_reader() as mesh:
            parent = parent_check(native["candidates"][0], mesh)
            def measure(c):
                nonlocal calls
                calls += 1
                return mesh(c)

            def moves(center, stage, step):
                if stage == 0:
                    for n,i,c in seeds:
                        for fill in [c["fill"], *inputs["initial_fills"]]:
                            yield f"{n} trial {i} fill {fill:g}", dict(c, fill=fill)
                    return
                yield from neighbors(center, step)
                for direction in (-1,1):
                    factor = (1+step)**direction
                    yield "fill", dict(center, fill=min(.95,max(.05,center["fill"]*factor)))
                    # Holding conductor area roughly fixed couples fill and build.
                    yield "fill/build", dict(center, build=center["build"]/factor,
                                             fill=min(.95,max(.05,center["fill"]*factor)))
                for wall, dimension in product(("band","former"),("height","build")):
                    for direction in (-1,1):
                        factor=(1+step)**direction
                        yield f"{wall}/{dimension}", dict(center, **{wall:center[wall]*factor,
                                                            dimension:center[dimension]/factor})

            center = seeds[0][2]
            for stage, step in enumerate(steps):
                accepted = []
                for move, proposal in moves(center, stage, step):
                    row = dict(id=len(trials), round=stage+1, move=move)
                    trials.append(row)
                    measured = endpoint(proposal, None, measure, server)
                    if measured:
                        c, r = measured
                        row.update(config=c, wh_kg=r["wh_kg"], peak_t=r["peak_t"],
                                   energy_kwh=r["energy_kwh"], mass_kg=r["mass_kg"])
                        accepted.append(row)
                if not accepted:
                    raise ValueError(f"No verified candidate for {name} stage {stage+1}")
                best = max(accepted, key=lambda x:x["wh_kg"])
                center = best["config"]
                rounds.append(best["id"])
    finally:
        server.close()
    write_json(OUT / f"archives/{name}.json",
               dict(study=name, packing_parent_check=parent, mesh_evaluations=calls,
                    round_winners=rounds, trials=trials))
    print(name, [round(trials[i]["wh_kg"],5) for i in rounds], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("coupling", choices=("bonded","decoupled"))
    run(parser.parse_args().coupling)

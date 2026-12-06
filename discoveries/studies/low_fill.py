"""Follow the utility leaders with a joint low-fill, current and wall-thickness search."""
import argparse
import itertools
import random

from mesh import mesh_reader
from operating_point import endpoint
from scan import Fluxlab, OUT, write_json
from transfer import installed, read, rescale


def refine(mode):
    name = f"low_fill_{mode}"
    trim = read(OUT / f"archives/current_trim_{mode}.json")
    packing = read(OUT / f"archives/utility_packing_{mode}.json")
    winner = trim["trials"][trim["round_winners"][-1]]
    parents = [(f"current_trim_{mode}", winner["id"], winner["config"])]
    parents.extend((f"utility_packing_{mode}", row["id"], installed(row["config"]))
                   for row in packing["candidates"][:3])
    inputs = dict(coupling=mode, algorithm="seeded_fixed_mesh_pattern_search",
                  parents=[dict(study=n, trial=i) for n, i, _ in parents],
                  radius_m=10, relative_widths=[.25, .13, .065, .0325],
                  proposals_per_round=96, current_bisections=10, seed=70200 + int(mode == "bonded"))
    write_json(OUT / f"studies/{name}.json", inputs)
    rng = random.Random(inputs["seed"])
    # Preserve aspect ratios and field under the initial geometric scaling.
    centers = [rescale(c, inputs["radius_m"] / c["radius"]) for _, _, c in parents]
    trials, rounds = [], []
    calls = 0
    server = Fluxlab()
    try:
        server.call("list_materials")
        with mesh_reader() as mesh:
            def evaluate(c):
                nonlocal calls
                calls += 1
                return mesh(c)

            for stage, width in enumerate(inputs["relative_widths"]):
                leaders = []
                proposals = []
                for i in range(inputs["proposals_per_round"]):
                    c = centers[i % len(centers)].copy()
                    if i >= len(centers):
                        for key in ("height", "build", "fill", "band", "former"):
                            c[key] *= (1 + width) ** rng.uniform(-1, 1)
                        c["fill"] = max(.05, min(.16, c["fill"]))
                    proposals.append(c)
                for proposal in proposals:
                    result = endpoint(proposal, None, evaluate, server)
                    row = dict(id=len(trials), round=stage+1, proposed_config=proposal)
                    trials.append(row)
                    if result:
                        config, native = result
                        row.update(config=config, wh_kg=native["wh_kg"], peak_t=native["peak_t"],
                                   energy_kwh=native["energy_kwh"], mass_kg=native["mass_kg"])
                        leaders.append(row)
                if not leaders:
                    raise RuntimeError(f"No common-mesh candidate in {name} round {stage+1}")
                leaders.sort(key=lambda r:r["wh_kg"], reverse=True)
                rounds.append(leaders[0]["id"])
                # Identical operating points would waste independent draws in the next round.
                unique = {tuple(r["config"][k] for k in ("height","build","fill","band","former")):
                          r["config"] for r in leaders}
                centers = list(itertools.islice(unique.values(), 4))
    finally:
        server.close()
    write_json(OUT / f"archives/{name}.json",
               dict(study=name, mesh_evaluations=calls, round_winners=rounds, trials=trials))
    print(name, [round(trials[i]["wh_kg"], 5) for i in rounds], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("bonded", "decoupled"))
    refine(parser.parse_args().mode)

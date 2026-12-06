"""Prepare symmetry-preserving contour, active shield and near-zero-crushing refinements."""
from refine import bound, read
from scan import OUT, write_json


def prepare():
    contour = read(OUT / "studies/polish_contour_toroid.json")
    reflection_bounds = ("contour.a.0", "contour.c.0", "contour.a.2", "contour.c.2",
                         "contour.alpha.0", "current")
    contour["bounds"] = [item for item in contour["bounds"] if item["key"] in reflection_bounds]
    contour.update(budget=240, seed=64004, top_k=8)
    write_json(OUT / "studies/contour_symmetric.json", contour)

    force_seed = read(OUT / "archives/force.json")["candidates"]
    force = max((c for c in force_seed if 0 <= c["result"]["crushing_ratio"] <= .05),
                key=lambda c: c["result"]["wh_kg"], default=None)
    if force is None:
        raise RuntimeError("The archived helical search has no force-balanced starting point")
    c = force["config"]
    forces = dict(config=c, algorithm="cmaes", goal="force_balanced", auto_size=True,
                  seed=67002, population=24, budget=1200, top_k=16,
                  bounds=[bound("current", c["current"] * .55, c["current"] * 2.2),
                          bound("radius", c["radius"] * .65, c["radius"] * 1.45),
                          bound("major_radius", c["major_radius"] * .65, c["major_radius"] * 1.5),
                          bound("height", c["height"] * .5, c["height"] * 2),
                          bound("build", c["build"] * .55, c["build"] * 2.3)])
    write_json(OUT / "studies/helical_balance.json", forces)

    shields = read(OUT / "archives/shield.json")["candidates"]
    candidate = max((c for c in shields if c["result"]["stray_mt"] <= .1),
                    key=lambda c: c["result"]["wh_kg"])
    c = candidate["config"]
    c["limits"]["stray_mt"] = .1
    bounds = []
    for i, pose in enumerate(c["poses"]):
        for key in ("current", "radius", "height", "build"):
            value = pose[key] if pose[key] is not None else c[key]
            bounds.append(bound(f"pose.{i}.{key}", .65 * value, 1.5 * value))
    write_json(OUT / "studies/shield_trim.json",
               dict(config=c, bounds=bounds, algorithm="cmaes", goal="wh_kg", auto_size=True,
                    population=24, budget=1200, seed=67001, top_k=16))


if __name__ == "__main__":
    prepare()

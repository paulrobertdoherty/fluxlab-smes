"""Test higher fields on a slender radial build with several axial aspect ratios."""
import argparse
import itertools
from scan import Fluxlab, OUT, verified, write_json


def winding(base, materials, point, high_field):
    coupling, radius, build, height, drive, (grade, temp) = point
    pose = dict(x=0, y=0, z=0, tilt=0, azimuth=0, reverse=False)
    return dict(base, family="freeform", count=1, poses=[pose], coupling=coupling,
                radius=radius, height=height * radius, build=build * radius, turns=1000,
                current=drive * radius / 1000, sc=dict(materials[grade], temperature=temp),
                reinforcement=materials["carbon"], support=materials["titanium" if high_field else "carbon"],
                limits=dict(base["limits"], probe_radius=35, diameter=40))


def run(high_field=False):
    server = Fluxlab()
    rows = []
    best = {}
    try:
        db = server.call("list_materials")
        base = db["default_config"]
        mat = {v["id"]: {k: x for k, x in v.items() if k != "specificTensileJPerKg"}
               for v in db["structures"] + db["superconductors"]}
        conductors = [("nbti", 4.2), ("nb3sn", 4.2), ("rebco", 15), ("mgb2", 20)]
        if high_field:
            cases = itertools.product(
                ("bonded", "decoupled"), (1., 3.), (.10, .25, .50), (.5, 1., 2.),
                (3e6, 5e6, 7e6, 9e6, 11e6, 12e6, 14e6), conductors)
        else:
            cases = itertools.product(
                ("bonded", "decoupled"), (.5, 2., 5.), (.04, .10), (.40, .85),
                (2.5e6, 4e6, 6e6, 8.5e6), conductors)
        while group := list(itertools.islice(cases, 24)):
            configs = [winding(base, mat, point, high_field) for point in group]
            output = server.call("evaluate_batch", configs=configs, auto_size=True)["results"]
            for point, data in zip(group, output, strict=True):
                r = data.get("result", {})
                index = len(rows)
                row = dict(id=index, conditions=point, verified=verified(r),
                           violations=r.get("violations"), error=data.get("error"),
                           diagnostics=r.get("diagnostics"))
                rows.append(row)
                if not row["verified"]:
                    continue
                row.update({k:r[k] for k in ("wh_kg","mass_kg","energy_kwh","peak_t",
                                              "virial_residual","field_residual","crushing_ratio")})
                classes = [("overall", True), ("1000kg", r["mass_kg"] <= 1000),
                           ("500kg", r["mass_kg"] <= 500), ("above8t", r["peak_t"] > 8)]
                if high_field and point[-1][0] == "nb3sn":
                    classes.append(("nb3sn_above8t", r["peak_t"] > 8))
                for label, eligible in classes:
                    key=f"{point[0]}_{label}"
                    if eligible and (key not in best or row["wh_kg"] > best[key][0]["wh_kg"]):
                        best[key]=row,data["config"]
        tag = "high_field" if high_field else "field"
        output = "high_field_scan.json" if high_field else "field_scan.json"
        write_json(OUT / "archives" / output, rows)
        for key, (row,c) in best.items():
            assert verified(server.call("evaluate_config", config=c)["result"])
            write_json(OUT/f"seeds/{tag}_{key}.json", c)
        write_json(OUT/f"studies/{tag}_selections.json", {k:v[0]["id"] for k,v in best.items()})
    finally:
        server.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--high-field", action="store_true",
                        help="Extend to broader builds and 14 MA-turn/m")
    run(parser.parse_args().high_field)

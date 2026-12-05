"""Test higher fields on a slender radial build with several axial aspect ratios."""
import itertools
from scan import Fluxlab, OUT, verified, write_json


def run():
    server = Fluxlab()
    rows = []
    best = {}
    try:
        db = server.call("list_materials")
        base = db["default_config"]
        mat = {v["id"]: {k: x for k, x in v.items() if k != "specificTensileJPerKg"}
               for v in db["structures"] + db["superconductors"]}
        cases = itertools.product(["bonded", "decoupled"], [.5, 2., 5.], [.04, .10],
                                  [.40, .85], [2.5e6, 4e6, 6e6, 8.5e6],
                                  [("nbti", 4.2), ("nb3sn", 4.2), ("rebco", 15), ("mgb2", 20)])
        while group := list(itertools.islice(cases, 24)):
            configs = [dict(base, family="freeform", count=1, poses=[dict(x=0,y=0,z=0,
                            tilt=0,azimuth=0,reverse=False)], coupling=coupling, radius=radius,
                            height=h*radius, build=b*radius, turns=1000,
                            current=amp*radius/1000, sc=dict(mat[sc],temperature=temp),
                            reinforcement=mat["carbon"], support=mat["carbon"],
                            limits=dict(base["limits"],probe_radius=35,diameter=40))
                       for coupling,radius,b,h,amp,(sc,temp) in group]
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
                for label, eligible in [("overall",True), ("1000kg",r["mass_kg"]<=1000),
                                        ("500kg",r["mass_kg"]<=500), ("above8t",r["peak_t"]>8)]:
                    key=f"{point[0]}_{label}"
                    if eligible and (key not in best or row["wh_kg"] > best[key][0]["wh_kg"]):
                        best[key]=row,data["config"]
        write_json(OUT/"archives/field_scan.json", rows)
        for key, (row,c) in best.items():
            assert verified(server.call("evaluate_config", config=c)["result"])
            write_json(OUT/f"seeds/field_{key}.json", c)
        write_json(OUT/"studies/field_selections.json", {k:v[0]["id"] for k,v in best.items()})
    finally:
        server.close()


if __name__ == "__main__":
    run()

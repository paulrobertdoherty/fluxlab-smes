"""Continue after failed inequalities only to record the pilot sensitivity."""

from certificate import exact, V
from wheel_magnetic import magnetic, winding
from wheel_fields import GRIDS
from common import HERE, table


def run():
    q = exact(HERE / "wheel_pilot.json")
    rows = []
    for k in GRIDS:
        v = magnetic(q["packs_um"], q["drives_At"], k)
        w = winding(q, v)
        margin = 1 - V(".85") * w["needed"] / q["fill"]
        row = dict(
            k=k,
            energy_Wh=(v["energy"] / 3600).display(7)[0],
            installed_fill=str(q["fill"]),
            needed_fill_upper=w["needed"].display(10)[1],
            margin_lower=margin.display(10)[0],
            margin_upper=margin.display(10)[1],
            margin_pass=margin.lo >= V(".15").hi,
        )
        rows.append(row)
        print(row, flush=True)
    table(HERE / "wheel_pilot_rejections.csv", rows)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    run()

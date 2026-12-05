"""Reproduce the material scan using the bundled Fluxlab MCP server over stdio."""
import itertools
import json
import math
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "discoveries"
BIN = ROOT / "bin/fluxlab-linux-x86_64"


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


class Fluxlab:
    def __init__(self):
        self.proc = subprocess.Popen([BIN, "mcp"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, text=True)
        self.seq = 0
        self.rpc("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                "clientInfo": {"name": "discovery", "version": "1"}})
        self.send({"method": "notifications/initialized"})

    def send(self, frame):
        print(json.dumps({"jsonrpc": "2.0", **frame}), file=self.proc.stdin, flush=True)

    def rpc(self, method, params):
        self.seq += 1
        self.send({"id": self.seq, "method": method, "params": params})
        reply = json.loads(self.proc.stdout.readline())
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply["result"]

    def call(self, name, **args):
        reply = self.rpc("tools/call", {"name": name, "arguments": args})
        if reply["isError"]:
            raise RuntimeError(reply["content"])
        return reply["structuredContent"]

    def close(self):
        self.proc.stdin.close()
        if self.proc.wait():
            raise RuntimeError("MCP process failed")


def verified(r):
    return (r.get("feasible") is True and r.get("mechanical_supported") is True
            and r.get("violations") == [] and 0 <= r.get("violation_score", math.inf) <= 1e-12
            and r.get("field_energy_j", 0) is not None and r["field_energy_j"] > 0
            and all(isinstance(r.get(key), (int, float)) and math.isfinite(r[key])
                    and 0 <= r[key] <= limit
                    for key, limit in [("virial_residual", .12), ("field_residual", .10)]))


def scan():
    server = Fluxlab()
    try:
        catalog = server.call("list_materials")
        base = catalog["default_config"]
        mats = {m["id"]: {k: v for k, v in m.items() if k != "specificTensileJPerKg"}
                for m in catalog["structures"] + catalog["superconductors"]}
        points = itertools.product([.2, .5, 1.5, 5.], ["bonded", "decoupled"],
                                   [("nbti", 4.2), ("nb3sn", 4.2), ("mgb2", 20),
                                    ("rebco", 15), ("rebco", 20)],
                                   ["carbon", "aramid", "uhmwpe", "titanium", "steel", "stainless"],
                                   [.7e6, 1.8e6, 3.65e6, 5e6])
        rows, best = [], {}
        while batch := list(itertools.islice(points, 24)):
            configs = []
            for radius, coupling, (sc, temp), band, loading in batch:
                configs.append(dict(base, family="single", count=1, radius=radius,
                                    height=.25*radius, build=.12*radius, major_radius=2.25*radius,
                                    turns=1000, current=loading*radius/1000, coupling=coupling,
                                    sc=dict(mats[sc], temperature=temp), reinforcement=mats[band],
                                    support=mats["titanium"], limits=dict(base["limits"],
                                    probe_radius=max(3., 3.*radius))))
            output = server.call("evaluate_batch", configs=configs, auto_size=True)["results"]
            for point, evaluation in zip(batch, output, strict=True):
                radius, coupling, (sc, temp), band, loading = point
                row = dict(id=len(rows), radius=radius, coupling=coupling, sc=sc,
                           temperature=temp, reinforcement=band, ampere_turns_per_m=loading)
                rows.append(row)
                if "error" in evaluation:
                    row.update(verified=False, error=evaluation["error"])
                    continue
                r = evaluation["result"]
                row.update(verified=verified(r), violations=r["violations"],
                           diagnostics=r["diagnostics"])
                if not row["verified"]:
                    continue
                row.update({k: r[k] for k in ("wh_kg", "mass_kg", "peak_t", "energy_kwh",
                           "structural_wh_kg", "crushing_ratio", "virial_residual", "field_residual")})
                for group, eligible in [("overall", True), ("1000kg", r["mass_kg"] <= 1000),
                                        ("500kg", r["mass_kg"] <= 500), ("above8t", r["peak_t"] > 8)]:
                    key = f"{coupling}_{group}"
                    if eligible and (key not in best or r["wh_kg"] > best[key][0]["wh_kg"]):
                        best[key] = row, evaluation["config"]
            print(f"Material scan {len(rows)}/960", flush=True)
        write_json(OUT / "archives/material_scan.json", rows)
        for key, (row, config) in best.items():
            evaluated = server.call("evaluate_config", config=config, auto_size=False)["result"]
            assert verified(evaluated) and math.isclose(evaluated["wh_kg"], row["wh_kg"], rel_tol=1e-10)
            write_json(OUT / f"seeds/scan_{key}.json", config)
        write_json(OUT / "studies/scan_selections.json", {k: row["id"] for k, (row, _) in best.items()})
    finally:
        server.close()


if __name__ == "__main__":
    scan()

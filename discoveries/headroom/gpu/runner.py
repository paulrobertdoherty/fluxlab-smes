"""Persistent JSON workers shared by the parity checks and the winding campaign."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]
STUDIES = ROOT / "discoveries/headroom"
WORKERS = {name: ROOT / "target/gpu" / name for name in ("host", "cuda")}
WORKERS["cpu"] = ROOT / "target/support/study"
TARGET_KWH = 36674.233


def backend_id(backend):
    return hashlib.sha256(WORKERS[backend].read_bytes()).hexdigest()


class Runner:
    """One process per backend. Unexpected termination is a fatal compute error."""

    def __init__(self, backend):
        self.backend = backend
        self.path = WORKERS[backend]

    def __enter__(self):
        if not self.path.is_file():
            raise FileNotFoundError(f"Build {self.path} with gpu/build.py first")
        if self.backend == "cpu":
            self.info = {"device": "FluxLab independent-support CPU reference",
                         "precision": "FP32 screen, FP64 full"}
        else:
            probe = subprocess.run([self.path, "--info"], capture_output=True, text=True, timeout=60)
            if probe.returncode:
                raise RuntimeError(f"{self.backend} probe failed: {probe.stderr.strip()}")
            self.info = json.loads(probe.stdout)
        # Parallelism is across independent trusses. Avoid nested BLAS pools
        # claiming the full CPU allocation in every worker.
        env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
        self.process = subprocess.Popen([self.path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env)
        return self

    def run(self, request):
        if request.get("mode") not in ("screen", "clp") or "loads" in request:
            raise ValueError("Only freshly computed screen and CLP requests are supported")
        data = json.dumps(request, allow_nan=False, separators=(",", ":")).encode() + b"\n"
        try:
            self.process.stdin.write(data)
            self.process.stdin.flush()
            line = self.process.stdout.readline()
        except BrokenPipeError as error:
            raise RuntimeError(f"{self.backend} worker terminated") from error
        if not line:
            raise RuntimeError(f"{self.backend} worker exited with code {self.process.wait()}")
        result = json.loads(line)
        if not isinstance(result, dict):
            raise ValueError("Malformed worker output")
        return result

    def __exit__(self, exc_type, exc_value, traceback):
        # EOF normally stops the worker. Kill on a client exception so a
        # large in-flight JSON response cannot leave it blocked in write().
        if exc_type is not None:
            self.process.kill()
        self.process.stdin.close()
        self.process.stdout.close()
        status = self.process.wait()
        if status and exc_type is None:
            raise RuntimeError(f"{self.backend} worker exited with code {status}")


def evaluate(q, r):
    """Recheck the full-study limits. All ratios are fractions, mass is kg."""
    c = q["config"]
    if q["mode"] != "clp" or not q.get("integrate") or "loads" in q:
        raise ValueError("Ranking needs an integrated full study")
    if r["model"] != "truss_membrane_lp" or r["level"] != q["level"]:
        raise ValueError("Unexpected truss model or mesh")
    packs, loads = r["packs"], r["loads"]
    if len(packs) != c["count"] or len(loads) != c["count"]:
        raise ValueError("Unexpected pack count")
    if any(p[k] != c[k] for p in packs for k in ("current", "turns", "build", "height")):
        raise ValueError("Pack disagrees with winding request")
    stations = c["count"] * q["counts"][0]
    if sum(p["kind"] == "winding beam" for p in r["structures"]) != stations:
        raise ValueError("Unexpected support count")
    # Decoupled strain is bend strain plus local bearing pressure / E_transverse.
    bearing = max((load["strain"] - c["strand_thickness"] /
                   (2 * pack["bend_radius"] - math.hypot(pack["build"], pack["height"])))
                  * c["sc"]["transverseYoung"] / 1e6 for load, pack in zip(loads, packs))
    equilibrium = r["diagnostics"]["equilibrium_residual"]
    buckling = max(load["buckling_utilization"] for load in loads)
    strength = max(max(load["compression_utilization"], load["utilization"]) for load in loads)
    mass, energy = r["mass_kg"], r["energy_kwh"]
    if not (energy > 0 and mass > 0 and math.isclose(mass, sum(r["mass"].values()))
            and math.isclose(energy * 3.6e6, r["energy_j"])
            and math.isclose(1000 * energy / mass, r["wh_kg"])):
        raise ValueError("Inconsistent mass or specific energy")
    compression = -r["compression_virial_j"] / r["energy_j"]
    metrics = dict(energy_kwh=energy, mass_kg=mass, wh_kg=r["wh_kg"], compression_over_energy=compression,
                   diameter_m=r["diameter"], current_margin=r["current_margin"], bearing_mpa=bearing,
                   equilibrium_residual=equilibrium, buckling_utilization=buckling, strength_utilization=strength,
                   field_residual=r["field_residual"], virial_residual=r["virial_residual"],
                   peak_t=r["peak_t"], stray_mt_35m=r["stray_mt"], struts_kg=r["mass"]["supports"])
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in metrics.values()):
        raise ValueError("Nonfinite or missing full evaluation")
    checks = {
        "solver": r["feasible"] and r["mechanical_supported"] and not r["violations"],
        "catalog": c["sc"]["id"] == "nb3sn" and c["sc"]["temperature"] == 4.2
                   and c["support"]["id"] == "titanium" and c["reinforcement"]["id"] == "carbon"
                   and c["safety"] >= 1.5 and c["concentration"] >= 1.25
                   and c["connection"] == "series" and c["coupling"] == "decoupled"
                   and c["turns"] == 1000 and c["limits"]["probe_radius"] == 35,
        "energy": abs(energy / TARGET_KWH - 1) <= .0002,
        "diameter": 0 < r["diameter"] <= 40,
        "margin": .15 <= r["current_margin"] <= 1,
        "bearing": 0 <= bearing <= 100,
        "equilibrium": 0 <= equilibrium <= 1e-6,
        "buckling": 0 <= buckling <= 1 + 1e-10,
        "strength": 0 <= strength <= 1 + 1e-10,
        "field": r["field_energy_j"] > 0 and 0 <= r["field_residual"] <= .10,
        "virial": 0 <= r["virial_residual"] <= .12 and compression >= 0,
    }
    return dict(metrics, study_pass=all(checks.values()), violations=r["violations"],
                failed_checks=[k for k, passed in checks.items() if not passed])

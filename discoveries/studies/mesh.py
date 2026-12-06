"""Use the public solver at a common resolution when screening finalists."""
import json
import subprocess
from contextlib import contextmanager

from scan import ROOT, verified


@contextmanager
def mesh_reader():
    executable = ROOT / "target/release/examples/campaign_mesh"
    if not executable.is_file():
        raise RuntimeError("Build the reader with cargo build --locked --release --example campaign_mesh")
    with subprocess.Popen([executable], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
        def evaluate(config):
            print(json.dumps(config), file=proc.stdin, flush=True)
            output = proc.stdout.readline()
            if not output:
                raise RuntimeError("The level-7 evaluator stopped without returning a result")
            return json.loads(output)
        try:
            yield evaluate
        finally:
            proc.stdin.close()


def mesh_seven(evaluate, config, native):
    return native if native["level"] == 7 else evaluate(config)


def passes_refinement(native, refined):
    # Match the energy and peak-field convergence checks in verify_after_screen.
    return verified(refined) and all(
        abs(refined[key] / native[key] - 1) <= 0.08 for key in ("energy_j", "peak_t")
    )

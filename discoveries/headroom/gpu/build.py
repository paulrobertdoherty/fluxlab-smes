"""Compile the stock study and out-of-tree FP64 workers. Run from the repo checkout."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SUPPORT = HERE.parent / "independent_supports"
OUT = ROOT / "target/gpu"
DEPS = ROOT / "target/release/deps"


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r}. Review the study adapter.")
    return source.replace(old, new)


def pinned(path, sha):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"{path} changed. Review the formulas and batching order before rebuilding.")
    return data.decode()


def generate():
    # Use the original geometry, truss and reporting code. The source checks
    # guard the two-pass quadrature point ordering and the native formulas.
    em = pinned(ROOT / "src/em.rs", "e387836802f065be0011b14ffabdb1853a90f546da79235c2d3aedbf90303498")
    em = once(em, "    direction: V3,\n    length: f64,",
              "    pub(crate) direction: V3,\n    pub(crate) length: f64,")
    start = em.index("fn tube_field_energy(")
    setup = em[start:em.index("            let pdf = frames", start)]
    setup = once(setup, "    let mut sum = 0.;", "    let mut points = Vec::new();")
    (OUT / "em.rs").write_text(em[:start] + setup + """
            points.push([x[0], x[1], x[2], 0.]);
        }
    }
    crate::bridge::integrate(mesh, &frames, &points)
}
""")

    src = pinned(ROOT / "src/solver.rs", "09bcc00465306708ea1f5d927956b912095ed71693b0a695a98f77be02afb90e")
    # The study uses evaluate_with exclusively. Keep this routine's checks
    # including independent field integration and the small CPU stray probe.
    src = src[:src.index("pub fn evaluate(")] + src[src.index("pub fn evaluate_with("):
                                                     src.index("#[derive(Serialize)]\npub struct FieldMap")]
    src = once(src, "BandFormer, BodyLoad", "BodyLoad")
    src = once(src, "mass_budget, Loads, Mass", "Loads, Mass")
    src = once(src, "let matrix = mesh.matrix(&packs);",
               'let matrix = crate::bridge::timed("matrix", || crate::bridge::matrix(&mesh, packs.len()));')
    src = once(src, "let mut endpoint_forces =", "let mut batch = crate::bridge::loads(mesh);\n    let mut endpoint_forces =")
    src = once(src, "for (&x, &w) in crate::em::GX.iter().zip(&crate::em::GW)", "for x in crate::em::GX")
    start = src.index("                let field =\n                    mesh.field_with_core")
    end = src.index("                endpoint_forces[i]", start)
    src = src[:start] + '                let f = batch.next().expect("missing Lorentz force");\n' + src[end:]
    src = once(src, "mesh.field_at(seg.mid)", 'batch.next().expect("missing midpoint field")')
    src = once(src, "    (loads, samples, body_loads, major_radial_force_n)",
               "    assert!(batch.next().is_none());\n    (loads, samples, body_loads, major_radial_force_n)")
    for key, call in (("loads", "load_case(c, &packs, &mesh, level)"),
                      ("truss", "structural_model.solve(c, &packs, &body_loads, &mut loads)"),
                      ("field_energy", "field_energy(&mesh, &packs)")):
        src = once(src, call, f'crate::bridge::timed("{key}", || {call})')
    (OUT / "solver.rs").write_text(src)

    driver = (SUPPORT / "study.rs").read_text()
    driver = once(driver, "use fluxlab::solver::", "use solver::")
    driver = once(driver, "use fluxlab::{em, mechanics, model};",
                  "use fluxlab::{mechanics, model};\nmod em;\nmod bridge;")
    driver = driver.replace("../../../target/support/", "../support/")
    driver = once(driver, '#[path = "../support/solver.rs"]\n', "")
    driver = driver[:driver.index('extern "C"')] + driver[driver.index("// Approximate magnetic loads"):]
    driver = once(driver, "unsafe { fields(seg.len() as i32, geo.as_ptr(), seg[0].core, b.as_mut_ptr()) }",
                  "bridge::screen(&geo, seg[0].core, &mut b)")
    driver = once(driver, "    let mut output =", """
    if std::env::args().nth(1).as_deref() == Some("--info") {
        println!("{}", json!({"device": bridge::info(), "precision": "fp64"}));
        return Ok(());
    }
    let mut output =""")
    driver = once(driver, "let r = run(request?)", "let mut r = run(request?)")
    driver = once(driver, "        serde_json::to_writer", """
        r["_timing_s"] = bridge::take_times();
        serde_json::to_writer""")
    (OUT / "study.rs").write_text(driver)
    shutil.copyfile(HERE / "bridge.rs", OUT / "bridge.rs")


def compile_backend(kind, arch):
    obj = OUT / f"{kind}.o"
    native = ["-std=c++17", "-O3", "-c", HERE / "kernels.cu", "-o", obj]
    link = []
    if kind == "host":
        command = ["g++", "-x", "c++", "-ffp-contract=off", "-fno-math-errno"]
    else:
        nvcc = shutil.which("nvcc")
        if not nvcc:
            raise RuntimeError("CUDA build needs nvcc on PATH")
        command = [nvcc, "--fmad=false", f"-arch=sm_{arch}"]
        cuda = Path(nvcc).resolve().parents[1]
        libs = next((d for d in (cuda / "lib64", cuda / "lib", cuda / "targets/x86_64-linux/lib")
                     if (d / "libcudart_static.a").exists()), None)
        if not libs:
            raise RuntimeError("Missing CUDA static runtime next to nvcc")
        link = ["-L", f"native={libs}", "-l", "static=cudart_static", "-l", "dl", "-l", "rt", "-l", "pthread"]
    subprocess.run(command + native, check=True)
    rust = ["rustc", "--edition=2021", "-O", "-A", "dead_code", OUT / "study.rs",
            "-L", f"dependency={DEPS}", "--extern", f"fluxlab={DEPS}/libfluxlab.rlib"]
    for lib in ("serde", "serde_json"):
        files = list(DEPS.glob(f"lib{lib}-*.rlib"))
        if len(files) != 1:
            raise RuntimeError(f"Expected one {lib} artifact. Build in a fresh Cargo target directory.")
        rust += ["--extern", f"{lib}={files[0]}"]
    subprocess.run(rust + ["-C", f"link-arg={obj}", "-C", "link-arg=-l:libClp.so.1",
                           "-l", "stdc++", *link, "-o", OUT / kind], check=True)
    print(f"Built {OUT / kind}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true", help="also compile the CUDA worker")
    parser.add_argument("--arch", type=int, default=90, help="CUDA SM number (90 for H100)")
    parser.add_argument("--portable", action="store_true", help="avoid CPU-specific instructions in the CPU reference")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    subprocess.run(["cargo", "build", "--release", "--locked", "--lib", "--jobs", "1"],
                   cwd=ROOT, check=True)
    reference = SUPPORT / "build.py"
    if args.portable:
        # A container may run on a host with a different CPU than its builder.
        program = once(reference.read_text(), 'here = Path(__file__).resolve().parent',
                       f'here = Path({str(SUPPORT)!r})')
        program = once(once(program, '"-march=native", ', ''), '"-C", "target-cpu=native",', '')
        reference = OUT / "portable.py"
        reference.write_text(program)
    subprocess.run([sys.executable, "-B", reference], check=True)
    generate()
    compile_backend("host", args.arch)
    if args.cuda:
        compile_backend("cuda", args.arch)


if __name__ == "__main__":
    main()

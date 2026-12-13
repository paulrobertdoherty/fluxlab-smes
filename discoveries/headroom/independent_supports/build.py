"""Build a study-only truss model from the checked-out FluxLab sources."""
from pathlib import Path
import subprocess

here = Path(__file__).resolve().parent
root = here.parents[2]
work = root / "target/support"
work.mkdir(parents=True, exist_ok=True)
deps = root / "target/release/deps"


def section(file, start, end):
    text = (root / 'src' / file).read_text()
    i = text.index(start)
    return text[i:text.index(end, i)]


def replace(old, new, occurrences=1):
    global source
    if source.count(old) != occurrences:
        raise RuntimeError(f"Unexpected FluxLab truss source near {old}")
    source = source.replace(old, new)


# Only vary the mechanical station count. Geometry, EM sampling, and all
# physical sizing and failure checks for the full solves stay unchanged.
source = (root / "src/truss.rs").read_text().split("#[cfg(test)]")[0]
replace('pub struct TrussMembraneModel;', '''
pub struct TrussMembraneModel {
    pub stations: usize,  // per bundle
    pub mode: crate::Mode,
}
''')
replace('12 * (p.path.len() / 128)', 'self.stations', 2)
replace('.map(|p| self.stations)', '.map(|_| self.stations)')
replace('let solution = solve_lp(&bars, &f);', '''
let solution = match self.mode {
    crate::Mode::Native => solve_lp(&bars, &f),
    crate::Mode::Clp => sparse_lp(&bars, &f),
    crate::Mode::Screen => Ok(Vec::new()),
};''')
# The screen only prices the local attachments and winding beams. It never
# claims feasibility, even if the candidate passes the local pressure check.
replace('for i in 0..nodes.len() {', 'if self.mode != crate::Mode::Screen {\nfor i in 0..nodes.len() {')
replace('let tensile = (c.reinforcement.tensile', '} else { pairs.clear(); }\nlet tensile = (c.reinforcement.tensile')
(work / "truss.rs").write_text(source + (here / "lp.rs").read_text())
(work / "shapes.rs").write_text("use crate::model::*;\n" +
    section("shapes.rs", "pub(crate) fn segment_distance", "fn check_clearance"))
(work / "solver.rs").write_text(section("solver.rs", "pub(crate) fn note", "fn load_case"))
subprocess.run(["g++", "-c", "-O3", "-march=native", "-ffast-math", "-fopenmp-simd",
                here / "fields.cpp", "-o", work / "fields.o"], check=True)
subprocess.run(["rustc", "--edition=2021", "-O", "-C", "target-cpu=native",
                here / "study.rs", "-L", f"dependency={deps}",
                "--extern", f"fluxlab={deps}/libfluxlab.rlib",
                "--extern", f"serde_json={sorted(deps.glob('libserde_json-*.rlib'))[0]}",
                "-C", f"link-arg={work}/fields.o", "-C", "link-arg=-l:libClp.so.1",
                "-l", "stdc++", "-o", work / "study"], check=True)

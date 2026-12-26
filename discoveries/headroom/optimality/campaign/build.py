"""Build the study-only driver. Fail on unexpected source changes."""
from pathlib import Path
import subprocess
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / 'target/optimality'
OLD = HERE.parents[1] / 'independent_supports'


def change(s, old, new, count=1):
    if s.count(old) != count:
        raise ValueError(f'Unexpected source near {old!r}')
    return s.replace(old, new)


def build():
    OUT.mkdir(exist_ok=True, parents=True)
    r = subprocess.run(['cargo', 'build', '--locked', '--release', '--lib', '--jobs', '1',
                        '--message-format=json'], cwd=ROOT, capture_output=True, check=True)
    libs = {o['target']['name']: next(x for x in o['filenames'] if x.endswith('.rlib'))
            for o in map(json.loads, r.stdout.splitlines()) if o['reason'] == 'compiler-artifact'
            and o['target']['name'] in ('serde', 'serde_json')}
    src = ROOT / 'src'
    for module in ('model', 'mechanics', 'em', 'shapes', 'solver', 'truss'):
        s = (src / (module + '.rs')).read_text().split('#[cfg(test)]')[0]
        if module == 'model':
            s = change(s, '../data/materials.json', '../../data/materials.json')
        if module == 'shapes':
            # Increase path AND EM quadrature density together for long Cartesian loops.
            s = change(s, 'let n = 128 * pitch;', 'let n = 128 * pitch * crate::path_factor();')
        if module == 'em':
            s = change(s, '(16 + level * 4) * (p.path.len() / 128)',
                       'crate::SECTIONS.get().unwrap_or((16 + level * 4) * (p.path.len() / 128))')
        if module == 'solver':
            s = change(s, '&crate::truss::TrussMembraneModel)', '&crate::truss::TrussMembraneModel::default())')
            s = change(s, 'fn load_case(', 'pub fn load_case(')
        if module == 'truss':
            s = change(s, 'pub struct TrussMembraneModel;', '''
#[derive(Default)]
pub struct TrussMembraneModel {
    pub stations: usize,  // zero selects stock
    pub screen: bool,
}
impl TrussMembraneModel {
    fn count(&self, p:&Pack)->usize {
        if self.stations==0 {12 * (p.path.len()/128)} else {self.stations}
    }
}''')
            s = change(s, '12 * (p.path.len() / 128)', 'self.count(p)', 2)
            s = change(s, 'for i in 0..nodes.len() {', 'if !self.screen {\nfor i in 0..nodes.len() {')
            s = change(s, 'let tensile = (c.reinforcement.tensile', '''} else { pairs.clear(); }
        let tensile = (c.reinforcement.tensile''')
            s = change(s, 'let solution = solve_lp(&bars, &f);', '''
        let solution = if self.screen { Ok(vec![]) } else if self.stations == 0 {
            solve_lp(&bars, &f)
        } else if nodes.len() != 4 + packs.len() * self.stations {
            Err("CLP needs all four free core nodes".into())
        } else { sparse_lp(&bars, &f) };''')
            s = change(s, 'let mut residual = f.clone();', """
        if self.screen {
            crate::PROJECTED.set(crate::projection_cost(&nodes, &f));
        }
        let mut residual = f.clone();""")
            s += change((OLD / 'lp.rs').read_text(), 'Clp_setMaximumIterations(model, 25000);',
                        'Clp_setMaximumIterations(model, crate::LP_STEPS.get());')
        (OUT / f'{module}.rs').write_text(s)
    (OUT / 'ring.rs').write_text((HERE / 'ring.rs').read_text())
    # Reuse the existing approximate two-point screen. Full solves use only Rust EM.
    screen = (OLD / 'study.rs').read_text()
    screen = screen[screen.index('extern "C"'):screen.index('fn run(')]
    screen = change(screen, 'mode: Mode::Screen,', 'screen: true,')
    screen = change(screen, '36674.23338092743', '36674.233')
    screen = change(screen, '"pack":pack', '"pack":pack,"projected":crate::PROJECTED.get()')
    (OUT / 'main.rs').write_text((HERE / 'driver.rs').read_text() +
                                 (HERE / 'projection.rs').read_text() + screen)
    subprocess.run(['g++', '-c', '-O3', '-march=native', '-ffast-math', '-fopenmp-simd',
                    OLD / 'fields.cpp', '-o', OUT / 'fields.o'], check=True)
    flags = [x for k, v in libs.items() for x in ['--extern', f'{k}={v}']]
    subprocess.run(['rustc', '--edition=2021', '-O', '-C', 'target-cpu=native', OUT / 'main.rs',
                    '-L', f'dependency={ROOT}/target/release/deps', *flags,
                    '-C', f'link-arg={OUT}/fields.o', '-C', 'link-arg=-l:libClp.so.1',
                    '-l', 'stdc++', '-o', OUT / 'o1'], check=True)


if __name__ == '__main__':
    build()

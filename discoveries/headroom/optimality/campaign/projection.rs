// For ranking approximate field screens only, see work_bound.py for exact accounting.
fn cut_cost(mut pairs: Vec<(f64, f64)>, radial: bool) -> f64 {
    pairs.sort_by(|a, b| a.0.total_cmp(&b.0));
    let (mut work, mut tail, mut hi) = (0., 0.0_f64, pairs.last().unwrap().0);
    if radial {
        pairs.insert(0, (0., 0.));
    }
    for (x, f) in pairs.into_iter().rev() {
        work += (hi - x) * (tail.max(0.) * 1570. / 1.312e9 + (-tail).max(0.) * 4420. / 552e6);
        tail += f;
        hi = x;
    }
    work
}

fn projection_cost(points: &[V3], loads: &[V3]) -> f64 {
    let outer = points
        .iter()
        .zip(loads)
        .map(|(x, f)| {
            let r = x[0].hypot(x[1]);
            (r, (x[0] * f[0] + x[1] * f[1]) / r.max(1e-30))
        })
        .collect();
    let axial = points
        .iter()
        .zip(loads)
        .map(|(x, f)| (x[2], f[2]))
        .collect();
    cut_cost(outer, true) + cut_cost(axial, false)
}

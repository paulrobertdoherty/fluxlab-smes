//! Spatial mutation, bounded repair and NSGA-II environmental selection.
use crate::{
    model::*,
    optimizer::{Random, Scored, Search},
};
fn locked(s: &Search, k: &str) -> bool {
    s.bounds.iter().any(|b| b.key == k)
}
fn local(s: &Search, i: usize, k: &str) -> bool {
    locked(s, &format!("pose.{i}.{k}"))
}
pub(crate) fn offspring(
    s: &Search,
    base: &Config,
    mate: Option<&Config>,
    rng: &mut Random,
    id: usize,
    refine: bool,
) -> Config {
    let mut c = base.clone();
    if !crate::shapes::is_spatial(&c.family)
        && !matches!(c.family.as_str(), "freeform" | "toroidal" | "helical")
        && !locked(s, "family")
    {
        if let Ok(f) = to_freeform(&c) {
            c = f
        }
    }
    if id > 0 && crate::shapes::is_spatial(&c.family) && rng.next() < 0.75 {
        let k = rng.index(4);
        let step = (rng.next() - 0.5) * c.radius * if refine { 0.03 } else { 0.3 } / (k + 1) as f64;
        if c.family == "curve_3d" {
            if c.curves.is_empty() {
                c.curves = vec![crate::shapes::SpaceCurve::circle(c.radius); c.count];
            }
            let n = rng.index(c.curves.len());
            let d = rng.index(3);
            let op = if refine { 0 } else { rng.index(12) };
            if op == 1 && !locked(s, "count") && c.count < s.topology.max_coils.min(8) {
                let mut next = c.curves[n].clone();
                next.center[2] += c.height.hypot(c.build) + c.gap;
                c.curves.push(next);
                c.count = c.curves.len();
            } else if op == 2 && !locked(s, "count") && c.count > s.topology.min_coils {
                c.curves.remove(n);
                if n < c.poses.len() {
                    c.poses.remove(n);
                }
                c.count = c.curves.len();
            } else if op == 3 {
                c.curves[n].center[d] += step;
            } else if rng.next() < 0.5 {
                c.curves[n].u[k][d] += step;
            } else {
                c.curves[n].v[k][d] += step;
            }
        } else {
            let f = c
                .contour
                .get_or_insert_with(|| crate::shapes::Contour::circle(c.radius));
            if !refine && rng.next() < 0.04 {
                f.continuous = !f.continuous;
            }
            match rng.index(if f.continuous { 5 } else { 4 }) {
                0 => f.a[k] += step,
                1 => f.b[k] += step,
                2 => f.c[k] += step,
                3 => f.d[k] += step,
                _ => f.alpha[k % 3] += step / c.radius,
            }
        }
        return c;
    }
    if c.family != "freeform" {
        if id > 0 {
            let factor = if refine {
                if id % 2 == 0 {
                    1.025
                } else {
                    0.975
                }
            } else {
                0.8 + 0.4 * rng.next()
            };
            match rng.index(if refine { 5 } else { 12 }) {
                0 => c.radius *= factor,
                1 => c.build *= factor,
                2 => c.major_radius *= factor,
                3 if !s.auto_size() => c.band *= factor,
                3 => c.height *= factor,
                4 => c.current *= factor,
                5 => {
                    c.count = c
                        .count
                        .saturating_add_signed(if factor > 1. { 1 } else { -1 })
                        .clamp(s.topology.min_coils, s.topology.max_coils)
                }
                6 => {
                    c.pitch_number = c
                        .pitch_number
                        .saturating_add_signed(if factor > 1. { 1 } else { -1 })
                        .clamp(1, 24)
                }
                op => {
                    let i = rng.index(c.count);
                    c.poses.resize_with(c.count, Pose::default);
                    let p = &mut c.poses[i];
                    match op {
                        7 => p.reverse = !p.reverse,
                        8 if !s.auto_size() => p.band = Some(p.band.unwrap_or(c.band) * factor),
                        9 if !s.auto_size() => {
                            p.former = Some(p.former.unwrap_or(c.former) * factor)
                        }
                        10 => {
                            p.turns = Some(
                                ((p.turns.unwrap_or(c.turns) as f64 * factor).round() as u32)
                                    .max(1),
                            )
                        }
                        _ => {
                            c.connection = "independent".into();
                            p.current = Some(p.current.unwrap_or(c.current) * factor)
                        }
                    }
                }
            }
        }
        return c;
    }
    if id == 0 || c.poses.is_empty() {
        return c;
    }
    if !refine && rng.next() < 0.35 {
        if let Some(m) = mate.filter(|m| m.family == "freeform" && !m.poses.is_empty()) {
            let mut a = c.poses.clone();
            let mut b = m.poses.clone();
            let sort = |a: &Pose, b: &Pose| {
                a.radius
                    .unwrap_or(c.radius)
                    .total_cmp(&b.radius.unwrap_or(c.radius))
                    .then(a.z.total_cmp(&b.z))
            };
            a.sort_by(sort);
            b.sort_by(sort);
            a.truncate((a.len() + 1) / 2);
            a.extend_from_slice(&b[b.len() / 2..]);
            c.poses = a
        }
    }
    let i = rng.index(c.poses.len());
    let mut p = c.poses[i].clone();
    let op = if refine { id % 6 + 5 } else { rng.index(13) };
    let factor = if refine {
        if id % 2 == 0 {
            1.03
        } else {
            0.97
        }
    } else {
        0.75 + 0.5 * rng.next()
    };
    match op {
        0 | 1 | 2 if c.poses.len() < s.topology.max_coils => {
            let mut q = p.clone();
            let h = p.height.unwrap_or(c.height);
            if op == 0 {
                q.z += h + c.gap
            } else if op == 1 {
                p.height = Some(h / 2.);
                q.height = p.height;
                p.z -= h / 4. + c.gap / 2.;
                q.z += h / 4. + c.gap / 2.;
                p.turns = Some((p.turns.unwrap_or(c.turns) / 2).max(1));
                q.turns = p.turns
            } else {
                q.z = -q.z;
                q.reverse = !q.reverse
            }
            c.poses.push(q)
        }
        3 if c.poses.len() > s.topology.min_coils => {
            c.poses.remove(i);
            c.count = c.poses.len();
            return c;
        }
        4 => p.reverse = !p.reverse,
        5 => p.radius = Some(p.radius.unwrap_or(c.radius) * factor),
        6 => p.z += (factor - 1.) * c.radius,
        7 => p.build = Some(p.build.unwrap_or(c.build) * factor),
        8 => p.height = Some(p.height.unwrap_or(c.height) * factor),
        9 => p.turns = Some(((p.turns.unwrap_or(c.turns) as f64 * factor).round() as u32).max(1)),
        10 => {
            c.connection = "independent".into();
            p.current = Some(p.current.unwrap_or(c.current) * factor)
        }
        11 if s.auto_size() => p.radius = Some(p.radius.unwrap_or(c.radius) * factor),
        12 if s.auto_size() => p.height = Some(p.height.unwrap_or(c.height) * factor),
        11 => p.band = Some(p.band.unwrap_or(c.band) * factor),
        _ => p.former = Some(p.former.unwrap_or(c.former) * factor),
    }
    c.poses[i] = p;
    c.count = c.poses.len();
    c
}
// Project each intersecting pair onto the nearer feasible separating plane.
// Split the displacement equally until a coordinate reaches its own bound.
fn separate(c: &mut Config, s: &Search) {
    let mut ranges = Vec::new();
    for (i, p) in c.poses.iter_mut().enumerate() {
        let h = p.height.unwrap_or(c.height) / 2.;
        let top = s.topology.axial_limit - h;
        let mut zlo = -top;
        if c.mirror_z {
            p.z = p.z.abs();
            zlo = if p.z > 1e-12 { h + 1e-8 } else { 0. };
        }
        let mut zhi = top;
        if local(s, i, "z") || c.mirror_z && p.z == 0. {
            zlo = p.z;
            zhi = p.z;
        }
        let r = p.radius.unwrap_or(c.radius);
        let mut rlo = p.former.unwrap_or(c.former) + 0.001;
        let mut rhi =
            s.topology.radial_limit - p.build.unwrap_or(c.build) - p.band.unwrap_or(c.band);
        if let Some(b) = s.bounds.iter().find(|b| b.key == "radius") {
            rlo = rlo.max(b.min);
            rhi = rhi.min(b.max);
        }
        if local(s, i, "radius")
            || locked(s, "outer_radius")
            || s.lock_uniform && locked(s, "radius")
        {
            rlo = r;
            rhi = r;
        }
        if zlo <= zhi {
            p.z = p.z.clamp(zlo, zhi);
        }
        if rlo <= rhi && (r < rlo || r > rhi) {
            p.radius = Some(r.clamp(rlo, rhi));
        }
        ranges.push([(rlo, rhi), (zlo, zhi)]);
    }
    for _ in 0..64 {
        let mut moved = false;
        for i in 0..c.poses.len() {
            for j in i + 1..c.poses.len() {
                let p = &c.poses[i];
                let q = &c.poses[j];
                let x = [p.radius.unwrap_or(c.radius), p.z];
                let y = [q.radius.unwrap_or(c.radius), q.z];
                let h = (p.height.unwrap_or(c.height) + q.height.unwrap_or(c.height)) / 2.;
                let gaps = [
                    [
                        x[0] + p.build.unwrap_or(c.build) + p.band.unwrap_or(c.band) - y[0]
                            + q.former.unwrap_or(c.former),
                        y[0] + q.build.unwrap_or(c.build) + q.band.unwrap_or(c.band) - x[0]
                            + p.former.unwrap_or(c.former),
                    ],
                    [h + x[1] - y[1], h + y[1] - x[1]],
                ];
                if gaps.iter().flatten().any(|v| *v <= 1e-11) {
                    continue;
                }
                let mut best = None;
                for axis in [1, 0] {
                    for order in 0..2 {
                        let gap = gaps[axis][order] + 1e-9;
                        let (a, b, low, high) = if order == 0 {
                            (i, j, x[axis], y[axis])
                        } else {
                            (j, i, y[axis], x[axis])
                        };
                        let left = (low - ranges[a][axis].0).max(0.);
                        let right = (ranges[b][axis].1 - high).max(0.);
                        if left + right < gap {
                            continue;
                        }
                        let shift = (gap / 2.).max(gap - right).min(left);
                        let cost = shift * shift + (gap - shift).powi(2);
                        if best.is_none_or(|(old, _, _, _, _, _)| cost < old) {
                            best = Some((cost, axis, a, b, low - shift, high + gap - shift));
                        }
                    }
                }
                if let Some((_, axis, a, b, x, y)) = best {
                    if axis == 0 {
                        c.poses[a].radius = Some(x);
                        c.poses[b].radius = Some(y);
                    } else {
                        c.poses[a].z = x;
                        c.poses[b].z = y;
                    }
                    moved = true;
                }
            }
        }
        if !moved {
            break;
        }
    }
}
pub(crate) fn repair(s: &Search, c: &mut Config, size: bool) -> Result<(), String> {
    if !locked(s, "count") {
        c.count = c.count.clamp(s.topology.min_coils, s.topology.max_coils)
    }
    if c.family == "freeform" {
        c.poses.resize_with(c.count, Pose::default)
    }
    if s.bounds
        .iter()
        .filter_map(|b| b.key.strip_prefix("pose."))
        .any(|v| {
            v.split('.')
                .next()
                .and_then(|i| i.parse::<usize>().ok())
                .is_some_and(|i| i >= c.count)
        })
    {
        return Err("Bounded pose is absent".into());
    }
    for (i, p) in c.poses.iter_mut().enumerate() {
        if c.mirror_z && c.family == "freeform" && p.z < 0. && local(s, i, "z") {
            return Err("A bounded mirror primary must have nonnegative z".into());
        }
        macro_rules! shared {
            ($field:ident) => {
                if let Some(b) = s.bounds.iter().find(|b| b.key == stringify!($field)) {
                    if local(s, i, stringify!($field)) {
                        let x = p.$field.unwrap_or(c.$field) as f64;
                        if x < b.min || x > b.max {
                            return Err("Per-coil coordinate outside global envelope".into());
                        }
                        if s.lock_uniform && x != c.$field as f64 {
                            return Err(
                                "Per-coil coordinate conflicts with uniform winding lock".into()
                            );
                        }
                    } else if s.lock_uniform {
                        p.$field = None
                    } else if let Some(x) = p.$field {
                        p.$field = Some((x as f64).clamp(b.min, b.max) as _);
                    }
                }
            };
        }
        shared!(radius);
        shared!(height);
        shared!(build);
        shared!(turns);
        shared!(current);
        shared!(band);
        shared!(former);
        shared!(prestress_mpa);
        if locked(s, "outer_radius") && !local(s, i, "build") {
            p.build = Some(c.radius + c.build - p.radius.unwrap_or(c.radius))
        }
        if locked(s, "reinforcement_grade") {
            p.reinforcement = None
        }
        if locked(s, "support_grade") {
            p.support = None
        }
        if c.family == "helical" {
            if !local(s, i, "z") {
                p.z = 0.
            }
            if !local(s, i, "radius") {
                p.radius = None
            }
        }
    }
    if c.family == "freeform" {
        separate(c, s)
    }
    if size && s.auto_size() && !crate::shapes::is_spatial(&c.family) && geometry(c).is_ok() {
        *c = crate::solver::size_structure(c, |i, field| locked(s, field) || local(s, i, field))?;
    }
    Ok(())
}
pub(crate) fn overlap(c: &Config) -> f64 {
    let mut v = 0.;
    for (i, p) in c.poses.iter().enumerate() {
        for q in &c.poses[..i] {
            let z = ((p.height.unwrap_or(c.height) + q.height.unwrap_or(c.height)) / 2.
                - (p.z - q.z).abs())
            .max(0.);
            let r = p.radius.unwrap_or(c.radius);
            let t = q.radius.unwrap_or(c.radius);
            let radial = (r + p.build.unwrap_or(c.build) + p.band.unwrap_or(c.band))
                .min(t + q.build.unwrap_or(c.build) + q.band.unwrap_or(c.band))
                - (r - p.former.unwrap_or(c.former)).max(t - q.former.unwrap_or(c.former));
            v += z / c.height * radial.max(0.) / c.build
        }
    }
    1. + v
}
fn objectives(p: &Scored) -> [f64; 5] {
    if let Some(r) = &p.result {
        [
            r.wh_kg,
            r.energy_kwh,
            -r.stray_mt,
            -r.crushing_ratio,
            -r.mass_kg,
        ]
    } else {
        [-p.violation_score; 5]
    }
}
pub(crate) fn select(mut pool: Vec<Scored>, size: usize) -> Vec<Scored> {
    let mut out = vec![];
    while !pool.is_empty() && out.len() < size {
        let obj: Vec<_> = pool.iter().map(objectives).collect();
        let mut front: Vec<_> = (0..pool.len())
            .filter(|&i| {
                !(0..pool.len()).any(|j| {
                    if pool[j].result.is_some() != pool[i].result.is_some() {
                        return pool[j].result.is_some();
                    }
                    (0..5).all(|k| obj[j][k] >= obj[i][k]) && (0..5).any(|k| obj[j][k] > obj[i][k])
                })
            })
            .collect();
        let mut crowd = vec![0.; pool.len()];
        for k in 0..5 {
            front.sort_by(|&a, &b| obj[a][k].total_cmp(&obj[b][k]));
            let first = front[0];
            let last = *front.last().unwrap();
            let span = obj[last][k] - obj[first][k];
            if span <= 0. {
                continue;
            }
            crowd[first] = f64::INFINITY;
            crowd[last] = f64::INFINITY;
            for w in front.windows(3) {
                crowd[w[1]] += (obj[w[2]][k] - obj[w[0]][k]) / span
            }
        }
        front.sort_by(|&a, &b| {
            crowd[b]
                .total_cmp(&crowd[a])
                .then(pool[a].trial.id.cmp(&pool[b].trial.id))
        });
        out.extend(
            front
                .iter()
                .take(size - out.len())
                .map(|&i| pool[i].clone()),
        );
        front.sort_unstable();
        for &i in front.iter().rev() {
            pool.remove(i);
        }
    }
    out
}

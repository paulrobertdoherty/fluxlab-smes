//! Spatial mutation, bounded repair and NSGA-II environmental selection.
use crate::{
    model::*,
    optimizer::{Random, Scored, Search},
    solver::evaluate,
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
    if !matches!(c.family.as_str(), "freeform" | "toroidal" | "helical") && !locked(s, "family") {
        if let Ok(f) = to_freeform(&c) {
            c = f
        }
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
                3 => c.band *= factor,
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
                        8 => p.band = Some(p.band.unwrap_or(c.band) * factor),
                        9 => p.former = Some(p.former.unwrap_or(c.former) * factor),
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
        10 => p.current = Some(p.current.unwrap_or(c.current) * factor),
        11 => p.band = Some(p.band.unwrap_or(c.band) * factor),
        _ => p.former = Some(p.former.unwrap_or(c.former) * factor),
    }
    c.poses[i] = p;
    c.count = c.poses.len();
    c
}
fn separate(c: &mut Config, s: &Search) {
    for i in 0..c.poses.len() {
        let r = c.poses[i].radius.unwrap_or(c.radius);
        if !locked(s, "radius") && !local(s, i, "radius") && !locked(s, "outer_radius") {
            if let Some(q) = c.poses[..i].iter().find(|q| {
                let rq = q.radius.unwrap_or(c.radius);
                (r - rq).abs()
                    < c.poses[i]
                        .former
                        .unwrap_or(c.former)
                        .max(q.former.unwrap_or(c.former))
            }) {
                c.poses[i].radius = q.radius;
            }
        }
        if local(s, i, "z") {
            continue;
        }
        let p = &c.poses[i];
        let r = p.radius.unwrap_or(c.radius);
        let h = p.height.unwrap_or(c.height);
        let mut z = p.z;
        for _ in 0..c.poses.len() {
            let mut next = z;
            for (j, q) in c.poses.iter().enumerate() {
                if j == i || j > i && !local(s, j, "z") {
                    continue;
                }
                let rq = q.radius.unwrap_or(c.radius);
                let spacing = (h + q.height.unwrap_or(c.height)) / 2. + 1e-5;
                if r - p.former.unwrap_or(c.former)
                    < rq + q.build.unwrap_or(c.build) + q.band.unwrap_or(c.band)
                    && rq - q.former.unwrap_or(c.former)
                        < r + p.build.unwrap_or(c.build) + p.band.unwrap_or(c.band)
                    && (z - q.z).abs() < spacing
                {
                    next = next.max(q.z + spacing)
                }
            }
            if next == z {
                break;
            }
            z = next
        }
        c.poses[i].z = z
    }
}
pub(crate) fn repair(s: &Search, c: &mut Config) -> Result<(), String> {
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
        macro_rules! shared {
            ($field:ident) => {
                if locked(s, stringify!($field)) && !local(s, i, stringify!($field)) {
                    p.$field = None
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
    if s.topology.auto_size && c.family == "freeform" && !c.mirror_z {
        if let Ok(r) = evaluate(c, 2, false) {
            for (i, (p, l)) in c.poses.iter_mut().zip(r.loads).enumerate() {
                let ratio = (l.utilization / 0.90).clamp(0.72, 1.7);
                if !locked(s, "band") && !local(s, i, "band") {
                    p.band = Some((p.band.unwrap_or(c.band) * ratio).clamp(0.0002, 1.))
                }
                if !locked(s, "former") && !local(s, i, "former") {
                    p.former = Some(
                        (p.former.unwrap_or(c.former)
                            * ratio
                                .max((l.buckling_utilization / 0.9).cbrt())
                                .clamp(0.72, 1.7))
                        .clamp(0.0002, 1.),
                    )
                }
            }
            separate(c, s)
        }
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

//! Ground-structure limit analysis. All equilibrium rows (including free rigid
//! body modes) are checked against the original, unprojected Lorentz forces.
use crate::{mechanics::*, model::*, shapes::segment_distance};
use std::{collections::BTreeSet, f64::consts::PI};
pub struct TrussMembraneModel;
struct Bar {
    i: usize,
    j: usize,
    dir: V3,
    cost: [f64; 2],
}
impl Bar {
    fn project(&self, v: &[f64]) -> f64 {
        (0..3)
            .map(|k| self.dir[k] * (v[3 * self.j + k] - v[3 * self.i + k]))
            .sum()
    }
}
// Identify independent equilibrium equations with pivoted Cholesky of A Aᵀ.
// This removes rigid-body (and planar) null modes without introducing reactions.
fn independent_rows(bars: &[Bar], n: usize) -> Vec<bool> {
    let mut gram = vec![0.; n * n];
    for b in bars {
        for (i, si) in [(b.i, -1.), (b.j, 1.)] {
            for (j, sj) in [(b.i, -1.), (b.j, 1.)] {
                for k in 0..3 {
                    for l in 0..3 {
                        gram[(3 * i + k) * n + 3 * j + l] += si * sj * b.dir[k] * b.dir[l];
                    }
                }
            }
        }
    }
    let mut mask = vec![false; n];
    let mut remaining: Vec<_> = (0..n).collect();
    for k in 0..n {
        let p = (k..n)
            .max_by(|&i, &j| gram[remaining[i] * (n + 1)].total_cmp(&gram[remaining[j] * (n + 1)]))
            .unwrap();
        remaining.swap(k, p);
        let i = remaining[k];
        let d = gram[i * (n + 1)];
        if d < 1e-10 {
            break;
        }
        mask[i] = true;
        for (a, &u) in remaining[k + 1..].iter().enumerate() {
            let w = gram[u * n + i] / d;
            for &v in &remaining[k + 1 + a..] {
                let value = gram[v * n + u] - w * gram[v * n + i];
                gram[v * n + u] = value;
                gram[u * n + v] = value;
            }
        }
    }
    mask
}
/// Revised primal simplex with a signed artificial identity basis. Columns
/// have at most six entries. Scale forces/costs independently. Artificial
/// reactions must vanish in the independently reconstructed final solution.
fn solve_lp(bars: &[Bar], f: &[V3]) -> Result<Vec<f64>, String> {
    let n = 3 * f.len();
    let fscale = f.iter().flatten().map(|v| v.abs()).fold(0., f64::max);
    if fscale < 1e-30 {
        return Ok(vec![0.; bars.len()]);
    }
    let cost_scale = bars.iter().flat_map(|b| b.cost).fold(0., f64::max);
    let mask = independent_rows(bars, n);
    let rhs: Vec<_> = f
        .iter()
        .flatten()
        .zip(&mask)
        .map(|(v, on)| if *on { v / fscale } else { 0. })
        .collect();
    let nreal = 2 * bars.len();
    let mut inv = vec![0.; n * n];
    let mut basic: Vec<_> = (nreal..nreal + n).collect();
    let mut x = rhs.iter().map(|v| v.abs()).collect::<Vec<_>>();
    let mut artificial = vec![0.; n];
    for i in 0..n {
        artificial[i] = if rhs[i] < 0. { -1. } else { 1. };
        inv[i * n + i] = if mask[i] { artificial[i] } else { 0. };
    }
    let mut dual = vec![0.; n];
    let mut col = vec![0.; n];
    let mut occupied = vec![false; nreal];
    let mut phase = 1;
    for _ in 0..(40 * (bars.len() + n)) {
        dual.fill(0.);
        for i in 0..n {
            let id = basic[i];
            let c = if id >= nreal {
                if phase == 1 {
                    1.
                } else {
                    1e5
                }
            } else if phase == 1 {
                0.
            } else {
                bars[id / 2].cost[id % 2] / cost_scale
            };
            if c != 0. {
                for (v, a) in dual.iter_mut().zip(&inv[i * n..(i + 1) * n]) {
                    *v += c * a;
                }
            }
        }
        let mut entering = None;
        let mut best = -1e-9;
        for (e, b) in bars.iter().enumerate() {
            let v = b.project(&dual);
            for sign in 0..2 {
                let id = 2 * e + sign;
                let red = if phase == 1 {
                    0.
                } else {
                    b.cost[sign] / cost_scale
                } - if sign == 0 { v } else { -v };
                if !occupied[id] && red < best {
                    best = red;
                    entering = Some(id);
                }
            }
        }
        let Some(id) = entering else {
            if basic
                .iter()
                .zip(&x)
                .any(|(&i, &v)| i >= nreal && v.abs() > 2e-7)
            {
                return Err("3D ground structure cannot equilibrate Lorentz forces".into());
            }
            if phase == 1 {
                phase = 2;
                continue;
            }
            let mut forces = vec![0.; bars.len()];
            for (&i, &v) in basic.iter().zip(&x) {
                if i < nreal {
                    forces[i / 2] += v.max(0.) * fscale * if i % 2 == 0 { 1. } else { -1. };
                }
            }
            return Ok(forces);
        };
        let b = &bars[id / 2];
        let sign = if id % 2 == 0 { 1. } else { -1. };
        for (i, row) in inv.chunks_exact(n).enumerate() {
            col[i] = b.project(row) * sign;
        }
        let limit = (0..n)
            .filter(|&i| col[i] > 1e-9)
            .map(|i| (x[i].max(0.) + 1e-11) / col[i])
            .fold(f64::INFINITY, f64::min);
        let leaving = (0..n)
            .filter(|&i| col[i] > 1e-9 && x[i].max(0.) <= limit * col[i])
            .max_by(|&i, &j| col[i].total_cmp(&col[j]).then(basic[j].cmp(&basic[i])))
            .ok_or("Unbounded or singular truss basis")?;
        let pivot = col[leaving];
        let step = x[leaving].max(0.) / pivot;
        let row: Vec<_> = inv[leaving * n..(leaving + 1) * n]
            .iter()
            .map(|v| v / pivot)
            .collect();
        for (i, r) in inv.chunks_exact_mut(n).enumerate() {
            if i == leaving {
                r.copy_from_slice(&row);
                x[i] = step;
                continue;
            }
            let a = col[i];
            if a.abs() > 1e-15 {
                for (v, p) in r.iter_mut().zip(&row) {
                    *v -= a * p;
                }
                x[i] -= a * step;
            }
        }
        if basic[leaving] < nreal {
            occupied[basic[leaving]] = false;
        }
        occupied[id] = true;
        basic[leaving] = id;
    }
    Err("Truss LP iteration limit reached".into())
}

impl StructuralModel for TrussMembraneModel {
    fn name(&self) -> &'static str {
        "truss_membrane_lp"
    }
    fn solve(
        &self,
        c: &Config,
        packs: &[Pack],
        body: &[BodyLoad],
        loads: &mut [Loads],
    ) -> Result<MechanicalResponse, String> {
        if packs
            .iter()
            .map(|p| 12 * (p.path.len() / 128))
            .sum::<usize>()
            > 512
        {
            return Err("Ground structure exceeds 512 resolved support stations".into());
        }
        let mut mass = mass_budget(c, packs);
        let mut nodes = vec![];
        let mut f = vec![];
        let mut owner = vec![];
        let mut pairs = BTreeSet::new();
        let mut tension = 0.;
        let mut compression = 0.;
        let mut parts = vec![];
        let mut failures = vec![];
        // Each electromagnetic force node has three statically determinate
        // links to the winding stations. Eliminate these rows analytically
        // before simplex; include every eliminated member in mass and virial.
        let mut pickups = Vec::new();
        let mut local_residual = 0.0_f64;
        let mut input_scale = 0.0_f64;
        for (i, p) in packs.iter().enumerate() {
            let start = nodes.len();
            let n = 12 * (p.path.len() / 128);
            let mut local = vec![[0.; 3]; n];
            for j in 0..n {
                nodes.push(p.point(2. * PI * j as f64 / n as f64));
                owner.push(i);
                for k in [1, 2, n / 3, n / 2] {
                    let a = start + j;
                    let b = start + (j + k) % n;
                    pairs.insert((a.min(b), a.max(b)));
                }
            }
            let group: Vec<_> = body.iter().filter(|b| b.coil == i).collect();
            let gross: f64 = group.iter().map(|b| norm(b.force)).sum();
            loads[i].force_balance_index = norm(loads[i].net_force_n) / gross.max(1e-30);
            let mut bearing_force = vec![0.; n];
            let mut moments = vec![[0.; 3]; n];
            let count = group.len() / 4;
            if count == 0 || group.len() != 4 * count {
                return Err("Expected four winding-cell force paths".into());
            }
            for k in 0..count {
                let phase = k as f64 * n as f64 / count as f64;
                let j = phase as usize;
                let h = (j + 1) % n;
                let foot = add(
                    nodes[start + j],
                    scale(sub(nodes[start + h], nodes[start + j]), phase.fract()),
                );
                let indices = [j, h, (j + n - 1) % n, (j + 2) % n];
                let cells = std::array::from_fn::<_, 4, _>(|q| group[q * count + k]);
                let mut remaining = cells.map(|b| b.force);
                for q in 0..4 {
                    let b = cells[q];
                    moments[j] = add(moments[j], crate::em::cross(sub(b.position, foot), b.force));
                    bearing_force[j] += norm(b.force);
                    input_scale =
                        input_scale.max(b.force.iter().map(|v| v.abs()).fold(0., f64::max));
                    // Resolve transverse pinch within the bundle where possible.
                    // Later cells and nearby ground stations form a directed
                    // statically determinate attachment tree. Pick a short,
                    // well-conditioned tripod for this force and material pair.
                    let points: Vec<_> = (q + 1..4)
                        .map(|v| (v, cells[v].position))
                        .chain(indices.iter().map(|&v| (4 + v, nodes[start + v])))
                        .collect();
                    let dirs: Vec<_> = points
                        .iter()
                        .map(|(_, x)| {
                            let d = sub(b.position, *x);
                            let l = norm(d);
                            (scale(d, 1. / l.max(1e-30)), l)
                        })
                        .collect();
                    let mut best = None;
                    for l in 0..points.len() {
                        for m in l + 1..points.len() {
                            for t in m + 1..points.len() {
                                let ids = [l, m, t];
                                let [u, v, w] = ids.map(|idx| dirs[idx].0);
                                let det = dot(u, crate::em::cross(v, w));
                                if det.abs() < 1e-5 {
                                    continue;
                                }
                                let forces = [
                                    dot(remaining[q], crate::em::cross(v, w)) / det,
                                    dot(remaining[q], crate::em::cross(w, u)) / det,
                                    dot(remaining[q], crate::em::cross(u, v)) / det,
                                ];
                                let cost: f64 = ids
                                    .iter()
                                    .zip(forces)
                                    .map(|(&idx, f)| {
                                        dirs[idx].1
                                            * if f >= 0. {
                                                f * c.reinforcement.density
                                                    / c.reinforcement.tensile
                                            } else {
                                                -f * c.support.density / c.support.compressive
                                            }
                                    })
                                    .sum();
                                if best.is_none_or(|(old, _, _)| cost < old) {
                                    best = Some((cost, ids, forces));
                                }
                            }
                        }
                    }
                    let (_, ids, forces) = best.ok_or("Singular winding attachment tripod")?;
                    let mut rem = remaining[q];
                    for (idx, force) in ids.into_iter().zip(forces) {
                        let (v, x) = points[idx];
                        let reaction = scale(dirs[idx].0, force);
                        rem = sub(rem, reaction);
                        if v < 4 {
                            remaining[v] = add(remaining[v], reaction);
                        } else {
                            local[v - 4] = add(local[v - 4], reaction);
                        }
                        pickups.push((x, b.position, i, i, force));
                    }
                    local_residual =
                        local_residual.max(rem.iter().map(|v| v.abs()).fold(0., f64::max));
                }
            }
            for j in 0..n {
                let h = (j + 1) % n;
                let a = sub(nodes[start + h], nodes[start + j]);
                let m = moments[j];
                let span = norm(a);
                let load = bearing_force[j] * c.concentration;
                let bearing = load / (span * p.build);
                let bend_m = load * span / 4. + norm(m);
                let bend_strain =
                    c.strand_thickness / (2. * (p.bend_radius - p.build.hypot(p.height) / 2.));
                let remaining = if c.coupling == Coupling::Bonded {
                    (0.98 * c.sc.strain_limit - bend_strain - bearing / c.sc.transverse_young)
                        .max(1e-8)
                } else {
                    p.reinforcement.strain_limit
                };
                let stress = (p.reinforcement.tensile / c.safety)
                    .min(p.reinforcement.young * p.reinforcement.strain_limit.min(remaining));
                let depth = (6. * bend_m / (stress * p.build)).sqrt();
                mass.reinforcement += depth * p.build * span * p.reinforcement.density;
                let bending_stress = if depth > 0. {
                    6. * bend_m / (p.build * depth * depth)
                } else {
                    0.
                };
                let l = &mut loads[i];
                let clearance = (p.build / 2.).hypot(depth / 2.);
                if c.keep_out.iter().any(|s| {
                    segment_distance(nodes[start + j], nodes[start + h], s.center, s.center)
                        < s.radius + clearance
                }) {
                    crate::solver::note(
                        &mut failures,
                        "Local winding reinforcement intersects keep-out sphere",
                    );
                }
                parts.push(Structure {
                    link: Some([nodes[start + j], nodes[start + h]]),
                    coil: Some(i),
                    kind: "winding beam".into(),
                    inner: 0.,
                    outer: clearance,
                    z: (nodes[start + j][2] + nodes[start + h][2]) / 2.,
                    height: span,
                    mass: depth * p.build * span * p.reinforcement.density,
                    stress_pa: bending_stress,
                });
                l.strain = l.strain.max(
                    bend_strain
                        + bearing / c.sc.transverse_young
                        + if c.coupling == Coupling::Bonded {
                            bending_stress / p.reinforcement.young
                        } else {
                            0.
                        },
                );
                l.utilization = l
                    .utilization
                    .max(c.safety * bearing / c.sc.transverse_compressive);
                l.tensile_pa = l.tensile_pa.max(bending_stress);
                l.fiber_stress_pa = l.tensile_pa;
                l.compressive_pa = l.compressive_pa.max(bearing);
            }
            f.extend(local);
        }
        // Cross-coil connections to neighbouring stations and to remote coils
        // transmit centering and torsional loads without fixed supports.
        for i in 0..nodes.len() {
            for j in i + 1..nodes.len() {
                if owner[i] != owner[j] && ((j % 4 == i % 4) || (i % 4 == 0 && j % 4 == 1)) {
                    pairs.insert((i, j));
                }
            }
        }
        // A free tetrahedral bucking core lets the ground structure carry
        // transverse station reactions even for a planar winding centerline.
        let center = scale(
            nodes.iter().copied().fold([0.; 3], add),
            1. / nodes.len() as f64,
        );
        let span = nodes
            .iter()
            .map(|&x| norm(sub(x, center)))
            .fold(0., f64::max);
        for axis in [[1., 1., 1.], [-1., -1., 1.], [-1., 1., -1.], [1., -1., -1.]] {
            let x = add(center, scale(axis, 0.18 * span));
            if nodes.iter().any(|&v| norm(sub(v, x)) <= 1e-8) {
                continue;
            }
            let hub = nodes.len();
            for i in 0..hub {
                pairs.insert((i, hub));
            }
            nodes.push(x);
            f.push([0.; 3]);
            owner.push(0);
        }
        let tensile = (c.reinforcement.tensile / c.safety)
            .min(c.reinforcement.young * c.reinforcement.strain_limit);
        let comp = c.support.compressive.min(c.support.transverse_compressive) / c.safety;
        let e = c.support.young.min(c.support.transverse_young);
        // Pin-ended circular compression stock. This gauge bounds the
        // length-dependent allowable in the LP. Verify the actual solid rod
        // independently and charge any additional area required by Euler buckling.
        let gauge = packs
            .iter()
            .map(|p| p.build.min(p.height))
            .fold(f64::INFINITY, f64::min)
            * 0.5;
        let bars: Vec<_> = pairs
            .into_iter()
            .filter_map(|(i, j)| {
                let d = sub(nodes[j], nodes[i]);
                let len = norm(d);
                if len < 1e-8
                    || c.keep_out.iter().any(|s| {
                        segment_distance(nodes[i], nodes[j], s.center, s.center) <= s.radius
                    })
                {
                    return None;
                }
                let buck = PI * PI * e * gauge * gauge / (4. * len * len * c.safety);
                Some(Bar {
                    i,
                    j,
                    dir: scale(d, 1. / len),
                    cost: [
                        len * c.reinforcement.density / tensile,
                        len * c.support.density / comp.min(buck),
                    ],
                })
            })
            .collect();
        let mut residual = f.clone();
        let solution = solve_lp(&bars, &f);
        if let Err(msg) = &solution {
            failures.push(msg.clone())
        }
        let station_scale = f.iter().flatten().map(|x| x.abs()).fold(0., f64::max);
        for (bar, force) in bars.iter().zip(solution.unwrap_or_default()) {
            if force.abs() <= 1e-14 * station_scale {
                continue;
            }
            let d = scale(bar.dir, force);
            residual[bar.i] = add(residual[bar.i], d);
            residual[bar.j] = sub(residual[bar.j], d);
            pickups.push((
                nodes[bar.i],
                nodes[bar.j],
                owner[bar.i],
                owner[bar.j],
                force,
            ));
        }
        for (a, b, i, j, force) in pickups {
            if force == 0. {
                continue;
            }
            let len = norm(sub(b, a));
            let buck = PI * PI * e * gauge * gauge / (4. * len * len * c.safety);
            let (area, density, kind) = if force > 0. {
                tension += len * force;
                (force / tensile, c.reinforcement.density, "tension tie")
            } else {
                compression += len * force;
                let area = (-force) / comp.min(buck);
                (
                    area.max((4. * force.abs() * c.safety * len.powi(2) / (PI * e)).sqrt()),
                    c.support.density,
                    "compression strut",
                )
            };
            let radius = (area / PI).sqrt();
            let kg = area * density * len;
            for i in [i, j] {
                let l = &mut loads[i];
                if force > 0. {
                    l.tensile_pa = l.tensile_pa.max(force / area);
                    l.utilization = l.utilization.max(force / (area * tensile));
                } else {
                    l.compressive_pa = l.compressive_pa.max(force.abs() / area);
                    l.compression_utilization =
                        l.compression_utilization.max(force.abs() / (area * comp));
                    l.buckling_utilization = l
                        .buckling_utilization
                        .max(4. * force.abs() * c.safety * len.powi(2) / (PI * e * area.powi(2)));
                }
            }
            if force > 0. {
                mass.reinforcement += kg;
            } else {
                mass.supports += kg;
            }

            if c.keep_out
                .iter()
                .any(|s| segment_distance(a, b, s.center, s.center) < s.radius + radius)
            {
                crate::solver::note(&mut failures, "Sized truss intersects keep-out sphere");
            }
            parts.push(Structure {
                link: Some([a, b]),
                coil: Some(i),
                kind: kind.into(),
                inner: 0.,
                outer: radius,
                z: (a[2] + b[2]) / 2.,
                height: len,
                mass: kg,
                stress_pa: force / area,
            });
        }
        let inf = |v: &[V3]| v.iter().flatten().map(|x| x.abs()).fold(0., f64::max);
        let error = inf(&residual).max(local_residual) / input_scale.max(1e-30);
        let moment: f64 = body.iter().map(|b| dot(b.position, b.force)).sum();
        if error > 1e-6 || (tension + compression - moment).abs() > 1e-6 * moment.abs().max(1e-20) {
            crate::solver::note(
                &mut failures,
                "Truss equilibrium or force-moment identity failed",
            );
        }
        for l in loads {
            l.equilibrium_residual = error;
            if l.strain > c.sc.strain_limit || l.utilization > 1. + 1e-10 {
                crate::solver::note(
                    &mut failures,
                    "Local conductor bending or bearing allowable exceeded",
                );
            }
        }
        Ok(MechanicalResponse {
            supported: failures.is_empty(),
            structures: parts,
            compression,
            tension,
            stress_integral_j: tension + compression,
            mass,
            violations: failures,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn simplex_selects_least_cost_and_reverses_compression() {
        // The two collinear paths span the same one-dimensional load.
        let bars = [
            Bar {
                i: 0,
                j: 1,
                dir: [1., 0., 0.],
                cost: [3., 1.],
            },
            Bar {
                i: 0,
                j: 1,
                dir: [1., 0., 0.],
                cost: [1., 5.],
            },
        ];
        for (force, expected) in [(100., [0., 100.]), (-100., [-100., 0.])] {
            let x = solve_lp(&bars, &[[-force, 0., 0.], [force, 0., 0.]]).unwrap();
            for (actual, ideal) in x.iter().zip(expected) {
                assert!((actual - ideal).abs() < 1e-10);
            }
        }
    }
}

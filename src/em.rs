use crate::model::*;
use std::f64::consts::{PI, TAU};
pub const MU0: f64 = 4e-7 * PI;

fn elliptic(m: f64) -> (f64, f64) {
    let mut a = 1.;
    let mut b = (1. - m).max(1e-16).sqrt();
    let mut correction = 0.5 * m;
    let mut factor = 1.;
    for _ in 0..18 {
        let c = (a - b) * 0.5;
        if c.abs() < 2e-15 * a {
            break;
        }
        correction += factor * c * c;
        factor *= 2.;
        let next = (a + b) * 0.5;
        b = (a * b).sqrt();
        a = next;
    }
    let k = PI / (2. * a);
    (k, k * (1. - correction))
}

/// Per-turn mutual inductance of smoothed circular loops. Positive core is
/// compulsory for a self term. The small-m expansion avoids loss of precision.
pub fn mutual(a: f64, r: f64, z: f64, core: f64) -> f64 {
    if r <= 0. {
        return 0.;
    }
    let m = (4. * a * r / ((a + r).powi(2) + z * z + core * core)).min(1. - 1e-15);
    if m < 0.015 {
        return MU0 * (a * r).sqrt() * PI / 16.
            * m.powf(1.5)
            * (1. + m * (0.75 + m * (75. / 128. + m * 245. / 512.)));
    }
    let (k, e) = elliptic(m);
    MU0 * (a * r / m).sqrt() * ((2. - m) * k - 2. * e)
}

/// Field (radial, axial) in tesla per ampere, using a finite winding-cell core.
pub fn loop_field(a: f64, r: f64, z: f64, core: f64) -> (f64, f64) {
    let s = z * z + core * core;
    if r < 1e-7 * (a * a + s).sqrt() {
        let d = a * a + s;
        return (
            0.75 * MU0 * a * a * z * r / d.powf(2.5),
            0.5 * MU0 * a * a / d.powf(1.5),
        );
    }
    let distance = r.hypot(z);
    if distance > 1e4 * a.max(core) {
        let factor = MU0 * a * a / (4. * distance.powi(5));
        return (factor * 3. * r * z, factor * (2. * z * z - r * r));
    }
    let plus = (a + r).powi(2) + s;
    let minus = ((a - r).powi(2) + s).max(1e-28);
    let (k, e) = elliptic((4. * a * r / plus).min(1. - 1e-15));
    let amp = MU0 / (TAU * plus.sqrt());
    (
        amp * z / r * (-k + (a * a + r * r + s) / minus * e),
        amp * (k + (a * a - r * r - s) / minus * e),
    )
}
pub fn pressure(b: f64) -> f64 {
    b * b / (2. * MU0)
}
pub fn hoop(p: f64, r: f64, t: f64) -> f64 {
    p * r / t
}
pub fn cross(a: V3, b: V3) -> V3 {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}
pub fn basis(n: V3) -> (V3, V3) {
    let t = if n[2].abs() > 0.9 {
        [0., 1., 0.]
    } else {
        [0., 0., 1.]
    };
    let u = cross(t, n);
    let u = scale(u, 1. / norm(u));
    (u, cross(n, u))
}
#[derive(Clone)]
pub struct Cell {
    pub owner: usize,
    pub r: f64,
    pub center: V3,
    pub axis: V3,
    pub core: f64,
    pub turns: f64,
    pub amp: f64,
    pub area: f64,
    pub dz: f64,
}
pub struct Segment {
    pub node: usize,
    pub loop_size: usize,
    pub coil: usize,
    pub mid: V3,
    pub dl: V3,
    direction: V3,
    length: f64,
    pub core: f64,
    pub turns: f64,
    pub amp: f64,
}
pub struct Mesh {
    pub segments: Vec<Segment>,
    pub cells: Vec<Cell>,
    pub coaxial: bool,
}
fn transport_frames(path: &[V3]) -> Vec<(V3, V3)> {
    let unit = |v| scale(v, 1. / norm(v));
    let n = path.len();
    let t: Vec<_> = (0..n)
        .map(|i| unit(sub(path[(i + 1) % n], path[(i + n - 1) % n])))
        .collect();
    let transport = |v: V3, a: V3, b: V3| {
        let k = cross(a, b);
        add(
            v,
            add(
                cross(k, v),
                scale(cross(k, cross(k, v)), 1. / (1. + dot(a, b))),
            ),
        )
    };
    let mut u = vec![basis(t[0]).0];
    for i in 1..n {
        u.push(transport(u[i - 1], t[i - 1], t[i]));
    }
    let last = transport(u[n - 1], t[n - 1], t[0]);
    let twist = dot(t[0], cross(last, u[0])).atan2(dot(last, u[0]));
    (0..n)
        .map(|i| {
            let (s, c) = (twist * i as f64 / n as f64).sin_cos();
            let a = add(scale(u[i], c), scale(cross(t[i], u[i]), s));
            (a, cross(t[i], a))
        })
        .collect()
}
impl Mesh {
    pub fn new(packs: &[Pack], level: usize) -> Self {
        let mut cells = Vec::new();
        let mut segments = vec![];
        for (owner, p) in packs.iter().enumerate() {
            if !p.path.is_empty() || p.helix.is_some() {
                let n = if p.path.is_empty() {
                    (12 + level * 6) * p.helix.unwrap()[1] as usize
                } else {
                    (16 + level * 4) * (p.path.len() / 128)
                };
                let path: Vec<_> = (0..n).map(|i| p.point(TAU * i as f64 / n as f64)).collect();
                let rows = if p.path.is_empty() { 1 } else { 2 };
                let frames = if rows == 1 {
                    vec![([0.; 3], [0.; 3]); n]
                } else {
                    transport_frames(&path)
                };
                for row in 0..rows {
                    for col in 0..rows {
                        let offset = |i: usize| {
                            let x = p.build * ((row as f64 + 0.5) / rows as f64 - 0.5);
                            let y = p.height * ((col as f64 + 0.5) / rows as f64 - 0.5);
                            add(path[i], add(scale(frames[i].0, x), scale(frames[i].1, y)))
                        };
                        let turns = p.turns as f64 / (rows * rows) as f64;
                        for i in 0..n {
                            let a = offset(i);
                            let b = offset((i + 1) % n);
                            let dl = sub(b, a);
                            let length = norm(dl);
                            segments.push(Segment {
                                node: i,
                                loop_size: n,
                                coil: owner,
                                mid: scale(add(a, b), 0.5),
                                dl,
                                direction: scale(dl, 1. / length),
                                length,
                                core: 0.2235 * (p.build + p.height) / rows as f64,
                                turns,
                                amp: p.current * turns,
                            });
                        }
                    }
                }
                continue;
            }
            let aspect = (p.build / p.height).sqrt();
            let nr = (level as f64 * aspect)
                .round()
                .clamp(1., (level * 20) as f64) as usize;
            let nz = (level as f64 / aspect)
                .round()
                .clamp(1., (level * 24) as f64) as usize;
            let dr = p.build / nr as f64;
            let dz = p.height / nz as f64;
            let turns = p.turns as f64 / (nr * nz) as f64;
            for j in 0..nz {
                for i in 0..nr {
                    cells.push(Cell {
                        owner,
                        r: p.radius + (i as f64 + 0.5) * dr,
                        center: add(
                            p.center,
                            scale(p.axis, (j as f64 + 0.5) * dz - p.height / 2.),
                        ),
                        axis: p.axis,
                        core: 0.2235 * (dr + dz),
                        turns,
                        amp: turns * p.current,
                        area: dr * dz,
                        dz,
                    });
                }
            }
        }
        Self {
            coaxial: packs.iter().all(Pack::coaxial),
            cells,
            segments,
        }
    }
    pub fn field_rz(&self, r: f64, z: f64) -> (f64, f64) {
        let (mut br, mut bz) = (0., 0.);
        for s in &self.cells {
            let (x, y) = loop_field(s.r, r, z - s.center[2], s.core);
            br += x * s.amp * s.axis[2];
            bz += y * s.amp * s.axis[2]
        }
        (br, bz)
    }
    pub fn field_at(&self, p: V3) -> V3 {
        self.field_with_core(p, None)
    }
    pub(crate) fn field_with_core(&self, p: V3, receiver: Option<f64>) -> V3 {
        if !self.segments.is_empty() {
            let mut b = [0.; 3];
            for seg in &self.segments {
                let d = sub(p, seg.mid);
                let len = seg.length;
                let u = seg.direction;
                let z = dot(u, d);
                let perp = sub(d, scale(u, z));
                let h2 = dot(perp, perp)
                    + receiver.map_or(seg.core.powi(2), |v| (v * v + seg.core.powi(2)) / 2.);
                let a = z + len / 2.;
                let e = z - len / 2.;
                let w = (a / (a * a + h2).sqrt() - e / (e * e + h2).sqrt()) / h2;
                b = add(b, scale(cross(u, perp), 1e-7 * seg.amp * w))
            }
            return b;
        }
        if self.coaxial {
            let r = p[0].hypot(p[1]);
            let (br, bz) = self.field_rz(r, p[2]);
            return if r == 0. {
                [0., 0., bz]
            } else {
                [br * p[0] / r, br * p[1] / r, bz]
            };
        }
        let mut total = [0.; 3];
        for s in &self.cells {
            let d = sub(p, s.center);
            let z = dot(d, s.axis);
            let rad = sub(d, scale(s.axis, z));
            let r = norm(rad);
            let (br, bz) = loop_field(s.r, r, z, s.core);
            total = add(
                total,
                scale(
                    add(
                        scale(rad, if r > 0. { br / r } else { 0. }),
                        scale(s.axis, bz),
                    ),
                    s.amp,
                ),
            );
        }
        total
    }
    pub fn matrix(&self, packs: &[Pack]) -> Vec<Vec<f64>> {
        let n = packs.len();
        let mut l = vec![vec![0.; n]; n];
        if !self.segments.is_empty() {
            if !packs[0].path.is_empty() {
                for (i, a) in self.segments.iter().enumerate() {
                    for (j, b) in self.segments[..=i].iter().enumerate() {
                        let m = 1e-7 * a.turns * b.turns * segment_neumann(a, b);
                        l[a.coil][b.coil] += m;
                        if i != j {
                            l[b.coil][a.coil] += m;
                        }
                    }
                }
                return l;
            }
            for a in &self.segments {
                for b in &self.segments {
                    let d = sub(a.mid, b.mid);
                    let length = b.length;
                    let u = b.direction;
                    let z = dot(u, d);
                    let h = (dot(d, d) - z * z + 0.5 * (a.core * a.core + b.core * b.core))
                        .max(1e-20)
                        .sqrt();
                    let integral =
                        ((z + length / 2.) / h).asinh() - ((z - length / 2.) / h).asinh();
                    l[a.coil][b.coil] += 1e-7 * a.turns * b.turns * dot(a.dl, u) * integral;
                }
            }
            for i in 0..n {
                for j in 0..i {
                    let m = (l[i][j] + l[j][i]) * 0.5;
                    l[i][j] = m;
                    l[j][i] = m
                }
            }
            return l;
        }
        for (i, a) in self.cells.iter().enumerate() {
            for (j, b) in self.cells[..=i].iter().enumerate() {
                let core = (0.5 * (a.core * a.core + b.core * b.core)).sqrt();
                let delta = sub(b.center, a.center);
                let z = dot(delta, a.axis);
                let value = if self.coaxial || a.owner == b.owner {
                    mutual(a.r, b.r, z, core) * dot(a.axis, b.axis)
                } else {
                    skew_mutual(a, b, core)
                };
                let m = value * a.turns * b.turns;
                l[a.owner][b.owner] += m;
                if i != j {
                    l[b.owner][a.owner] += m
                }
            }
        }
        l
    }
    /// Per-cell azimuthal samples for J×B. Axisymmetry eliminates the angular
    /// quadrature for supported force paths.
    pub fn cell_fields(&self, c: &Cell) -> Vec<(f64, f64, f64)> {
        if self.coaxial {
            let (br, bz) = self.field_rz(c.r, c.center[2]);
            return vec![(br, 0., bz * c.axis[2])];
        }
        let (u, v) = basis(c.axis);
        (0..12)
            .map(|i| {
                let phi = TAU * i as f64 / 12.;
                let radial = add(scale(u, phi.cos()), scale(v, phi.sin()));
                let b = self.field_at(add(c.center, scale(radial, c.r)));
                (
                    dot(b, radial),
                    dot(b, cross(c.axis, radial)),
                    dot(b, c.axis),
                )
            })
            .collect()
    }
}

/// Double line integral for straight segments with the GMD-softened kernel.
/// In their span the difference vectors sweep a parallelogram. Integrate
/// 1/R over it using its four edge potentials and oriented solid angle.
fn segment_neumann(a: &Segment, b: &Segment) -> f64 {
    let u = a.direction;
    let v = b.direction;
    let cos = dot(u, v);
    if cos.abs() < 1e-15 {
        return 0.;
    }
    let d = sub(a.mid, b.mid);
    let core2 = (a.core * a.core + b.core * b.core) / 2.;
    let cross_uv = cross(u, v);
    let sin = norm(cross_uv);
    if sin < 1e-7 {
        let z = dot(d, u);
        let h = (dot(sub(d, scale(u, z)), sub(d, scale(u, z))) + core2).sqrt();
        let prim = |x: f64| x * (x / h).asinh() - x.hypot(h);
        let p = (a.length + b.length) / 2.;
        let q = (a.length - b.length) / 2.;
        return cos * (prim(z + p) + prim(z - p) - prim(z + q) - prim(z - q));
    }
    let axis = scale(cross_uv, 1. / sin);
    let plane = dot(d, axis);
    let h = (plane * plane + core2).sqrt();
    let projected = add(d, scale(axis, h - plane));
    let x = scale(a.dl, 0.5);
    let y = scale(b.dl, 0.5);
    let corners = [
        sub(sub(projected, x), y),
        sub(add(projected, x), y),
        add(add(projected, x), y),
        add(sub(projected, x), y),
    ];
    let mut integral = 0.;
    for j in 0..4 {
        let p = corners[j];
        let q = corners[(j + 1) % 4];
        let edge = sub(q, p);
        let len = norm(edge);
        let normal = scale(cross(edge, axis), 1. / len);
        integral += dot(p, normal) * 2. * (len / (norm(p) + norm(q))).atanh();
    }
    for j in 1..3 {
        let (p, q, r) = (corners[0], corners[j], corners[j + 1]);
        let denom = norm(p) * norm(q) * norm(r)
            + dot(p, q) * norm(r)
            + dot(q, r) * norm(p)
            + dot(r, p) * norm(q);
        integral -= 2. * h * dot(p, cross(q, r)).atan2(denom);
    }
    cos * integral / sin
}
/// Integrate source A around the receiving loop. With conservative geometric
/// separation the periodic trapezoidal rule converges rapidly.
fn skew_mutual(a: &Cell, b: &Cell, core: f64) -> f64 {
    let (u, v) = basis(b.axis);
    let mut sum = 0.;
    let steps = 32;
    for i in 0..steps {
        let phi = TAU * (i as f64 + 0.5) / steps as f64;
        let radial = add(scale(u, phi.cos()), scale(v, phi.sin()));
        let d = sub(add(b.center, scale(radial, b.r)), a.center);
        let z = dot(d, a.axis);
        let perpendicular = sub(d, scale(a.axis, z));
        let r = norm(perpendicular);
        if r > 1e-12 {
            sum += mutual(a.r, r, z, core) * b.r / r
                * dot(
                    cross(a.axis, scale(perpendicular, 1. / r)),
                    cross(b.axis, radial),
                )
        }
    }
    sum / steps as f64
}

pub fn positive_matrix(l: &[Vec<f64>]) -> bool {
    let mut a = l.to_vec();
    for i in 0..a.len() {
        for j in 0..=i {
            let sum = a[i][j] - (0..j).map(|k| a[i][k] * a[j][k]).sum::<f64>();
            if i == j {
                if !sum.is_finite() || sum <= 1e-15 * l[i][i] {
                    return false;
                }
                a[i][j] = sum.sqrt()
            } else {
                a[i][j] = sum / a[j][j]
            }
        }
    }
    true
}

pub(crate) const GX: [f64; 4] = [
    -0.8611363115940526,
    -0.3399810435848563,
    0.3399810435848563,
    0.8611363115940526,
];
pub(crate) const GW: [f64; 4] = [
    0.3478548451374538,
    0.6521451548625461,
    0.6521451548625461,
    0.3478548451374538,
];
fn quadrature(mut edges: Vec<f64>, tail: f64, negative: bool) -> Vec<(f64, f64)> {
    edges.sort_by(f64::total_cmp);
    edges.dedup_by(|a, b| (*a - *b).abs() < 1e-10);
    let mut q = Vec::new();
    for w in edges.windows(2) {
        let half = (w[1] - w[0]) / 2.;
        for (x, g) in GX.iter().zip(GW) {
            q.push((w[0] + (1. + x) * half, g * half))
        }
    }
    for (x, g) in GX.iter().zip(GW) {
        let t = (1. + x) / 2.;
        let s = tail * t / (1. - t);
        let wt = g * 0.5 * tail / (1. - t).powi(2);
        q.push((edges.last().unwrap() + s, wt));
        if negative {
            q.push((edges[0] - s, wt))
        }
    }
    q
}
/// Tensor-product integration over the entire meridional half-plane. Rational
/// tails extend both coordinate axes to infinity, with no assumed dipole fit.
pub fn field_energy(mesh: &Mesh, packs: &[Pack]) -> Option<f64> {
    if !mesh.coaxial {
        return Some(general_field_energy(mesh, packs));
    }
    let rmax = packs.iter().map(Pack::outer).fold(0., f64::max);
    let mut r = vec![0., rmax / 2., 1.3 * rmax, 2. * rmax, 4. * rmax];
    let mut z = vec![0.];
    for p in packs {
        r.extend([p.radius, p.radius + p.build * 0.5, p.outer()]);
        z.extend([
            p.center[2] - p.height / 2.,
            p.center[2],
            p.center[2] + p.height / 2.,
        ]);
    }
    let bot = z.iter().copied().fold(f64::INFINITY, f64::min);
    let top = z.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    for step in [0.2, 0.7, 2., 4.] {
        z.extend([bot - step * rmax, top + step * rmax])
    }
    let rq = quadrature(r, rmax, false);
    let zq = quadrature(z, rmax, true);
    let mut energy = 0.;
    for (r, wr) in rq {
        for &(z, wz) in &zq {
            let (br, bz) = mesh.field_rz(r, z);
            energy += (br * br + bz * bz) * PI * r * wr * wz / MU0
        }
    }
    Some(energy)
}

fn radical_inverse(mut i: usize, base: usize) -> f64 {
    let mut f = 1. / base as f64;
    let mut sum = 0.;
    while i > 0 {
        sum += (i % base) as f64 * f;
        i /= base;
        f /= base as f64
    }
    sum
}

/// Whole-space importance quadrature for non-axisymmetric models. The sampling
/// density is an equal mixture of coil-local product Cauchy distributions.
/// Every sample is divided by the full mixture density, including overlap.
fn general_field_energy(mesh: &Mesh, packs: &[Pack]) -> f64 {
    if !packs[0].path.is_empty() {
        return tube_field_energy(mesh, packs);
    }

    let frames: Vec<_> = packs
        .iter()
        .map(|p| {
            let (u, v) = basis(p.axis);
            let r = p.radius + p.build / 2.;
            (
                p.center,
                [u, v, p.axis],
                [r, r, (0.4 * r).max(p.height / 2.)],
            )
        })
        .collect();
    let mut total = 0.;
    let per_coil = 2048;
    for (j, (centre, axes, scales)) in frames.iter().enumerate() {
        for i in 0..per_coil {
            let index = 1 + i + per_coil * j;
            let mut point = *centre;
            for k in 0..3 {
                let u = radical_inverse(index, [2, 3, 5][k]);
                point = add(point, scale(axes[k], scales[k] * (PI * (u - 0.5)).tan()));
            }
            let pdf = frames
                .iter()
                .map(|(o, b, a)| {
                    let d = sub(point, *o);
                    (0..3)
                        .map(|k| a[k] / (PI * (a[k] * a[k] + dot(d, b[k]).powi(2))))
                        .product::<f64>()
                })
                .sum::<f64>()
                / frames.len() as f64;
            let field = mesh.field_at(point);
            total += dot(field, field) / (2. * MU0 * pdf);
        }
    }
    total / (per_coil * frames.len()) as f64
}

// Whole-space importance quadrature centered along the actual windings.
// Three transverse Cauchy scales resolve both the core and the remote field.
fn tube_field_energy(mesh: &Mesh, packs: &[Pack]) -> f64 {
    let mut frames = vec![];
    for p in packs {
        let n = 16 * p.path.len() / 128;
        for j in 0..n {
            let a = p.point(TAU * j as f64 / n as f64);
            let b = p.point(TAU * (j + 1) as f64 / n as f64);
            let d = sub(b, a);
            let len = norm(d);
            let t = scale(d, 1. / len);
            let (u, v) = basis(t);
            let w = p.build.hypot(p.height) * 0.4;
            for r in [w, (w * len).sqrt(), len * 2.] {
                frames.push((scale(add(a, b), 0.5), [t, u, v], [len * 0.5, r, r]));
            }
        }
    }
    let mut sum = 0.;
    let per = 144;
    for (j, (o, axis, s)) in frames.iter().enumerate() {
        for i in 0..per {
            let id = 1 + i + j * per;
            let mut x = *o;
            for k in 0..3 {
                x = add(
                    x,
                    scale(
                        axis[k],
                        s[k] * (PI * (radical_inverse(id, [2, 3, 5][k]) - 0.5)).tan(),
                    ),
                );
            }
            let pdf = frames
                .iter()
                .map(|(o, b, s)| {
                    let d = sub(x, *o);
                    (0..3)
                        .map(|k| s[k] / (PI * (s[k] * s[k] + dot(d, b[k]).powi(2))))
                        .product::<f64>()
                })
                .sum::<f64>()
                / frames.len() as f64;
            let field = mesh.field_at(x);
            sum += dot(field, field) / (2. * MU0 * pdf);
        }
    }
    sum / (per * frames.len()) as f64
}

//! Fourier winding centerlines in laboratory coordinates (metres).
use crate::model::*;
use serde::{Deserialize, Serialize};
use std::f64::consts::TAU;

#[derive(Clone, Debug, Default, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct Contour {
    pub a: [f64; 4],
    pub b: [f64; 4],
    pub c: [f64; 4],
    pub d: [f64; 4],
    pub alpha: [f64; 3],
    pub continuous: bool,
}
impl Contour {
    pub fn circle(r: f64) -> Self {
        Self {
            a: [r, 0., 0., 0.],
            c: [r, 0., 0., 0.],
            ..Self::default()
        }
    }
}
#[derive(Clone, Debug, Default, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct SpaceCurve {
    pub center: V3,
    pub u: [V3; 4],
    pub v: [V3; 4],
}
impl SpaceCurve {
    pub fn circle(r: f64) -> Self {
        let mut s = Self::default();
        s.u[0][0] = r;
        s.v[0][1] = r;
        s
    }
}
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct KeepOut {
    pub center: V3,
    pub radius: f64,
}

pub fn is_spatial(f: &str) -> bool {
    matches!(f, "curve_3d" | "contour_toroid")
}

fn rotate(x: V3, angle: f64) -> V3 {
    let (s, c) = angle.sin_cos();
    [c * x[0] - s * x[1], s * x[0] + c * x[1], x[2]]
}
fn centerline(c: &Config, i: usize, t: f64, r: f64) -> V3 {
    if c.family == "curve_3d" {
        let default = SpaceCurve::circle(r);
        let f = c.curves.get(i).unwrap_or(&default);
        let mut x = f.center;
        for k in 0..4 {
            let (s, h) = ((k + 1) as f64 * t).sin_cos();
            x = add(x, add(scale(f.u[k], h), scale(f.v[k], s)));
        }
        return x;
    }
    let circle = Contour::circle(r);
    let f = c.contour.as_ref().unwrap_or(&circle);
    let phase = TAU * i as f64 / c.count as f64;
    let theta = if f.continuous {
        t * c.pitch_number as f64 + phase
    } else {
        t
    };
    let (mut rho, mut z, mut phi) = (c.major_radius, 0., if f.continuous { t } else { phase });
    for k in 0..4 {
        let (s, h) = ((k + 1) as f64 * theta).sin_cos();
        rho += f.a[k] * h + f.b[k] * s;
        z += f.c[k] * s + f.d[k] * h;
        if f.continuous && k < 3 {
            phi += f.alpha[k] * s;
        }
    }
    rotate([rho, 0., z], phi)
}

pub(crate) fn expand(c: &Config, primaries: Vec<Pack>) -> Result<Vec<Pack>, String> {
    let curve = c.family == "curve_3d";
    if !(1..=16).contains(&c.rotational_symmetry)
        || (curve && (c.count > 8 || (!c.curves.is_empty() && c.curves.len() != c.count)))
        || (!curve && c.rotational_symmetry != 1)
        || c.count * c.rotational_symmetry * (1 + c.mirror_z as usize) > 16
        || !in_range(c.strand_thickness, 1e-6, 0.05)
        || !in_range(c.min_bend_radius, 0., 100.)
        || !in_range(c.clearance, 0., 10.)
        || c.keep_out.len() > 32
        || c.keep_out.iter().any(|s| {
            !in_range(s.radius, 1e-6, 200.) || s.center.iter().any(|x| !in_range(*x, -200., 200.))
        })
    {
        return Err("Invalid 3D symmetry, centerline count, clearance or bend limit".into());
    }
    let pitch = if !curve && c.contour.as_ref().is_some_and(|v| v.continuous) {
        c.pitch_number as usize
    } else {
        1
    };
    if 12 * pitch * c.count * c.rotational_symmetry * (1 + c.mirror_z as usize) > 512 {
        return Err("Ground structure exceeds 512 resolved support stations".into());
    }
    let n = 128 * pitch;
    let mut out = Vec::new();
    for (i, p) in primaries.into_iter().enumerate() {
        let path: Vec<_> = (0..n)
            .map(|j| centerline(c, i, TAU * j as f64 / n as f64, p.radius))
            .collect();
        let width = p.build.hypot(p.height) / 2.;
        let mut bend = f64::INFINITY;
        for j in 0..n {
            let a = sub(path[j], path[(j + n - 1) % n]);
            let b = sub(path[(j + 1) % n], path[j]);
            if !path[j].iter().all(|x| in_range(*x, -200., 200.))
                || norm(a) < 1e-8
                || dot(a, b) <= 0.
            {
                return Err("Degenerate or unresolved Fourier path".into());
            }
            let k = 2. * norm(crate::em::cross(a, b)) / (norm(a) * norm(b) * norm(add(a, b)));
            bend = bend.min(1. / k);
        }
        if bend
            <= width
                + c.min_bend_radius
                    .max(c.strand_thickness / (2. * c.sc.strain_limit))
        {
            return Err("Winding minimum bend radius exceeded".into());
        }
        for k in 0..c.rotational_symmetry {
            for mirror in 0..=c.mirror_z as usize {
                let mut q = p.clone();
                q.path = path
                    .iter()
                    .map(|x| {
                        let mut x = rotate(*x, TAU * k as f64 / c.rotational_symmetry as f64);
                        if mirror == 1 {
                            x[2] = -x[2];
                        }
                        x
                    })
                    .collect();
                q.center = scale(q.path.iter().copied().fold([0.; 3], add), 1. / n as f64);
                q.bend_radius = bend;
                if mirror == 1 && c.mirror_reverse {
                    q.current *= -1.;
                }
                if c.connection == "parallel" {
                    q.current /= (c.rotational_symmetry * (1 + c.mirror_z as usize)) as f64;
                }
                out.push(q);
            }
        }
    }
    check_clearance(c, &out)?;
    Ok(out)
}

/// Closest distance between bounded line segments, including parallel/point cases.
pub(crate) fn segment_distance(a: V3, b: V3, c: V3, d: V3) -> f64 {
    let u = sub(b, a);
    let v = sub(d, c);
    let w = sub(a, c);
    let (uu, vv, uv, uw, vw) = (dot(u, u), dot(v, v), dot(u, v), dot(u, w), dot(v, w));
    let den = uu * vv - uv * uv;
    let mut s = if den > 1e-15 * uu * vv {
        ((uv * vw - vv * uw) / den).clamp(0., 1.)
    } else {
        0.
    };
    let t = if vv > 0. {
        ((uv * s + vw) / vv).clamp(0., 1.)
    } else {
        0.
    };
    if uu > 0. {
        s = ((uv * t - uw) / uu).clamp(0., 1.);
    }
    norm(add(w, sub(scale(u, s), scale(v, t))))
}

fn check_clearance(c: &Config, packs: &[Pack]) -> Result<(), String> {
    struct Edge {
        a: V3,
        b: V3,
        owner: usize,
        id: usize,
        width: f64,
        start: f64,
        end: f64,
    }
    let mut edges = vec![];
    let mut lengths = vec![];
    for (i, p) in packs.iter().enumerate() {
        let mut start = 0.;
        for j in 0..p.path.len() {
            let a = p.path[j];
            let b = p.path[(j + 1) % p.path.len()];
            let len = norm(sub(a, b));
            let width =
                p.build.hypot(p.height) / 2. + c.clearance / 2. + len * len / (8. * p.bend_radius);
            if c.keep_out
                .iter()
                .any(|s| segment_distance(a, b, s.center, s.center) < s.radius + width)
            {
                return Err("Winding intersects a keep-out sphere".into());
            }
            edges.push(Edge {
                a,
                b,
                owner: i,
                id: j,
                width,
                start,
                end: start + len,
            });
            start += len;
        }
        lengths.push(start);
    }
    edges.sort_by(|a, b| (a.a[0].min(a.b[0]) - a.width).total_cmp(&(b.a[0].min(b.b[0]) - b.width)));
    for (i, a) in edges.iter().enumerate() {
        for b in &edges[i + 1..] {
            if b.a[0].min(b.b[0]) - b.width > a.a[0].max(a.b[0]) + a.width {
                break;
            }
            let w = a.width + b.width;
            if a.owner == b.owner {
                let (l, r) = if a.id < b.id { (a, b) } else { (b, a) };
                let arc = (r.start - l.end).min(lengths[a.owner] - r.end + l.start);
                if arc <= std::f64::consts::FRAC_PI_2 * w {
                    continue;
                }
            }
            if segment_distance(a.a, a.b, b.a, b.b) < w {
                return Err("3D winding envelopes intersect".into());
            }
        }
    }
    Ok(())
}

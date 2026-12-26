//! O2 applies a specified graph with fixed areas to concentric subfilament
//! rings. This is not the directed-tripod truss. No sizing occurs here.
use crate::{em::cross, mechanics::*, model::*};
use serde::Deserialize;
use std::f64::consts::{PI, TAU};

#[derive(Deserialize)]
pub struct Ring {
    pub stations: usize,
    pub sectors: usize,
    pub depth: Vec<f64>,
    pub hoop: Vec<f64>,
    pub radial: Vec<f64>,
    pub axial: Vec<[f64; 2]>,
}

impl StructuralModel for Ring {
    fn name(&self) -> &'static str {
        "direct_ring_truss"
    }
    fn solve(
        &self,
        c: &Config,
        packs: &[Pack],
        body: &[BodyLoad],
        loads: &mut [Loads],
    ) -> Result<MechanicalResponse, String> {
        let n = packs.len();
        let layers = 2 * n;
        let s = self.stations;
        let m = self.sectors;
        let t = body.len() / (4 * n);
        let r = c.curves.first().ok_or("No ring")?.u[0][0];
        if c.family != "curve_3d"
            || c.curves.len() != n
            || c.connection != "independent"
            || c.coupling != Coupling::Decoupled
            || c.mirror_z
            || c.rotational_symmetry != 1
            || !c.keep_out.is_empty()
            || s < 12
            || n * s > 512
            || !(s..=1024).contains(&m)
            || t < s
            || t % s != 0
            || m % s != 0
            || t * 4 * n != body.len()
            || r <= 0.
            || self.depth.len() != n
            || self.hoop.len() != layers
            || self.radial.len() != layers
            || self.axial.len() != layers - 1
            || packs.iter().any(|p| {
                p.build != c.build
                    || p.height != c.height
                    || p.path.len() % t != 0
                    || p.path.len() % m != 0
            })
            || self
                .depth
                .iter()
                .chain(&self.hoop)
                .chain(&self.radial)
                .chain(self.axial.iter().flatten())
                .any(|v| !v.is_finite() || *v <= 0. || *v > 2.)
        {
            return Err("Invalid direct ring problem".into());
        }
        let mut mass = mass_budget(c, packs);
        let mut violations = Vec::<String>::new();
        let mut parts = Vec::new();
        let mut applied = vec![[0.; 3]; 2 * layers * m];
        let mut nodes = applied.clone();
        let mut integrated = vec![[0.; 3]; 2 * layers];
        let mut errors = 0.0_f64;
        let mut scale_in = 0.0_f64;
        let mut src_scale = 0.0_f64;
        let mut warp = 0.0_f64;
        let mut positions = vec![(0., 0.); layers * 2];
        let direction = |k: usize, total: usize| {
            let (sn, cs) = (TAU * k as f64 / total as f64).sin_cos();
            [cs, sn, 0.]
        };
        let point = |radius: f64, z: f64, k: usize, total: usize| {
            add(scale(direction(k, total), radius), [0., 0., z])
        };
        for (i, p) in packs.iter().enumerate() {
            let z = c.curves[i].center[2];
            if i > 0 && z <= c.curves[i - 1].center[2] || p.current <= 0. {
                return Err("Expected ordered rings with positive currents".into());
            }
            let mut pressure = vec![0.; s];
            let mut moments = vec![[0.; 3]; s];
            let mut gross = 0.;
            // Mesh::new uses outer/lower, outer/upper, inner/lower, inner/upper.
            for q in 0..4 {
                let side = 1 - q / 2;
                let idx = 4 * i + 2 * (q % 2) + side;
                let ri = r + (side as f64 - 0.5) * p.build * 0.5;
                let zi = z + ((q % 2) as f64 - 0.5) * p.height * 0.5;
                positions[idx] = (ri, zi);
                for k in 0..t {
                    let b = &body[(4 * i + q) * t + k];
                    if b.coil != i || norm(sub(b.position, point(ri, zi, k, t))) > 1e-8 {
                        return Err(
                            "Actual path differs from assumed axisymmetric load nodes".into()
                        );
                    }
                    let fr = dot(direction(k, t), b.force);
                    let local = [fr, 0., b.force[2]];
                    integrated[idx] = add(integrated[idx], local);
                    src_scale = src_scale.max(norm(b.force));
                    gross += norm(b.force);
                    let j = k * s / t;
                    let u = (k * s % t) as f64 / t as f64;
                    let foot = add(
                        scale(point(r, z, j, s), 1. - u),
                        scale(point(r, z, (j + 1) % s, s), u),
                    );
                    pressure[j] += norm(b.force);
                    moments[j] = add(moments[j], cross(sub(b.position, foot), b.force));
                }
                let [fr, _, fz] = integrated[idx];
                for k in 0..t {
                    let b = &body[(4 * i + q) * t + k];
                    warp = warp.max(norm(sub(
                        b.force,
                        point(fr / t as f64, fz / t as f64, k, t),
                    )));
                }
                for k in 0..m {
                    nodes[idx * m + k] = point(ri, zi, k, m);
                    let f = if t == m {
                        body[(4 * i + q) * t + k].force
                    } else {
                        point(fr / m as f64, fz / m as f64, k, m)
                    };
                    applied[idx * m + k] = f;
                    scale_in = scale_in.max(f.iter().map(|x| x.abs()).fold(0., f64::max));
                }
            }
            let l = &mut loads[i];
            l.force_balance_index = norm(l.net_force_n) / gross;
            for j in 0..s {
                // Identical assigned spans, beam demand and bearing to truss.rs.
                let a = point(r, z, j, s);
                let b = point(r, z, (j + 1) % s, s);
                let span = norm(sub(b, a));
                let load = pressure[j] * c.concentration;
                let bearing = load / (span * p.build);
                let bend = load * span / 4. + norm(moments[j]);
                let depth = self.depth[i];
                let stress = 6. * bend / (p.build * depth * depth);
                let allow = (c.reinforcement.tensile / c.safety)
                    .min(c.reinforcement.young * c.reinforcement.strain_limit);
                l.utilization = l
                    .utilization
                    .max(stress / allow)
                    .max(c.safety * bearing / c.sc.transverse_compressive);
                l.strain = l.strain.max(
                    c.strand_thickness / (2. * p.bend_radius - p.build.hypot(p.height))
                        + bearing / c.sc.transverse_young,
                );
                l.compressive_pa = l.compressive_pa.max(bearing);
                l.tensile_pa = l.tensile_pa.max(stress);
                l.fiber_stress_pa = l.fiber_stress_pa.max(stress);
                let kg = depth * p.build * span * c.reinforcement.density;
                mass.reinforcement += kg;
                parts.push(Structure {
                    link: Some([a, b]),
                    coil: Some(i),
                    kind: "winding beam".into(),
                    inner: 0.,
                    outer: p.build.hypot(depth) / 2.,
                    z,
                    height: span,
                    mass: kg,
                    stress_pa: stress,
                });
            }
        }
        if warp > 1e-7 * src_scale {
            return Err("Angular symmetry check failed".into());
        }
        let mut tension = 0.;
        let mut compression = 0.;
        let mut rem = applied;
        let mat = &c.reinforcement;
        let sp = &c.support;
        let allowable = (mat.tensile / c.safety).min(mat.young * mat.strain_limit);
        let comp = sp.compressive.min(sp.transverse_compressive) / c.safety;
        let young = sp.young.min(sp.transverse_young);
        let gauge = c.build.min(c.height) * 0.5;
        let mut member = |i: usize, j: usize, f: f64, area: f64, tie: bool| -> Result<(), String> {
            if tie && f < 0. || !tie && f > 0. {
                return Err("Wrong member force sign".into());
            }
            let (a, b) = (nodes[i], nodes[j]);
            let len = norm(sub(b, a));
            if len < 1e-8 {
                return Err("Zero member length".into());
            }
            let unit = scale(sub(b, a), 1. / len);
            rem[i] = add(rem[i], scale(unit, f));
            rem[j] = sub(rem[j], scale(unit, f));
            let stress = f / area;
            let radius = (area / PI).sqrt();
            let (kind, kg) = if tie {
                tension += f * len;
                let kg = area * len * mat.density;
                mass.reinforcement += kg;
                ("tension tie", kg)
            } else {
                compression += f * len;
                let kg = area * len * sp.density;
                mass.supports += kg;
                ("compression strut", kg)
            };
            for coil in [i / (4 * m), j / (4 * m)] {
                let l = &mut loads[coil];
                if tie {
                    l.tensile_pa = l.tensile_pa.max(stress);
                    l.utilization = l.utilization.max(stress / allowable);
                } else {
                    l.compressive_pa = l.compressive_pa.max(-stress);
                    let buck = PI * PI * young * gauge * gauge / (4. * len * len * c.safety);
                    l.compression_utilization =
                        l.compression_utilization.max(-stress / comp.min(buck));
                    l.buckling_utilization = l
                        .buckling_utilization
                        .max(-4. * f * c.safety * len * len / (PI * young * area * area));
                }
            }
            parts.push(Structure {
                link: Some([a, b]),
                coil: Some(i / (4 * m)),
                kind: kind.into(),
                inner: 0.,
                outer: radius,
                z: (a[2] + b[2]) / 2.,
                height: len,
                mass: kg,
                stress_pa: stress,
            });
            Ok(())
        };
        let mut section = [0.; 2];
        for j in 0..layers {
            let h = integrated[2 * j][0] + integrated[2 * j + 1][0];
            let hoop_force = h / (2. * m as f64 * (PI / m as f64).sin());
            let radial_force = integrated[2 * j + 1][0] / m as f64;
            for a in 0..2 {
                section[a] -= integrated[2 * j + a][2] / m as f64;
            }
            for k in 0..m {
                let first = 2 * j * m + k;
                member(
                    first,
                    2 * j * m + (k + 1) % m,
                    hoop_force,
                    self.hoop[j],
                    true,
                )?;
                member(first, first + m, radial_force, self.radial[j], false)?;
                if j + 1 < layers {
                    for a in 0..2 {
                        let idx = first + a * m;
                        member(idx, idx + 2 * m, section[a], self.axial[j][a], false)?;
                    }
                }
            }
        }
        for j in 1..layers {
            if positions[2 * j].1 - positions[2 * j - 2].1
                < (self.hoop[j] / PI).sqrt() + (self.hoop[j - 1] / PI).sqrt()
            {
                violations.push("Adjacent hoop ties overlap".into())
            }
        }
        errors = errors.max(rem.iter().flatten().map(|x| x.abs()).fold(0., f64::max) / scale_in);
        let moment = body.iter().map(|b| dot(b.position, b.force)).sum::<f64>();
        if errors > 1e-6 || (tension + compression - moment).abs() > 1e-6 * moment.abs() {
            violations.push("Member equilibrium or original load moment failed".into())
        }
        for l in loads {
            l.equilibrium_residual = errors;
            if l.strain > c.sc.strain_limit
                || l.utilization
                    .max(l.compression_utilization)
                    .max(l.buckling_utilization)
                    > 1. + 1e-10
            {
                violations.push("Fixed member or winding limit exceeded".into())
            }
        }
        Ok(MechanicalResponse {
            supported: violations.is_empty(),
            violations,
            structures: parts,
            mass,
            stress_integral_j: tension + compression,
            compression,
            tension,
        })
    }
}

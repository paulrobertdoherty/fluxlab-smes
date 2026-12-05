use crate::{em::*, model::*};
use serde::{Deserialize, Serialize};
use std::f64::consts::{PI, TAU};

pub use crate::mechanics::{mass_budget, Loads, Mass};
use crate::mechanics::{BandFormer, BodyLoad, StructuralModel};
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct Constraint {
    pub name: String,
    pub utilization: f64,
    pub headroom: f64,
}
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct Diagnostics {
    pub theoretical_material_wh_kg: f64,
    pub virial_efficiency_k: f64,
    pub crushing_tax_fraction: f64,
    #[serde(default)]
    pub crushing_tax_basis: String,
    pub strain_compatibility_utilization: f64,
    pub conductor_mass_fraction: f64,
    pub structural_mass_fraction: f64,
    pub active_constraints: Vec<Constraint>,
    pub equilibrium_residual: f64,
    pub waterfall: Vec<DensityStage>,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct DensityStage {
    pub name: String,
    pub wh_kg: f64,
}
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct ResultSet {
    #[serde(default)]
    pub model: String,
    #[serde(default)]
    pub coupling: Coupling,
    #[serde(default)]
    pub diagnostics: Diagnostics,
    pub tension_virial_j: f64,
    pub compression_virial_j: f64,
    pub crushing_ratio: f64,
    pub force_balance_index: f64,
    pub violation_score: f64,
    pub major_radial_force_n: f64,
    pub structures: Vec<crate::mechanics::Structure>,
    pub force_samples: Vec<ForceSample>,
    pub paths: Vec<Vec<V3>>,
    pub energy_j: f64,
    pub energy_kwh: f64,
    pub wh_kg: f64,
    pub kwh_m3: f64,
    pub structural_wh_kg: f64,
    pub mass_kg: f64,
    pub mass: Mass,
    pub peak_t: f64,
    pub stray_mt: f64,
    pub tensile_pa: f64,
    pub compressive_pa: f64,
    pub strain: f64,
    pub current_margin: f64,
    pub k: Option<f64>,
    pub virial_index: f64,
    pub virial_j: f64,
    pub virial_residual: f64,
    pub field_energy_j: Option<f64>,
    pub field_residual: Option<f64>,
    pub diameter: f64,
    pub height: f64,
    pub matrix: Vec<Vec<f64>>,
    pub packs: Vec<Pack>,
    pub loads: Vec<Loads>,
    pub mesh_cells: usize,
    pub feasible: bool,
    pub mechanical_supported: bool,
    pub violations: Vec<String>,
    pub level: usize,
}
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct ForceSample {
    pub coil: usize,
    pub position: V3,
    pub force: V3,
    pub inward: bool,
}
fn interval(grid: &[f64], x: f64) -> (usize, f64) {
    let i = grid
        .partition_point(|&u| u <= x)
        .saturating_sub(1)
        .min(grid.len() - 2);
    (i, ((x - grid[i]) / (grid[i + 1] - grid[i])).clamp(0., 1.))
}
pub fn critical_j(m: &Material, br: f64, bz: f64, strain: f64) -> f64 {
    let b = br.hypot(bz);
    let t = m.temperature;
    if t >= m.tc || strain.abs() >= m.strain_limit {
        return 0.;
    }
    let thermal = (1. - (t / m.tc).powi(2)).max(0.);
    if b >= m.bc2 * thermal {
        return 0.;
    }
    let strain_factor = (1. - (strain / m.strain_limit).powi(2)).max(0.);
    if let Some(g) = &m.curve {
        if b > *g.fields.last().unwrap() || t > *g.temperatures.last().unwrap() {
            return 0.;
        }
        let angle = bz.abs().atan2(br.abs()).to_degrees();
        let (i, u) = interval(&g.temperatures, t);
        let (j, v) = interval(&g.fields, b);
        let (k, w) = interval(&g.angles, angle);
        let mut factor = 0.;
        for a in 0..2 {
            for h in 0..2 {
                for d in 0..2 {
                    let idx = ((i + a) * g.fields.len() + j + h) * g.angles.len() + k + d;
                    factor += g.factors[idx] * [1. - u, u][a] * [1. - v, v][h] * [1. - w, w][d]
                }
            }
        }
        return m.je0 * factor * strain_factor;
    }
    let effective = br.hypot(bz / m.anisotropy);
    let reference = 1. - (m.reference_temperature / m.tc).powi(2);
    m.je0 * (thermal / reference).powf(1.5) * (1. - b / (m.bc2 * thermal)).max(0.)
        / (1. + effective / m.b0)
        * strain_factor
}
pub fn envelope(packs: &[Pack], c: &Config) -> (f64, f64, f64) {
    let mut rmax: f64 = 0.;
    let mut lo = f64::INFINITY;
    let mut hi = f64::NEG_INFINITY;
    let mut sphere: f64 = 0.;
    for p in packs {
        if !p.path.is_empty() {
            let w = p.build.hypot(p.height) / 2.;
            for x in &p.path {
                rmax = rmax.max(x[0].hypot(x[1]) + w);
                lo = lo.min(x[2] - w);
                hi = hi.max(x[2] + w);
                sphere = sphere.max(norm(*x) + w);
            }
            continue;
        }
        if let Some([r, _, _]) = p.helix {
            let a = p.radius + p.height.hypot(p.build) / 2. + p.band.max(p.former);
            rmax = rmax.max(r + a);
            hi = hi.max(a);
            lo = lo.min(-a);
            sphere = sphere.max(r + a);
            continue;
        }
        let ro = p.outer() + p.band;
        let axial = p.height / 2.;
        let zproj = axial * p.axis[2].abs() + ro * (1. - p.axis[2] * p.axis[2]).max(0.).sqrt();
        rmax = rmax.max(
            p.center[0].hypot(p.center[1])
                + ro
                + axial * (1. - p.axis[2] * p.axis[2]).max(0.).sqrt(),
        );
        lo = lo.min(p.center[2] - zproj);
        hi = hi.max(p.center[2] + zproj);
        sphere = sphere.max(if p.coaxial() {
            ro.hypot(p.center[2].abs() + axial)
        } else {
            norm(p.center) + ro.hypot(axial)
        });
    }
    for part in crate::mechanics::structures(c, packs) {
        if let Some(ends) = part.link {
            for end in ends {
                rmax = rmax.max(end[0].hypot(end[1]) + part.outer);
                hi = hi.max(end[2] + part.outer);
                lo = lo.min(end[2] - part.outer);
                sphere = sphere.max(norm(end) + part.outer);
            }
            continue;
        }
        hi = hi.max(part.z + part.height / 2.);
        lo = lo.min(part.z - part.height / 2.);
        rmax = rmax.max(part.outer);
        sphere = sphere.max(part.outer.hypot(part.z.abs() + part.height / 2.))
    }
    (2. * rmax, hi - lo, sphere)
}
fn stray_field(mesh: &Mesh, r: f64) -> f64 {
    let n = if mesh.coaxial { 64 } else { 192 };
    let mut peak: f64 = 0.;
    for i in 0..=n {
        let theta = PI * i as f64 / n as f64;
        let phi = if mesh.coaxial {
            0.
        } else {
            2.399963229728653 * i as f64
        };
        peak = peak.max(norm(mesh.field_at([
            r * theta.sin() * phi.cos(),
            r * theta.sin() * phi.sin(),
            r * theta.cos(),
        ])));
    }
    peak * 1000.
}
pub(crate) fn note(issues: &mut Vec<String>, s: &str) {
    if !issues.iter().any(|v| v == s) {
        issues.push(s.to_owned())
    }
}
fn load_case(
    c: &Config,
    packs: &[Pack],
    mesh: &Mesh,
    level: usize,
) -> (Vec<Loads>, Vec<Vec<(f64, f64)>>, Vec<BodyLoad>, f64) {
    let mut loads = vec![Loads::default(); packs.len()];
    let mut samples: Vec<Vec<(f64, f64)>> = vec![vec![]; packs.len()];
    let mut body_loads = Vec::with_capacity(mesh.cells.len());
    let mut major_radial_force_n = 0.;
    let mut endpoint_forces = vec![[0.; 3]; mesh.segments.len()];

    for (i, seg) in mesh.segments.iter().enumerate() {
        if packs[seg.coil].path.is_empty() {
            break;
        }
        let next = if seg.node + 1 == seg.loop_size {
            i - seg.node
        } else {
            i + 1
        };
        let n = (norm(seg.dl) / (2. * seg.core)).ceil().clamp(1., 128.) as usize;
        for j in 0..n {
            for (&x, &w) in crate::em::GX.iter().zip(&crate::em::GW) {
                let t = (j as f64 + (1. + x) / 2.) / n as f64;
                let field =
                    mesh.field_with_core(add(seg.mid, scale(seg.dl, t - 0.5)), Some(seg.core));
                let f = scale(cross(seg.dl, field), seg.amp * w / (2. * n as f64));
                endpoint_forces[i] = add(endpoint_forces[i], scale(f, 1. - t));
                endpoint_forces[next] = add(endpoint_forces[next], scale(f, t));
            }
        }
    }
    for (i, seg) in mesh.segments.iter().enumerate() {
        let p = &packs[seg.coil];
        let l = &mut loads[seg.coil];
        let b = mesh.field_at(seg.mid);
        let rho = seg.mid[0].hypot(seg.mid[1]);
        let er = [seg.mid[0] / rho.max(1e-30), seg.mid[1] / rho.max(1e-30), 0.];
        let minor = sub(seg.mid, scale(er, c.major_radius));
        let normal = scale(minor, 1. / norm(minor).max(1e-30));
        let (position, f) = if p.path.is_empty() {
            (seg.mid, scale(cross(seg.dl, b), seg.amp))
        } else {
            (sub(seg.mid, scale(seg.dl, 0.5)), endpoint_forces[i])
        };
        let fa = dot(f, normal);
        let fr = dot(f, er);
        major_radial_force_n += fr;
        l.outward_n += fa.max(0.);
        l.inward_n += (-fa).max(0.);
        l.axial_n += f[2];
        l.circumferential_n += dot(f, [-er[1], er[0], 0.]);
        l.net_force_n = add(l.net_force_n, f);
        l.torque_nm = add(l.torque_nm, cross(position, f));
        // A uniform circular bundle adds a finite surface self-field estimate.
        let peak = norm(b)
            + MU0 * (p.turns as f64 * p.current).abs() / (TAU * (p.build * p.height / PI).sqrt());
        l.peak_t = l.peak_t.max(peak);
        // Helical tape clocking is unspecified. Check the least favorable
        // field orientation, including every measured angle interpolation knot.
        samples[seg.coil].push((peak, 0.));
        samples[seg.coil].push((0., peak));
        if let Some(curve) = &c.sc.curve {
            for angle in &curve.angles {
                let (sa, ca) = angle.to_radians().sin_cos();
                samples[seg.coil].push((peak * ca, peak * sa));
            }
        }
        body_loads.push(BodyLoad {
            coil: seg.coil,
            position,
            force: f,
            radius: p.radius,
            radial_unit: normal,
            radial_n: fa,
            axial_n: f[2],
            axial_coordinate: seg.mid[2],
            volume_m3: norm(seg.dl) * p.build * p.height,
        });
    }
    for s in &mesh.cells {
        let fields = mesh.cell_fields(s);
        let weight = TAU * s.r * s.amp / fields.len() as f64;
        let n = fields.len();
        let (u, v) = basis(s.axis);
        for (angle, (br, bt, bz)) in fields.into_iter().enumerate() {
            let fr = weight * bz;
            let fz = -weight * br;
            let l = &mut loads[s.owner];
            l.outward_n += fr.max(0.);
            l.inward_n += (-fr).max(0.);
            l.axial_n += if mesh.coaxial { fz * s.axis[2] } else { fz };
            l.peak_t = l.peak_t.max(br.hypot(bz.hypot(bt)));
            let phi = TAU * angle as f64 / n as f64;
            let radial = add(scale(u, phi.cos()), scale(v, phi.sin()));
            let position = add(s.center, scale(radial, s.r));
            if mesh.coaxial {
                l.net_force_n[2] += fz * s.axis[2]
            } else {
                let force = add(scale(radial, fr), scale(s.axis, fz));
                let arm = sub(add(s.center, scale(radial, s.r)), packs[s.owner].center);
                l.net_force_n = add(l.net_force_n, force);
                l.torque_nm = add(l.torque_nm, cross(arm, force));
            }
            body_loads.push(BodyLoad {
                force: add(scale(radial, fr), scale(s.axis, fz)),
                coil: s.owner,
                position,
                radius: s.r,
                axial_coordinate: s.center[2],
                radial_unit: radial,
                radial_n: fr,
                axial_n: if mesh.coaxial { fz * s.axis[2] } else { fz },
                volume_m3: TAU * s.r * s.area / n as f64,
            });
            samples[s.owner].push((br, bz.hypot(bt)))
        }
    }
    // Sample faces as well as cell centres for field/critical-current checks.
    if mesh.coaxial {
        for (i, p) in packs.iter().enumerate() {
            for k in 0..=level * 2 {
                let t = k as f64 / (level * 2) as f64;
                for (r, z) in [
                    (p.radius, p.center[2] + (t - 0.5) * p.height),
                    (p.outer(), p.center[2] + (t - 0.5) * p.height),
                    (p.radius + t * p.build, p.center[2] - p.height / 2.),
                    (p.radius + t * p.build, p.center[2] + p.height / 2.),
                ] {
                    let (br, bz) = mesh.field_rz(r, z);
                    loads[i].peak_t = loads[i].peak_t.max(br.hypot(bz));
                    samples[i].push((br, bz))
                }
            }
        }
    }
    (loads, samples, body_loads, major_radial_force_n)
}
pub fn evaluate(c: &Config, level: usize, integrate: bool) -> Result<ResultSet, String> {
    if crate::shapes::is_spatial(&c.family) {
        evaluate_with(c, level, integrate, &crate::truss::TrussMembraneModel)
    } else {
        evaluate_with(c, level, integrate, &BandFormer)
    }
}

pub fn evaluate_with(
    c: &Config,
    level: usize,
    integrate: bool,
    structural_model: &dyn StructuralModel,
) -> Result<ResultSet, String> {
    if !(1..=10).contains(&level) {
        return Err("Mesh level must be between 1 and 10".into());
    }
    let packs = geometry(c)?;
    let mesh = Mesh::new(&packs, level);
    let matrix = mesh.matrix(&packs);
    let mut failures = vec![];
    if !positive_matrix(&matrix) {
        return Err("Inductance matrix failed its positive-definiteness check".into());
    }
    let energy = 0.5
        * matrix
            .iter()
            .enumerate()
            .map(|(i, row)| {
                row.iter()
                    .enumerate()
                    .map(|(j, m)| packs[i].current * m * packs[j].current)
                    .sum::<f64>()
            })
            .sum::<f64>();
    if !energy.is_finite() || energy <= 0. {
        return Err("Inductive energy outside numerical domain".into());
    }
    let (mut loads, samples, body_loads, major_radial_force_n) = load_case(c, &packs, &mesh, level);
    let mechanical_result = structural_model.solve(c, &packs, &body_loads, &mut loads)?;
    let mechanical = mechanical_result.supported;
    let virial = mechanical_result.stress_integral_j;
    failures.extend(mechanical_result.violations);
    let mut margin = 1.0_f64;
    for (i, p) in packs.iter().enumerate() {
        let l = &loads[i];
        let j = p.turns as f64 * p.current.abs() / (p.build * p.height * c.fill);
        let jc = samples[i]
            .iter()
            .map(|&(br, bz)| critical_j(&c.sc, br, bz, l.strain))
            .fold(f64::INFINITY, f64::min);
        let local = if jc > 0. { 1. - j / jc } else { -1. };
        // The margin is undefined when Ic=0. Use -1 sentinel with a violation.
        if jc == 0. {
            note(
                &mut failures,
                "Operating point outside the critical surface",
            )
        } else if local < 0. {
            note(&mut failures, "Engineering critical current exceeded")
        }
        margin = margin.min(local);
    }
    let tensile = loads.iter().map(|l| l.tensile_pa).fold(0., f64::max);
    let compressive = loads.iter().map(|l| l.compressive_pa).fold(0., f64::max);
    let peak = loads.iter().map(|l| l.peak_t).fold(0., f64::max);
    let strain = loads.iter().map(|l| l.strain).fold(0., f64::max);
    let mass = mechanical_result.mass;
    let total = mass.total();
    let structural = mass.reinforcement + mass.supports;
    let (mut diameter, mut height, mut sphere) = envelope(&packs, c);
    if !packs[0].path.is_empty() {
        let mut lo = f64::INFINITY;
        let mut hi = f64::NEG_INFINITY;
        for p in &packs {
            for v in &p.path {
                let w = p.build.hypot(p.height) / 2.;
                lo = lo.min(v[2] - w);
                hi = hi.max(v[2] + w);
            }
        }
        for m in &mechanical_result.structures {
            if let Some(ends) = m.link {
                for x in ends {
                    diameter = diameter.max(2. * (x[0].hypot(x[1]) + m.outer));
                    sphere = sphere.max(norm(x) + m.outer);
                    lo = lo.min(x[2] - m.outer);
                    hi = hi.max(x[2] + m.outer);
                }
            }
        }
        height = hi - lo;
    }
    let stray = stray_field(&mesh, c.limits.probe_radius);
    if c.limits.probe_radius <= sphere {
        note(&mut failures, "Stray-field sphere must enclose the magnet")
    }
    let kwh = energy / 3.6e6;
    for (fail, label) in [
        (
            c.limits.mass.is_some_and(|x| total > x),
            "Total mass exceeds limit",
        ),
        (
            c.limits.diameter.is_some_and(|x| diameter > x),
            "Diameter exceeds limit",
        ),
        (
            c.limits.height.is_some_and(|x| height > x),
            "Height exceeds limit",
        ),
        (
            c.limits.min_kwh.is_some_and(|x| kwh < x),
            "Storage capacity below minimum",
        ),
        (
            c.limits.stray_mt.is_some_and(|x| stray > x),
            "Sampled stray field exceeds limit",
        ),
    ] {
        if fail {
            note(&mut failures, label)
        }
    }
    let residual = (virial / energy - 1.).abs();
    if mechanical && residual > 0.12 {
        note(&mut failures, "Virial residual exceeds 12%")
    }
    let field = if integrate {
        field_energy(&mesh, &packs)
    } else {
        None
    };
    let field_residual = field.map(|w| (w / energy - 1.).abs());
    if field_residual.is_some_and(|x| x > 0.10) {
        note(&mut failures, "Field-energy residual exceeds 10%")
    }
    let r = &c.reinforcement;
    let s = &c.support;
    let homogeneous = packs
        .iter()
        .all(|p| p.support == *s && p.reinforcement == *r)
        && r == s
        && (r.transverse_young / r.young - 1.).abs() < 1e-8
        && (r.transverse_tensile / r.tensile - 1.).abs() < 1e-8;
    let k = if homogeneous {
        Some(energy * r.density / (structural * (r.tensile / c.safety)))
    } else {
        None
    };
    let mut capacity = 0.;
    for p in &packs {
        if !p.path.is_empty() {
            continue;
        }
        let rr = &p.reinforcement;
        let ss = &p.support;
        let vb = if p.helix.is_some() {
            4. * PI * PI * c.major_radius * p.radius * p.band / packs.len() as f64
        } else {
            PI * ((p.outer() + p.band).powi(2) - p.outer().powi(2)) * p.height
        };
        capacity += vb * rr.tensile;
        if !p.coaxial() {
            let vf = if p.helix.is_some() {
                4. * PI * PI * c.major_radius * p.radius * p.former / packs.len() as f64
            } else {
                PI * (p.radius.powi(2) - (p.radius - p.former).powi(2)) * p.height
            };
            capacity += vf * ss.compressive.min(ss.transverse_compressive)
        }
    }
    for part in &mechanical_result.structures {
        let mat = if part.kind == "sleeve" || part.kind == "bridge" {
            &packs
                .iter()
                .filter(|p| (p.radius - part.outer).abs() < 1e-9)
                .min_by(|a, b| {
                    (a.center[2] - part.z)
                        .abs()
                        .total_cmp(&(b.center[2] - part.z).abs())
                })
                .unwrap()
                .support
        } else {
            s
        };
        capacity += part.mass / mat.density * mat.compressive.min(mat.transverse_compressive)
    }
    if !packs[0].path.is_empty() {
        capacity = mass.reinforcement / r.density * r.tensile
            + mass.supports / s.density * s.compressive.min(s.transverse_compressive);
    }
    let index = energy * c.safety / capacity.max(1e-30);
    let crushing_ratio = -mechanical_result.compression / energy;
    let force_balance_index = loads
        .iter()
        .map(|l| l.force_balance_index)
        .fold(0., f64::max);
    let mut violation_score = (-margin).max(0.)
        + (residual / 0.12 - 1.).max(0.)
        + field_residual.map_or(0., |v| (v / 0.10 - 1.).max(0.));
    for l in &loads {
        violation_score += (l.utilization.max(l.compression_utilization) - 1.).max(0.)
            + (l.buckling_utilization - 1.).max(0.)
            + (l.strain / c.sc.strain_limit - 1.).max(0.)
    }
    for (value, limit) in [
        (total, c.limits.mass),
        (diameter, c.limits.diameter),
        (height, c.limits.height),
        (stray, c.limits.stray_mt),
    ] {
        if let Some(x) = limit {
            violation_score += ((value - x) / x.max(1e-12)).max(0.)
        }
    }
    if let Some(x) = c.limits.min_kwh {
        violation_score += ((x - kwh) / x.max(1e-12)).max(0.)
    }
    if !failures.is_empty() {
        violation_score = violation_score.max(1e-9)
    }
    let mut force_samples = vec![];
    for i in 0..packs.len() {
        let group: Vec<_> = body_loads.iter().filter(|b| b.coil == i).collect();
        for b in group.iter().step_by(group.len().div_ceil(24).max(1)) {
            force_samples.push(ForceSample {
                coil: i,
                position: b.position,
                force: b.force,
                inward: b.radial_n < 0. || b.axial_n.abs() > b.radial_n.abs(),
            })
        }
    }
    let paths = packs
        .iter()
        .filter_map(|p| {
            if !p.path.is_empty() {
                let mut path = p.path.clone();
                path.push(path[0]);
                return Some(path);
            }
            p.helix.map(|v| {
                let n = 48 * v[1] as usize;
                (0..=n)
                    .map(|i| p.point(TAU * i as f64 / n as f64))
                    .collect()
            })
        })
        .collect();
    let material_wh = r.tensile / (c.safety * r.density * 3600.);
    let member_fiber = mechanical_result
        .structures
        .iter()
        .filter(|m| m.kind == "tension tie")
        .map(|m| m.stress_pa * c.safety / c.reinforcement.tensile)
        .fold(0., f64::max);
    let fiber = loads
        .iter()
        .zip(&packs)
        .map(|(l, p)| c.safety * l.fiber_stress_pa / p.reinforcement.tensile)
        .fold(0., f64::max);
    let mut active = vec![];
    let mut constraint = |name: &str, util: f64| {
        active.push(Constraint {
            name: name.into(),
            utilization: util,
            headroom: 1. - util,
        })
    };
    constraint("critical_current", 1. - margin);
    let fiber = fiber.max(member_fiber);
    constraint("band_tension", fiber);
    constraint("conductor_strain", strain / c.sc.strain_limit);
    constraint(
        "structural_stress",
        loads.iter().map(|l| l.utilization).fold(0., f64::max),
    );
    constraint(
        "compression",
        loads
            .iter()
            .map(|l| l.compression_utilization)
            .fold(0., f64::max),
    );
    constraint(
        "former_buckling",
        loads
            .iter()
            .map(|l| l.buckling_utilization)
            .fold(0., f64::max),
    );
    constraint("virial_residual", residual / 0.12);
    if let Some(f) = field_residual {
        constraint("field_energy_residual", f / 0.10);
    }
    for (name, v, lim) in [
        ("mass", total, c.limits.mass),
        ("diameter", diameter, c.limits.diameter),
        ("height", height, c.limits.height),
        ("stray_field", stray, c.limits.stray_mt),
    ] {
        if let Some(limit) = lim {
            constraint(name, v / limit.max(1e-30));
        }
    }
    if let Some(req) = c.limits.min_kwh {
        constraint("minimum_energy", req / kwh);
    }
    let eq = loads
        .iter()
        .map(|l| l.equilibrium_residual)
        .fold(0., f64::max);
    if !packs[0].path.is_empty() {
        constraint("static_equilibrium", eq / 1e-6);
    }
    active.sort_by(|a, b| {
        b.utilization
            .total_cmp(&a.utilization)
            .then(a.name.cmp(&b.name))
    });
    let specific = energy / (3600. * structural.max(1e-30));
    let truss = !packs[0].path.is_empty();
    let compression_mass = if truss {
        mass.supports
    } else {
        // Fraction of each installed load path needed by its compression or
        // external-pressure stability screen. Cubic shell buckling gives the
        // thickness ratio u^(1/3). This is an attribution for shared supports.
        let fractions: Vec<_> = loads
            .iter()
            .map(|l| {
                l.compression_utilization
                    .max(l.buckling_utilization.cbrt())
                    .clamp(0., 1.)
            })
            .collect();
        let largest = fractions.iter().copied().fold(0., f64::max);
        let parts = &mechanical_result.structures;
        let unassigned = (mass.supports - parts.iter().map(|p| p.mass).sum::<f64>()).max(0.);
        unassigned * largest
            + parts
                .iter()
                .map(|part| {
                    let share = part
                        .coil
                        .map(|i| fractions[i])
                        .or_else(|| {
                            if !matches!(part.kind.as_str(), "sleeve" | "bridge") {
                                return None;
                            }
                            packs
                                .iter()
                                .enumerate()
                                .filter(|(_, p)| (p.radius - part.outer).abs() < 1e-9)
                                .min_by(|(_, a), (_, b)| {
                                    (a.center[2] - part.z)
                                        .abs()
                                        .total_cmp(&(b.center[2] - part.z).abs())
                                })
                                .map(|(i, _)| fractions[i])
                        })
                        .unwrap_or(largest);
                    share * part.mass
                })
                .sum::<f64>()
    };
    let diagnostics = Diagnostics {
        crushing_tax_basis: if truss {
            "installed_compression_members"
        } else {
            "support_utilization_estimate"
        }
        .into(),
        theoretical_material_wh_kg: material_wh,
        virial_efficiency_k: specific / material_wh,
        crushing_tax_fraction: compression_mass / structural.max(1e-30),
        strain_compatibility_utilization: fiber,
        conductor_mass_fraction: mass.conductor / total,
        structural_mass_fraction: structural / total,
        active_constraints: active,
        equilibrium_residual: eq,
        waterfall: [
            ("material_allowable", material_wh),
            ("tension_with_crushing", material_wh / (1. + crushing_ratio)),
            ("installed_structure", specific),
            ("magnet_assembly", energy / (3600. * total)),
        ]
        .into_iter()
        .map(|(name, wh_kg)| DensityStage {
            name: name.into(),
            wh_kg,
        })
        .collect(),
    };
    Ok(ResultSet {
        diagnostics,
        model: structural_model.name().into(),
        coupling: c.coupling,
        tension_virial_j: mechanical_result.tension,
        compression_virial_j: mechanical_result.compression,
        crushing_ratio,
        force_balance_index,
        violation_score,
        major_radial_force_n,
        structures: mechanical_result.structures,
        force_samples,
        paths,
        energy_j: energy,
        energy_kwh: kwh,
        wh_kg: energy / (3600. * total),
        kwh_m3: kwh / (PI * (diameter / 2.).powi(2) * height),
        structural_wh_kg: energy / 3600. / structural,
        mass_kg: total,
        mass,
        peak_t: peak,
        stray_mt: stray,
        tensile_pa: tensile,
        compressive_pa: compressive,
        strain,
        current_margin: margin,
        k,
        virial_index: index,
        virial_j: virial,
        virial_residual: residual,
        field_energy_j: field,
        field_residual,
        diameter,
        height,
        matrix,
        packs,
        loads,
        mesh_cells: mesh.cells.len() + mesh.segments.len(),
        feasible: failures.is_empty(),
        mechanical_supported: mechanical,
        violations: failures,
        level,
    })
}

#[derive(Serialize)]
pub struct FieldMap {
    pub lines: Vec<Vec<V3>>,
    pub extent: f64,
    pub n: usize,
    pub vectors: Vec<[f64; 2]>,
    pub magnitude: Vec<f64>,
    pub max_t: f64,
}
pub fn field_map(c: &Config, n: usize) -> Result<FieldMap, String> {
    if !(12..=100).contains(&n) {
        return Err("Field raster size must be 12–100".into());
    }
    let packs = geometry(c)?;
    let mesh = Mesh::new(&packs, 4);
    let (d, _, _) = envelope(&packs, c);
    let extent = (d * 0.83).max(
        packs
            .iter()
            .map(|p| {
                1.45 * (p.center[2].abs()
                    + p.height * 0.5 * p.axis[2].abs()
                    + p.outer() * (1. - p.axis[2].powi(2)).max(0.).sqrt())
            })
            .fold(0., f64::max),
    );
    let mut vectors = Vec::with_capacity(n * n);
    let mut magnitude = Vec::with_capacity(n * n);
    let mut max_t: f64 = 0.;
    for iz in 0..n {
        for ix in 0..n {
            let x = extent * (2. * ix as f64 / (n - 1) as f64 - 1.);
            let z = extent * (2. * iz as f64 / (n - 1) as f64 - 1.);
            let b = mesh.field_at([x, 0., z]);
            magnitude.push(norm(b));
            max_t = max_t.max(norm(b));
            vectors.push([b[0], b[2]])
        }
    }
    let mut lines = vec![];
    for p in &packs {
        let (u, _) = basis(p.axis);
        for f in [0.63, 0.91, 1.12] {
            let seed = if !p.path.is_empty() || p.helix.is_some() {
                add(p.point(0.), [p.build * f, 0., 0.])
            } else {
                add(p.center, scale(u, p.radius * f))
            };
            let step = p.radius.min(c.major_radius) * 0.045;
            let mut line = vec![];
            for sign in [-1., 1.] {
                let mut pos = seed;
                let mut side = vec![];
                for j in 0..180 {
                    let b = mesh.field_at(pos);
                    let mag = norm(b);
                    if mag < 1e-12 {
                        break;
                    }
                    let mid = add(pos, scale(b, sign * step / 2. / mag));
                    let v = mesh.field_at(mid);
                    pos = add(pos, scale(v, sign * step / norm(v).max(1e-20)));
                    if norm(pos) > 2.3 * extent {
                        break;
                    }
                    side.push(pos);
                    if j > 12 && norm(sub(seed, pos)) < step {
                        break;
                    }
                }
                if sign < 0. {
                    side.reverse();
                    line.extend(side);
                    line.push(seed)
                } else {
                    line.extend(side)
                }
            }
            lines.push(line)
        }
    }
    Ok(FieldMap {
        lines,
        extent,
        n,
        vectors,
        magnitude,
        max_t,
    })
}

/// Normal production entry point shared by the API, Wasm and candidate verifier.
pub fn verified_evaluation(c: &Config) -> Result<ResultSet, String> {
    let packs = geometry(c)?;
    let coarse = evaluate(c, screening_level(&packs), false)?;
    verify_after_screen(c, coarse.energy_j)
}
pub(crate) fn screening_level(packs: &[Pack]) -> usize {
    if packs.iter().any(|p| p.current * p.axis[2] < 0.) {
        3
    } else {
        2
    }
}
pub(crate) fn verify_after_screen(c: &Config, coarse_energy: f64) -> Result<ResultSet, String> {
    let fine = evaluate(c, 5, true)?;
    let check_energy = (fine.energy_j / coarse_energy - 1.).abs() > 0.08;
    if check_energy
        || fine.mechanical_supported
            && (fine.current_margin < 0.15
                || fine
                    .loads
                    .iter()
                    .any(|l| l.utilization > 0.85 || l.buckling_utilization > 0.85)
                || fine.strain > 0.85 * c.sc.strain_limit)
    {
        let mut resolved = evaluate(c, 7, true)?;
        for (delta, label) in [
            (
                (resolved.peak_t / fine.peak_t - 1.).abs(),
                "Peak winding field is mesh sensitive",
            ),
            (
                (resolved.energy_j / fine.energy_j - 1.).abs(),
                "Mesh-sensitive energy",
            ),
        ] {
            if delta > 0.08 {
                note(&mut resolved.violations, label);
                resolved.feasible = false;
                resolved.violation_score += delta / 0.08 - 1.;
            }
        }
        return Ok(resolved);
    }
    Ok(fine)
}

/// Size the structure against one cached electromagnetic load case. Structural
/// trials always rebuild the physical load path, mass and overlap checks.
pub fn size_structure(c: &Config, locked: impl Fn(usize, &str) -> bool) -> Result<Config, String> {
    let packs = geometry(c)?;
    if !packs[0].path.is_empty() {
        return Ok(c.clone());
    }
    let level = 7;
    let mesh = Mesh::new(&packs, level);
    let (base, _, body, _) = load_case(c, &packs, &mesh, level);
    let mut seed = c.clone();
    let n = if c.family == "single" { 1 } else { c.count };
    seed.poses.resize_with(n, Pose::default);
    let mut owners = vec![];
    let mut j = 0;
    for i in 0..n {
        owners.push(j);
        if c.family == "concentric" {
            seed.poses[i].radius = Some(packs[j].radius)
        }
        j += 1 + usize::from(c.family == "freeform" && c.mirror_z && seed.poses[i].z > 1e-12);
    }
    let quality = |v: &Config| {
        let ps = geometry(v).ok()?;
        let mut loads = base.clone();
        let response = BandFormer.solve(v, &ps, &body, &mut loads).ok()?;
        if !response.supported {
            return None;
        }
        let severity = loads
            .iter()
            .map(|l| {
                l.utilization
                    .max(l.buckling_utilization)
                    .max(l.strain / c.sc.strain_limit)
            })
            .fold(0., f64::max);
        Some((
            response.violations.is_empty() && severity <= 0.985,
            severity,
            response.mass.total(),
        ))
    };
    let vault = matches!(c.family.as_str(), "helical" | "toroidal") && !locked(0, "former");
    let mut sized = seed.clone();
    if vault {
        sized.former = 0.0002;
    }
    for (i, &j) in owners.iter().enumerate() {
        let p = &packs[j];
        let l = &base[j];
        let v = &mut sized.poses[i];
        let hoop = c.concentration * l.outward_n / (TAU * p.height);
        if !locked(i, "band") {
            v.band = Some(
                (hoop
                    / (p.reinforcement.tensile / c.safety)
                        .min(p.reinforcement.young * p.reinforcement.strain_limit))
                .clamp(0.0002, 1.),
            );
        }
        if !locked(i, "former") {
            let pi = l.inward_n / (TAU * p.radius * p.height);
            let buck = (4. * (1. - p.support.poisson.powi(2)) * c.safety * c.concentration * pi
                / (0.25 * p.support.young.min(p.support.transverse_young)))
            .cbrt();
            v.former = Some((p.radius * buck).max(0.0002).min(0.8 * p.radius).min(1.));
        }
        if !locked(i, "prestress_mpa") {
            v.prestress_mpa = Some(0.);
        }
    }
    if !locked(0, "plate_thickness") {
        sized.plate_thickness = 0.0001;
    }
    let better = |v: &Config, old: &Config| match (quality(v), quality(old)) {
        (Some(a), Some(b)) => {
            if a.0 == b.0 {
                if a.0 {
                    a.2 < b.2
                } else {
                    a.1 < b.1
                }
            } else {
                a.0
            }
        }
        (Some(_), None) => true,
        _ => false,
    };
    let mut best = seed;
    if better(&sized, &best) {
        best = sized.clone();
    }
    // Bracket a feasible point, including configurations originally undersized.
    for _ in 0..6 {
        if quality(&sized).is_some_and(|q| q.0) {
            break;
        }
        for (i, &j) in owners.iter().enumerate() {
            let p = &mut sized.poses[i];
            if !locked(i, "band") {
                p.band = Some((p.band.unwrap_or(c.band) * 2.).max(packs[j].band).min(1.));
            }
            if !locked(i, "former") {
                p.former = Some(
                    (p.former.unwrap_or(c.former) * 2.)
                        .max(packs[j].former)
                        .min(packs[j].radius * 0.85)
                        .min(1.),
                );
            }
        }
        if vault {
            sized.former = (2. * sized.former).max(c.former).min(1.);
        }
        if !locked(0, "plate_thickness") {
            sized.plate_thickness = (2. * sized.plate_thickness).max(c.plate_thickness).min(1.);
        }
        if better(&sized, &best) {
            best = sized.clone();
        }
    }
    // Precompression minimises peak conductor strain near half the energized extension.
    // Actual off-state buckling often makes zero preload lighter. Try both branches.
    let mut pre = best.clone();
    if c.coupling == Coupling::Bonded && c.family != "helical" {
        for (i, &j) in owners
            .iter()
            .enumerate()
            .filter(|(i, _)| !locked(*i, "prestress_mpa"))
        {
            let p = &packs[j];
            let band = pre.poses[i].band.unwrap_or(p.band);
            let inner = c.sc.young * p.build * c.fill
                + p.support.young * pre.poses[i].former.unwrap_or(p.former);
            let extension = c.concentration * (base[j].outward_n - base[j].inward_n).max(0.)
                / (TAU * p.height * (inner + p.reinforcement.young * band));
            pre.poses[i].prestress_mpa =
                Some((0.5 * extension * inner / band * 1e-6).clamp(0., 3000.));
        }
    }
    let plain = best.clone();
    let mut branches = vec![plain.clone()];
    if pre != plain {
        for fraction in [0.25, 0.5, 0.75, 1.] {
            let mut v = pre.clone();
            for i in 0..n {
                if !locked(i, "prestress_mpa") {
                    v.poses[i].prestress_mpa =
                        Some(pre.poses[i].prestress_mpa.unwrap_or(0.) * fraction);
                }
            }
            branches.push(v);
        }
    }
    for mut v in branches {
        if !quality(&v).is_some_and(|q| q.0) {
            continue;
        }
        for field in ["plate_thickness", "vault", "former", "band"] {
            for (i, &j) in owners.iter().enumerate() {
                if locked(i, field)
                    || field == "plate_thickness" && i != 0
                    || field == "vault" && (!vault || i != 0)
                {
                    continue;
                }
                let set = |v: &mut Config, x| match field {
                    "vault" => v.former = x,
                    "band" => v.poses[i].band = Some(x),
                    "former" => v.poses[i].former = Some(x),
                    _ => v.plate_thickness = x,
                };
                let mut lo = if field == "plate_thickness" {
                    0.0001
                } else {
                    0.0002
                };
                let mut hi = match field {
                    "vault" => v.former,
                    "band" => v.poses[i].band.unwrap_or(packs[j].band),
                    "former" => v.poses[i].former.unwrap_or(packs[j].former),
                    _ => v.plate_thickness,
                };
                for iter in 0..=6 {
                    let mid = if iter == 0 { lo } else { (lo * hi).sqrt() };
                    set(&mut v, mid);
                    if quality(&v).is_some_and(|q| q.0) {
                        hi = mid;
                        if iter == 0 {
                            break;
                        }
                    } else {
                        lo = mid;
                    }
                }
                set(&mut v, hi);
            }
        }
        if better(&v, &best) {
            best = v
        }
    }
    Ok(best)
}

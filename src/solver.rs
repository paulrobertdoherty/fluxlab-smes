use crate::{em::*, model::*};
use serde::{Deserialize, Serialize};
use std::f64::consts::{PI, TAU};

pub use crate::mechanics::{mass_budget, Loads, Mass};
use crate::mechanics::{BandFormer, BodyLoad, StructuralModel};
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct ResultSet {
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
pub fn evaluate(c: &Config, level: usize, integrate: bool) -> Result<ResultSet, String> {
    evaluate_with(c, level, integrate, &BandFormer)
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
    let mut loads = vec![Loads::default(); packs.len()];
    let mut samples: Vec<Vec<(f64, f64)>> = vec![vec![]; packs.len()];
    let mut body_loads = Vec::with_capacity(mesh.cells.len());
    let mut major_radial_force_n = 0.;
    for seg in &mesh.segments {
        let p = &packs[seg.coil];
        let l = &mut loads[seg.coil];
        let b = mesh.field_at(seg.mid);
        let rho = seg.mid[0].hypot(seg.mid[1]);
        let er = [seg.mid[0] / rho, seg.mid[1] / rho, 0.];
        let minor = sub(seg.mid, scale(er, c.major_radius));
        let normal = scale(minor, 1. / norm(minor));
        let f = scale(cross(seg.dl, b), seg.amp);
        let fa = dot(f, normal);
        let fr = dot(f, er);
        major_radial_force_n += fr;
        l.outward_n += fa.max(0.);
        l.inward_n += (-fa).max(0.);
        l.axial_n += f[2];
        l.circumferential_n += dot(f, [-er[1], er[0], 0.]);
        l.net_force_n = add(l.net_force_n, f);
        l.torque_nm = add(l.torque_nm, cross(seg.mid, f));
        // A uniform circular bundle adds a finite surface self-field estimate.
        let peak = norm(b) + MU0 * seg.amp.abs() / (TAU * (p.build * p.height / PI).sqrt());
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
            position: seg.mid,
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
    let (diameter, height, sphere) = envelope(&packs, c);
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
    let index = energy * c.safety / capacity;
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
            p.helix.map(|v| {
                let n = 48 * v[1] as usize;
                (0..=n)
                    .map(|i| p.point(TAU * i as f64 / n as f64))
                    .collect()
            })
        })
        .collect();
    Ok(ResultSet {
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
            let seed = if p.helix.is_some() {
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

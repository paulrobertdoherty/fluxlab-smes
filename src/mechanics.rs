//! Replaceable mechanical response to the electromagnetic body-force quadrature.
use crate::{em::hoop, model::*, solver::note};
use serde::{Deserialize, Serialize};
use std::f64::consts::{PI, TAU};
#[derive(Clone, Serialize, Deserialize, Debug, Default)]
pub struct Loads {
    #[serde(default)]
    pub fiber_stress_pa: f64,
    #[serde(default)]
    pub equilibrium_residual: f64,
    pub outward_n: f64,
    pub inward_n: f64,
    pub axial_n: f64,
    #[serde(default)]
    pub axial_tension_n: f64,
    #[serde(default)]
    pub axial_compression_n: f64,
    #[serde(default)]
    pub buckling_utilization: f64,
    pub compression_utilization: f64,
    #[serde(default)]
    pub force_balance_index: f64,
    pub axial_section_n: f64,
    pub circumferential_n: f64,
    pub tensile_pa: f64,
    pub compressive_pa: f64,
    pub strain: f64,
    pub peak_t: f64,
    pub utilization: f64,
    pub net_force_n: V3,
    pub torque_nm: V3,
}
#[derive(Clone, Serialize, Deserialize, Debug, Default)]
pub struct Mass {
    pub conductor: f64,
    pub winding_matrix: f64,
    pub reinforcement: f64,
    pub supports: f64,
    pub auxiliary: f64,
}
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct Structure {
    pub link: Option<[V3; 2]>,
    pub coil: Option<usize>,
    pub kind: String,
    pub inner: f64,
    pub outer: f64,
    pub z: f64,
    pub height: f64,
    pub mass: f64,
    pub stress_pa: f64,
}
fn member(kind: &str, ri: f64, ro: f64, lo: f64, hi: f64, m: &Material) -> Structure {
    Structure {
        kind: kind.into(),
        link: None,
        coil: None,
        inner: ri,
        outer: ro,
        z: (lo + hi) / 2.,
        height: hi - lo,
        mass: PI * (ro * ro - ri * ri) * (hi - lo) * m.density,
        stress_pa: 0.,
    }
}
pub fn structures(c: &Config, packs: &[Pack]) -> Vec<Structure> {
    let mut parts = vec![];
    let mut bores = vec![];
    let plate = needs_plate(packs);
    for p in packs.iter().filter(|p| p.coaxial()) {
        if bores.iter().any(|&r: &f64| (r - p.radius).abs() < 1e-9) {
            continue;
        }
        bores.push(p.radius);
        let mut group: Vec<_> = packs
            .iter()
            .filter(|v| v.coaxial() && (v.radius - p.radius).abs() < 1e-9)
            .collect();
        group.sort_by(|a, b| a.center[2].total_cmp(&b.center[2]));
        for (i, q) in group.iter().enumerate() {
            let lo = q.center[2] - q.height / 2.;
            let hi = lo + q.height;
            parts.push(member(
                "sleeve",
                q.radius - q.former,
                q.radius,
                lo,
                hi,
                &q.support,
            ));
            let next = group
                .get(i + 1)
                .map(|u| u.center[2] - u.height / 2.)
                .unwrap_or(if plate { plate_z(packs) } else { hi });
            if next > hi + 1e-10 {
                parts.push(member(
                    "bridge",
                    q.radius - q.former,
                    q.radius,
                    hi,
                    next,
                    &q.support,
                ))
            }
        }
    }
    if plate {
        let ri = packs
            .iter()
            .map(|p| p.radius - p.former)
            .fold(f64::INFINITY, f64::min);
        let ro = packs.iter().map(|p| p.radius).fold(0., f64::max);
        parts.push(member(
            "plate",
            ri,
            ro,
            plate_z(packs),
            plate_z(packs) + c.plate_thickness,
            &c.support,
        ))
    }
    if c.family == "toroidal" || c.family == "helical" {
        let hel = c.family == "helical";
        let span = packs
            .iter()
            .map(|p| {
                if hel {
                    p.radius + p.build.hypot(p.height) / 2. + p.band.max(p.former)
                } else {
                    p.outer() + p.band
                }
            })
            .fold(0., f64::max);
        let ri = c.major_radius - span;
        parts.push(member("vault", ri - c.former, ri, -span, span, &c.support));
        for sign in [-1., 1.] {
            let z = sign * (span + c.plate_thickness / 2.);
            parts.push(member(
                "diaphragm",
                ri - c.former,
                c.major_radius + span,
                z - c.plate_thickness / 2.,
                z + c.plate_thickness / 2.,
                &c.support,
            ))
        }
        if !hel {
            for (i, p) in packs.iter().enumerate() {
                let phi = TAU * i as f64 / packs.len() as f64;
                let er = [phi.cos(), phi.sin(), 0.];
                let local = p.outer() + p.band;
                // Unequal modules need finite stand-offs to reach the common vault and panels.
                if span - local > 1e-10 {
                    let area = p.height * p.former;
                    let rod = (area / PI).sqrt();
                    for (kind, a, b) in [
                        (
                            "radial strut",
                            scale(er, ri),
                            scale(er, c.major_radius - local),
                        ),
                        (
                            "panel tie",
                            add(scale(er, c.major_radius), [0., 0., local]),
                            add(scale(er, c.major_radius), [0., 0., span]),
                        ),
                        (
                            "panel tie",
                            add(scale(er, c.major_radius), [0., 0., -local]),
                            add(scale(er, c.major_radius), [0., 0., -span]),
                        ),
                    ] {
                        let length = norm(sub(b, a));
                        parts.push(Structure {
                            kind: kind.into(),
                            link: Some([a, b]),
                            coil: Some(i),
                            inner: 0.,
                            outer: rod,
                            height: length,
                            z: (a[2] + b[2]) / 2.,
                            mass: length * area * c.support.density,
                            stress_pa: 0.,
                        });
                    }
                }
            }
        }
    }
    parts
}
pub fn mass_budget(c: &Config, packs: &[Pack]) -> Mass {
    let mut m = Mass {
        auxiliary: c.auxiliary_mass,
        ..Mass::default()
    };
    for p in packs {
        m.conductor += p.volume() * c.fill * c.sc.density;
        m.winding_matrix += p.volume() * (1. - c.fill) * 1500.;
        if !p.path.is_empty() {
            continue;
        }
        if let Some([r, _, _]) = p.helix {
            let area = 4. * PI * PI * r * p.radius / packs.len() as f64;
            m.reinforcement += area * p.band * p.reinforcement.density;
            m.supports += area * p.former * p.support.density
        } else {
            m.reinforcement += PI
                * ((p.outer() + p.band).powi(2) - p.outer().powi(2))
                * p.height
                * p.reinforcement.density;
            if !p.coaxial() {
                m.supports += PI
                    * (p.radius.powi(2) - (p.radius - p.former).powi(2))
                    * p.height
                    * p.support.density
            }
        }
    }
    m.supports += structures(c, packs).iter().map(|s| s.mass).sum::<f64>();
    m
}
impl Mass {
    pub fn total(&self) -> f64 {
        self.conductor + self.winding_matrix + self.reinforcement + self.supports + self.auxiliary
    }
}

/// A ring-integrated load for an axisymmetric pack, or an angular sector in 3D.
/// Dividing the force components by volume gives J×B in the local basis.
pub struct BodyLoad {
    pub force: V3,
    pub coil: usize,
    pub position: V3,
    pub radius: f64,
    pub axial_coordinate: f64,
    pub radial_unit: V3,
    pub radial_n: f64,
    pub axial_n: f64,
    pub volume_m3: f64,
}
pub struct MechanicalResponse {
    pub structures: Vec<Structure>,
    pub compression: f64,
    pub tension: f64,
    pub supported: bool,
    pub stress_integral_j: f64,
    pub mass: Mass,
    pub violations: Vec<String>,
}
pub trait StructuralModel: Sync {
    fn name(&self) -> &'static str {
        "custom"
    }
    fn solve(
        &self,
        c: &Config,
        packs: &[Pack],
        body: &[BodyLoad],
        loads: &mut [Loads],
    ) -> Result<MechanicalResponse, String>;
}

/// Radial and hoop stress at r for a pressure-loaded, cylindrically orthotropic
/// tube under plane stress. The basis is normalized at each wall to avoid overflow.
pub fn lame(ri: f64, ro: f64, r: f64, pi: f64, po: f64, k: f64) -> (f64, f64) {
    let ratio = ri / ro;
    let den = -(2. * k * ratio.ln()).exp_m1();
    let a = (pi * ratio.powf(k + 1.) - po) / den * (r / ro).powf(k - 1.);
    let b = (po * ratio.powf(k - 1.) - pi) / den * (ri / r).powf(k + 1.);
    (a + b, k * (a - b))
}
fn hoop_peak(ri: f64, ro: f64, pi: f64, po: f64, mat: &Material) -> f64 {
    let k = (mat.young / mat.transverse_young).sqrt();
    [ri, ro]
        .into_iter()
        .map(|r| lame(ri, ro, r, pi, po, k).1.abs())
        .fold(0., f64::max)
}
pub struct BandFormer;
impl StructuralModel for BandFormer {
    fn name(&self) -> &'static str {
        "band_former"
    }
    fn solve(
        &self,
        c: &Config,
        packs: &[Pack],
        body: &[BodyLoad],
        loads: &mut [Loads],
    ) -> Result<MechanicalResponse, String> {
        let mut failures = vec![];
        let mut parts = structures(c, packs);
        let mut compression = 0.;
        let mut tension = 0.;
        let mut mechanical = packs.iter().all(Pack::coaxial);
        let tor = c.family == "toroidal" || c.family == "helical";
        if tor {
            mechanical = packs.len() >= 2
                && c.poses.iter().all(|p| {
                    p.x == 0. && p.y == 0. && p.z == 0. && p.tilt == 0. && p.azimuth == 0.
                });
            for b in body {
                let rho = b.position[0].hypot(b.position[1]);
                let radial = [b.position[0] / rho, b.position[1] / rho, 0.];
                for v in [rho * dot(b.force, radial), b.position[2] * b.force[2]] {
                    tension += v.max(0.);
                    compression += v.min(0.)
                }
            }
            let vault_id = parts.iter().position(|p| p.kind == "vault").unwrap();
            let vault = &parts[vault_id];
            let r = vault.outer;
            let span = vault.height;
            let count = packs.len() as f64;
            let mat = &c.support;
            for (i, p) in packs.iter().enumerate() {
                let mut gross = 0.;
                let mut center_load = 0.;
                let mut net_r = 0.;
                let mut net_z = 0.;
                let (mut peak_out, mut peak_in) = (0.0_f64, 0.0_f64);
                let mut tangential = 0.;
                let mut axial = 0.;
                for b in body.iter().filter(|b| b.coil == i) {
                    let rho = b.position[0].hypot(b.position[1]);
                    let radial = [b.position[0] / rho, b.position[1] / rho, 0.];
                    let radial_force = dot(b.force, radial);
                    net_r += radial_force;
                    net_z += b.force[2];
                    peak_out = peak_out.max(b.radial_n / b.volume_m3);
                    peak_in = peak_in.max(-b.radial_n / b.volume_m3);
                    center_load += radial_force.min(0.).abs();
                    axial += b.force[2].abs();
                    tangential += dot(b.force, [-radial[1], radial[0], 0.]).abs();
                    gross += norm(b.force)
                }
                let l = &mut loads[i];
                let sector = TAU * r / count;
                let pressure = center_load / (sector * span);
                let sigma = c.concentration
                    * if c.former / r > 0.15 {
                        hoop_peak(r - c.former, r, 0., pressure, mat)
                    } else {
                        pressure * r / c.former
                    };
                let attachment =
                    (axial + tangential + norm(l.torque_nm) / p.radius) * c.concentration;
                let panel_bend = 6. * attachment * span / (sector * c.plate_thickness.powi(2));
                let shear = 1.5 * attachment / (sector * c.plate_thickness);
                let mut attach_util = 0.0_f64;
                let mut attach_stress = 0.0_f64;
                let mut strut_stability = 0.0_f64;
                if c.family == "toroidal" {
                    let area = p.height * p.former;
                    let bearing = c.concentration * center_load / area;
                    attach_util = (c.safety * bearing / mat.transverse_compressive)
                        .max(c.safety * attachment / (2. * area * mat.shear));
                    attach_stress = bearing;
                    for rod in parts.iter_mut().filter(|s| s.coil == Some(i)) {
                        let load = if rod.kind == "radial strut" {
                            c.concentration * center_load
                        } else {
                            attachment / 2.
                        };
                        rod.stress_pa = load / area;
                        attach_stress = attach_stress.max(rod.stress_pa);
                        attach_util = attach_util
                            .max(c.safety * rod.stress_pa / mat.compressive.min(mat.tensile));
                        let inertia = PI * rod.outer.powi(4) / 4.;
                        let euler =
                            0.25 * PI.powi(2) * mat.transverse_young.min(mat.young) * inertia
                                / rod.height.powi(2);
                        strut_stability = strut_stability.max(c.safety * load / euler);
                    }
                }
                let buckle = 0.25 * mat.transverse_young.min(mat.young)
                    / (4. * (1. - mat.poisson.powi(2)))
                    * (c.former / r).powi(3);
                l.buckling_utilization = (c.safety * pressure / buckle).max(strut_stability);
                l.utilization = c.safety
                    * (sigma / mat.compressive
                        + panel_bend / mat.transverse_tensile
                        + shear / mat.shear);
                l.utilization = l.utilization.max(attach_util);
                l.compression_utilization = c.safety
                    * (sigma / mat.compressive + panel_bend / mat.transverse_compressive)
                        .max(attach_stress / mat.transverse_compressive);
                l.compressive_pa = sigma.max(panel_bend).max(attach_stress);
                l.tensile_pa = panel_bend;
                l.force_balance_index = net_r.hypot(net_z) / gross.max(1e-30);
                if p.helix.is_some() {
                    // One equal-area strip per bundle. Peak normal line load is
                    // spread over the tributary strip width. Use the larger
                    // principal curvature radius for the membrane demand.
                    let area = 4. * PI * PI * c.major_radius * p.radius / count;
                    let path_volume = p.volume();
                    let pressure_out = peak_out * path_volume / area;
                    let pressure_in = peak_in * path_volume / area;
                    let principal_radius = c.major_radius + p.radius;
                    let membrane = c.concentration * pressure_out * principal_radius / p.band;
                    let crushing = c.concentration * pressure_in * principal_radius / p.former;
                    let rf = &p.reinforcement;
                    let sp = &p.support;
                    let membrane_strain = membrane / rf.young.min(rf.transverse_young);
                    let crushing_strain = crushing / sp.young.min(sp.transverse_young);
                    l.strain = if c.coupling == Coupling::Decoupled {
                        c.strand_thickness / (2. * p.radius)
                    } else {
                        membrane_strain.max(crushing_strain)
                    }
                    .max(c.concentration * pressure_in / c.sc.transverse_young);
                    let shell_critical = 0.25
                        * sp.young.min(sp.transverse_young)
                        * (p.former / principal_radius).powi(3)
                        / (4. * (1. - sp.poisson.powi(2)));
                    l.buckling_utilization = l
                        .buckling_utilization
                        .max(c.safety * c.concentration * pressure_in / shell_critical);
                    l.fiber_stress_pa = membrane;
                    l.tensile_pa = l.tensile_pa.max(membrane);
                    l.compressive_pa = l.compressive_pa.max(crushing);
                    l.compression_utilization = l
                        .compression_utilization
                        .max(c.safety * crushing / sp.compressive.min(sp.transverse_compressive));
                    l.utilization = l
                        .utilization
                        .max(c.safety * membrane / rf.tensile.min(rf.transverse_tensile))
                        .max(c.safety * crushing / sp.compressive.min(sp.transverse_compressive))
                        .max(c.safety * c.concentration * pressure_in / c.sc.transverse_compressive)
                        .max(membrane_strain / rf.strain_limit)
                        .max(crushing_strain / sp.strain_limit);
                    if p.prestress_mpa > 0. {
                        mechanical = false;
                        note(&mut failures, "Helical prestress load path is unsupported");
                    }
                }
                parts[vault_id].stress_pa = parts[vault_id].stress_pa.max(sigma);
                for panel in parts.iter_mut().filter(|m| m.kind == "diaphragm") {
                    panel.stress_pa = panel.stress_pa.max(panel_bend)
                }
            }
        } else {
            for b in body {
                let v = b.radius * b.radial_n;
                tension += v.max(0.);
                compression += v.min(0.)
            }
            let mut handled = vec![false; packs.len()];
            let mut reactions = 0.;
            let mut net = 0.;
            let mut gross = 0.;
            for i in 0..packs.len() {
                if handled[i] {
                    continue;
                }
                let ids: Vec<_> = (i..packs.len())
                    .filter(|&j| (packs[j].radius - packs[i].radius).abs() < 1e-9)
                    .collect();
                let mut planes: Vec<_> = body
                    .iter()
                    .filter(|b| ids.contains(&b.coil))
                    .map(|b| (b.axial_coordinate, b.axial_n))
                    .collect();
                planes.sort_by(|a, b| a.0.total_cmp(&b.0));
                let (mut force, mut ft, mut fc) = (0.0_f64, 0.0_f64, 0.0_f64);
                let mut prev = planes[0].0;
                let mut k = 0;
                while k < planes.len() {
                    let z = planes[k].0;
                    let v = force * (z - prev);
                    tension += v.max(0.);
                    compression += v.min(0.);
                    prev = z;
                    while k < planes.len() && (planes[k].0 - z).abs() < 1e-12 {
                        force -= planes[k].1;
                        gross += planes[k].1.abs();
                        k += 1
                    }
                    ft = ft.max(force);
                    fc = fc.max(-force)
                }
                if needs_plate(packs) {
                    let v = force * (plate_z(packs) - prev);
                    tension += v.max(0.);
                    compression += v.min(0.)
                }
                reactions += force.abs();
                net += force;
                for j in ids {
                    handled[j] = true;
                    loads[j].axial_tension_n = ft;
                    loads[j].axial_compression_n = fc;
                    loads[j].axial_section_n = ft.max(fc);
                }
            }
            if net.abs() > 0.008 * gross.max(1e-9) {
                mechanical = false;
                note(
                    &mut failures,
                    "Axial force equilibrium residual exceeds tolerance",
                )
            }
            if let Some(plate) = parts.iter_mut().find(|p| p.kind == "plate") {
                let circ = TAU * plate.inner;
                let f = reactions * 0.5 * c.concentration;
                let bend = 6. * f * (plate.outer - plate.inner) / (circ * plate.height.powi(2));
                let shear = 1.5 * f / (circ * plate.height);
                let bearing =
                    f / (circ * packs.iter().map(|p| p.former).fold(f64::INFINITY, f64::min));
                plate.stress_pa = bend.max(bearing);
                for l in loads.iter_mut() {
                    l.utilization = c.safety
                        * (bend / c.support.transverse_tensile
                            + shear / c.support.shear
                            + bearing / c.support.transverse_compressive);
                    l.compression_utilization =
                        c.safety * (bend + bearing) / c.support.transverse_compressive;
                    l.compressive_pa = plate.stress_pa;
                    l.tensile_pa = bend
                }
            }
        }
        if !mechanical {
            note(&mut failures, "Unsupported three-dimensional load path")
        }
        for (i, p) in packs.iter().enumerate() {
            let l = &mut loads[i];
            if p.helix.is_some() {
                if l.utilization.max(l.compression_utilization) > 1. {
                    note(
                        &mut failures,
                        "Helical shell or attachment allowable exceeded",
                    );
                }
                if l.buckling_utilization > 1. {
                    note(&mut failures, "Former buckling limit exceeded");
                }
                if l.strain >= c.sc.strain_limit {
                    note(&mut failures, "Material strain limit exceeded");
                }
                if p.band.max(p.former) / p.radius > 0.15 {
                    note(
                        &mut failures,
                        "Shell thickness exceeds membrane-model domain",
                    );
                }
                continue;
            }
            let rf = &p.reinforcement;
            let sp = &p.support;
            let preload = p.prestress_mpa * 1e6;
            let scf = c.concentration;
            let p_in = l.inward_n / (TAU * p.radius * p.height) + preload * p.band / p.radius;
            let p_out = l.outward_n / (TAU * p.outer() * p.height);
            let bonded = c.coupling == Coupling::Bonded;
            let winding_stiffness = c.sc.young * p.build * c.fill;
            let stiffness = rf.young * p.band + winding_stiffness + sp.young * p.former;
            let initial = -preload * p.band / (winding_stiffness + sp.young * p.former);
            let extension = scf * (l.outward_n - l.inward_n) / (TAU * p.height * stiffness);
            let band_pressure = if bonded {
                p_out * rf.young * p.band / stiffness
            } else {
                p_out
            };
            let hoop_t =
                scf * (if p.band / p.outer() > 0.15 {
                    hoop_peak(p.outer(), p.outer() + p.band, band_pressure, 0., rf)
                } else {
                    hoop(band_pressure, p.outer(), p.band)
                }) + preload;
            let hoop_c = scf
                * if p.former / p.radius > 0.15 {
                    hoop_peak(p.radius - p.former, p.radius, 0., p_in, sp)
                } else {
                    hoop(p_in, p.radius, p.former)
                };
            l.fiber_stress_pa = hoop_t;
            let tie_area = PI * (p.radius.powi(2) - (p.radius - p.former).powi(2));
            let axial_sigma = scf * l.axial_compression_n / tie_area;
            let axial_tensile = scf * l.axial_tension_n / tie_area;
            let bearing = scf * l.axial_section_n / (PI * (p.outer().powi(2) - p.radius.powi(2)));
            let shear = scf * l.axial_section_n / (TAU * p.radius * p.height * 0.5);
            // Conservative coincident components. For an anisotropic tube, the axial
            // direction is transverse to its circumferential reinforcement.
            let buckling_e = sp.young.min(sp.transverse_young);
            let p_buckle = 0.25 * buckling_e / (4. * (1. - sp.poisson.powi(2)))
                * (p.former / p.radius).powi(3);
            let connected = packs
                .iter()
                .filter(|q| q.coaxial() && (q.radius - p.radius).abs() < 1e-9);
            let low = connected
                .clone()
                .map(|q| q.center[2] - q.height / 2.)
                .fold(p.center[2] - p.height / 2., f64::min);
            let mut high = connected
                .map(|q| q.center[2] + q.height / 2.)
                .fold(p.center[2] + p.height / 2., f64::max);
            if needs_plate(packs) {
                high = high.max(plate_z(packs));
            }
            let second_moment = PI / 4. * (p.radius.powi(4) - (p.radius - p.former).powi(4));
            let euler_load = 0.25 * PI.powi(2) * buckling_e * second_moment / (high - low).powi(2);
            let s_buckle =
                0.25 * buckling_e / (3. * (1. - sp.poisson.powi(2))).sqrt() * p.former / p.radius;
            let band_strain = hoop_t / rf.young;
            let tube_strain = (hoop_c / sp.young + axial_sigma / sp.transverse_young)
                .max(axial_tensile / sp.transverse_young);
            let sf = c.safety;
            let local = (bearing / scf + p_out + p_in) * scf / c.sc.transverse_young;
            let conductor_strain = if bonded {
                (initial + extension)
                    .abs()
                    .max(initial.abs())
                    .max((hoop_t - preload) / rf.young + initial)
            } else {
                c.strand_thickness / (2. * p.radius)
            }
            .max(local)
            .max(axial_tensile / sp.transverse_young);
            if bonded {
                l.utilization = l
                    .utilization
                    .max(sf * c.sc.young * (initial + extension).max(0.) / c.sc.tensile)
                    .max(sf * sp.young * extension.max(0.) / sp.tensile)
                    .max(sf * c.sc.young * initial.abs() / c.sc.compressive);
            }
            l.buckling_utilization = l
                .buckling_utilization
                .max(sf * scf * p_in / p_buckle)
                .max(sf * axial_sigma / s_buckle)
                .max(sf * scf * l.axial_compression_n / euler_load);
            l.compression_utilization = l
                .compression_utilization
                .max(sf * (hoop_c / sp.compressive + axial_sigma / sp.transverse_compressive))
                .max(sf * bearing / c.sc.transverse_compressive);
            let utilization = (sf * hoop_t / rf.tensile)
                .max(
                    sf * (hoop_c / sp.compressive
                        + axial_sigma / sp.transverse_compressive
                        + shear / sp.shear),
                )
                .max(sf * axial_tensile / sp.transverse_tensile)
                .max(sf * bearing / c.sc.transverse_compressive)
                .max(sf * p_out / rf.transverse_compressive)
                .max(sf * scf * p_in / c.sc.transverse_compressive)
                .max(sf * shear / c.sc.shear);
            if utilization
                .max(l.utilization)
                .max(l.compression_utilization)
                > 1.
            {
                note(
                    &mut failures,
                    "Material stress or interface shear allowable exceeded",
                )
            }
            if l.buckling_utilization > 1.
                || sf * scf * p_in > p_buckle
                || sf * axial_sigma > s_buckle
                || sf * scf * l.axial_compression_n > euler_load
            {
                note(&mut failures, "Former buckling limit exceeded")
            }
            if band_strain > rf.strain_limit
                || tube_strain > sp.strain_limit
                || conductor_strain > c.sc.strain_limit
            {
                note(&mut failures, "Material strain limit exceeded")
            }
            l.tensile_pa = l.tensile_pa.max(hoop_t.max(axial_tensile));
            l.compressive_pa = l.compressive_pa.max((hoop_c + axial_sigma).max(bearing));
            l.strain = conductor_strain;
            l.utilization = utilization
                .max(l.utilization)
                .max(l.compression_utilization);
            if !tor {
                l.force_balance_index = l.axial_n.abs().hypot(l.outward_n - l.inward_n)
                    / (l.outward_n
                        + l.inward_n
                        + body
                            .iter()
                            .filter(|b| b.coil == i)
                            .map(|b| b.axial_n.abs())
                            .sum::<f64>())
                    .max(1e-30)
            }
        }
        Ok(MechanicalResponse {
            supported: mechanical,
            stress_integral_j: tension + compression,
            tension,
            compression,
            structures: parts,
            mass: mass_budget(c, packs),
            violations: failures,
        })
    }
}

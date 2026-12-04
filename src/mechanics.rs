//! Replaceable mechanical response to the electromagnetic body-force quadrature.
use crate::{em::hoop, model::*, solver::note};
use serde::{Deserialize, Serialize};
use std::f64::consts::{PI, TAU};
#[derive(Clone, Serialize, Deserialize, Debug, Default)]
pub struct Loads {
    pub outward_n: f64,
    pub inward_n: f64,
    pub axial_n: f64,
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
pub fn mass_budget(c: &Config, packs: &[Pack]) -> Mass {
    let mut mass = Mass {
        auxiliary: c.auxiliary_mass,
        ..Mass::default()
    };
    let mut tubes: Vec<(f64, f64, f64)> = Vec::new();
    for p in packs {
        mass.conductor += p.volume() * c.fill * c.sc.density;
        mass.winding_matrix += p.volume() * (1. - c.fill) * 1500.;
        mass.reinforcement += PI
            * ((p.outer() + c.band).powi(2) - p.outer().powi(2))
            * p.height
            * c.reinforcement.density;
        let low = p.center[2] - p.height / 2.;
        let high = low + p.height;
        if let Some(t) = tubes
            .iter_mut()
            .find(|t| p.coaxial() && (t.0 - p.radius).abs() < 1e-9)
        {
            t.1 = t.1.min(low);
            t.2 = t.2.max(high)
        } else if p.coaxial() {
            tubes.push((p.radius, low, high))
        } else {
            mass.supports += PI
                * (p.radius.powi(2) - (p.radius - c.former).powi(2))
                * p.height
                * c.support.density
        }
    }
    for (r, lo, hi) in tubes {
        mass.supports += PI * (r * r - (r - c.former).powi(2)) * (hi - lo) * c.support.density
    }
    mass
}
impl Mass {
    pub fn total(&self) -> f64 {
        self.conductor + self.winding_matrix + self.reinforcement + self.supports + self.auxiliary
    }
}

/// A ring-integrated load for an axisymmetric pack, or an angular sector in 3D.
/// Dividing the force components by volume gives J×B in the local basis.
pub struct BodyLoad {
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
    pub supported: bool,
    pub stress_integral_j: f64,
    pub mass: Mass,
    pub violations: Vec<String>,
}
pub trait StructuralModel: Sync {
    fn solve(
        &self,
        c: &Config,
        packs: &[Pack],
        body: &[BodyLoad],
        loads: &mut [Loads],
    ) -> Result<MechanicalResponse, String>;
}

pub struct BandFormer;
impl StructuralModel for BandFormer {
    fn solve(
        &self,
        c: &Config,
        packs: &[Pack],
        body: &[BodyLoad],
        loads: &mut [Loads],
    ) -> Result<MechanicalResponse, String> {
        let mut failures = vec![];
        let radial_trace: f64 = body.iter().map(|v| v.radius * v.radial_n).sum();
        let axial: Vec<_> = body
            .iter()
            .map(|v| (v.coil, v.axial_coordinate, v.axial_n))
            .collect();
        let mut mechanical = packs.iter().all(Pack::coaxial);
        if !mechanical {
            note(
                &mut failures,
                "Three-dimensional load transfer requires structural verification",
            )
        }
        // Integrate signed axial section resultants between successive loaded slices.
        // Each continuous former connects packs with the same bore radius.
        let mut axial_trace = 0.;
        let mut handled = vec![false; packs.len()];
        for i in 0..packs.len() {
            if handled[i] {
                continue;
            }
            let ids: Vec<_> = (i..packs.len())
                .filter(|&j| (packs[j].radius - packs[i].radius).abs() < 1e-9)
                .collect();
            let mut planes: Vec<_> = axial
                .iter()
                .filter(|x| ids.contains(&x.0))
                .copied()
                .collect();
            planes.sort_by(|a, b| b.1.total_cmp(&a.1));
            let mut resultant: f64 = 0.;
            let mut max_force: f64 = 0.;
            let mut previous = planes[0].1;
            let mut k = 0;
            while k < planes.len() {
                let z = planes[k].1;
                axial_trace += resultant * (previous - z);
                previous = z;
                while k < planes.len() && (planes[k].1 - z).abs() < 1e-12 {
                    resultant += planes[k].2;
                    k += 1
                }
                max_force = max_force.max(resultant.abs());
            }
            if resultant.abs() > 0.008 * planes.iter().map(|p| p.2.abs()).sum::<f64>().max(1.) {
                mechanical = false;
                note(
                    &mut failures,
                    "Net axial load requires an additional support path",
                )
            }
            for j in ids {
                handled[j] = true;
                loads[j].axial_section_n = max_force
            }
        }
        for (i, p) in packs.iter().enumerate() {
            let l = &mut loads[i];
            let rf = &c.reinforcement;
            let sp = &c.support;
            let preload = c.prestress_mpa * 1e6;
            let scf = c.concentration;
            let p_in = l.inward_n / (TAU * p.radius * p.height) + preload * c.band / p.radius;
            let p_out = l.outward_n / (TAU * p.outer() * p.height);
            let hoop_t = scf * (hoop(p_out, p.outer(), c.band) + preload);
            let hoop_c = scf * hoop(p_in, p.radius, c.former);
            let tie_area = PI * (p.radius.powi(2) - (p.radius - c.former).powi(2));
            let axial_sigma = scf * l.axial_section_n / tie_area;
            let bearing = scf * l.axial_section_n / (PI * (p.outer().powi(2) - p.radius.powi(2)));
            let shear = scf * l.axial_section_n / (TAU * p.radius * p.height * 0.5);
            // Conservative coincident components. For an anisotropic tube, the axial
            // direction is transverse to its circumferential reinforcement.
            let buckling_e = sp.young.min(sp.transverse_young);
            let p_buckle = 0.25 * buckling_e / (4. * (1. - sp.poisson.powi(2)))
                * (c.former / p.radius).powi(3);
            let connected = packs
                .iter()
                .filter(|q| q.coaxial() && (q.radius - p.radius).abs() < 1e-9);
            let low = connected
                .clone()
                .map(|q| q.center[2] - q.height / 2.)
                .fold(p.center[2] - p.height / 2., f64::min);
            let high = connected
                .map(|q| q.center[2] + q.height / 2.)
                .fold(p.center[2] + p.height / 2., f64::max);
            let second_moment = PI / 4. * (p.radius.powi(4) - (p.radius - c.former).powi(4));
            let euler_load = 0.25 * PI.powi(2) * buckling_e * second_moment / (high - low).powi(2);
            let s_buckle =
                0.25 * buckling_e / (3. * (1. - sp.poisson.powi(2))).sqrt() * c.former / p.radius;
            let band_strain = hoop_t / rf.young;
            let tube_strain = hoop_c / sp.young + axial_sigma / sp.transverse_young;
            let conductor_strain = band_strain
                .max(tube_strain)
                .max(bearing / c.sc.transverse_young);
            let sf = c.safety;
            let utilization = (sf * hoop_t / rf.tensile)
                .max(
                    sf * (hoop_c / sp.compressive
                        + axial_sigma / sp.transverse_compressive
                        + shear / sp.shear),
                )
                .max(sf * axial_sigma / sp.transverse_tensile)
                .max(sf * bearing / c.sc.transverse_compressive)
                .max(sf * p_out / rf.transverse_compressive)
                .max(sf * scf * p_in / c.sc.transverse_compressive)
                .max(sf * shear / c.sc.shear);
            if utilization > 1. {
                note(
                    &mut failures,
                    "Material stress or interface shear allowable exceeded",
                )
            }
            if sf * scf * p_in > p_buckle
                || sf * axial_sigma > s_buckle
                || sf * scf * l.axial_section_n > euler_load
            {
                note(&mut failures, "Former buckling limit exceeded")
            }
            if band_strain > rf.strain_limit
                || tube_strain > sp.strain_limit
                || conductor_strain > c.sc.strain_limit
            {
                note(&mut failures, "Material strain limit exceeded")
            }
            if c.band / p.outer() > 0.15 || c.former / p.radius > 0.15 {
                note(
                    &mut failures,
                    "Shell thickness exceeds membrane-model domain",
                )
            }
            l.tensile_pa = hoop_t.max(axial_sigma);
            l.compressive_pa = (hoop_c + axial_sigma).max(bearing);
            l.strain = conductor_strain;
            l.utilization = utilization;
        }
        Ok(MechanicalResponse {
            supported: mechanical,
            stress_integral_j: radial_trace + axial_trace,
            mass: mass_budget(c, packs),
            violations: failures,
        })
    }
}

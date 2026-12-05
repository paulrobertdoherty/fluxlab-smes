//! Published thin-torus reference equations, used only as validation fixtures.
use crate::em::MU0;
pub fn torus_l(major: f64, minor: f64, pitch: f64) -> f64 {
    MU0 * (pitch.powi(2) * (major - (major.powi(2) - minor.powi(2)).sqrt())
        + major * ((8. * major / minor).ln() - 2.))
}
pub fn balanced_pitch(aspect: f64) -> f64 {
    (((8. * aspect).ln() - 1.) / (aspect / (aspect * aspect - 1.).sqrt() - 1.)).sqrt()
}

pub fn helical_fixture(pitch: u32) -> crate::model::Config {
    use crate::model::default_config;
    let mut hel = default_config();
    hel.family = "helical".into();
    hel.count = 6;
    hel.major_radius = 0.9;
    hel.radius = 0.3;
    hel.build = 0.02;
    hel.height = 0.025;
    hel.band = 0.002;
    hel.former = 0.002;
    hel.turns = 30;
    hel.current = 15.;
    hel.prestress_mpa = 0.;
    hel.pitch_number = pitch;
    hel
}

/// Equal radial bore and poloidal aperture area for the circular and D-shaped
/// eight-module fixtures. Current can be rescaled by sqrt(W_target/W).
pub fn contour_fixture(shaped: bool) -> crate::model::Config {
    use crate::{model::*, shapes::Contour};
    let mut c = default_config();
    c.family = "contour_toroid".into();
    c.count = 8;
    c.radius = 0.4;
    c.major_radius = 0.55;
    c.turns = 30;
    c.current = 20.;
    c.build = 0.05;
    c.height = 0.02;
    c.coupling = Coupling::Decoupled;
    let a = if shaped { 0.06 } else { 0. };
    let z = if shaped { 0.07 } else { 0. };
    c.major_radius -= a;
    c.contour = Some(Contour {
        a: [0.4, a, 0., 0.],
        c: [(0.16 - 2. * a * z) / 0.4, z, 0., 0.],
        ..Default::default()
    });
    c
}

#[derive(serde::Serialize, Clone, Debug)]
pub struct Benchmark {
    pub title: &'static str,
    pub group: &'static str,
    pub unit: &'static str,
    pub measured: f64,
    pub expected: f64,
    pub tolerance: f64,
    pub passed: bool,
    pub detail: &'static str,
}
pub fn benchmarks() -> Vec<Benchmark> {
    use crate::{em::*, model::*, solver::*};
    use std::f64::consts::PI;
    let mut rows = vec![];
    let mut put = |title, group, unit, measured: f64, expected: f64, tolerance: f64, detail| {
        rows.push(Benchmark {
            title,
            group,
            unit,
            measured,
            expected,
            tolerance,
            passed: (measured - expected).abs() <= tolerance,
            detail,
        });
    };
    put(
        "Circular loop on axis",
        "Electromagnetics",
        "µT",
        loop_field(0.25, 0., 0.12, 0.).1 * 1e6,
        MU0 * 0.25_f64.powi(2) / (2. * (0.25_f64.powi(2) + 0.12_f64.powi(2)).powf(1.5)) * 1e6,
        1e-8,
        "A 0.25 m loop carrying 1 A, sampled 0.12 m along its axis.",
    );
    put("Coaxial mutual inductance","Electromagnetics","µH",mutual(1.,1.,1.,0.)*1e6,0.49407846308,1e-8,"Two one-turn loops of radius 1 m and axial separation 1 m. Reference from the Maxwell elliptic-integral formula.");
    let mut c = default_config();
    c.family = "single".into();
    c.count = 1;
    c.radius = 0.1;
    c.build = 0.005;
    c.height = 3.;
    c.turns = 900;
    c.current = 15.;
    let p = geometry(&c).unwrap();
    let mesh = Mesh::new(&p, 5);
    let ideal = MU0 * 900_f64.powi(2) * PI * 0.1025_f64.powi(2) / 3. * 1000.;
    put("Long-solenoid inductance","Electromagnetics","mH",mesh.matrix(&p)[0][0]*1000.,ideal,0.08*ideal,"3 m long solenoid, mean radius 0.1025 m. The tolerance includes finite-length and winding-thickness corrections.");
    put(
        "Magnetic pressure",
        "Mechanics",
        "MPa",
        pressure(2.) / 1e6,
        1.591549431,
        1e-8,
        "Vacuum field of 2 T. Magnetic pressure equals B²/(2µ₀).",
    );
    put(
        "Thin-wall hoop stress",
        "Mechanics",
        "MPa",
        hoop(5e6, 0.4, 0.02) / 1e6,
        100.,
        1e-8,
        "A 20 mm wall of radius 0.4 m under 5 MPa uniform pressure.",
    );
    let c = default_config();
    let native = evaluate(&c, 5, true).unwrap();
    let refined = evaluate(&c, 7, false).unwrap();
    put("Exterior field energy","Consistency","kJ",native.field_energy_j.unwrap()/1000.,native.energy_j/1000.,0.10*native.energy_j/1000.,"Whole-space field integration with rational tails versus one half IᵀLI on the baseline assembly.");
    put("Magnetic virial balance","Consistency","kJ",native.virial_j/1000.,native.energy_j/1000.,0.08*native.energy_j/1000.,"Equilibrium section-resultant stress trace versus inductive energy in the baseline assembly.");
    put(
        "Winding mesh refinement",
        "Consistency",
        "kJ",
        native.energy_j / 1000.,
        refined.energy_j / 1000.,
        0.012 * refined.energy_j / 1000.,
        "Compare winding mesh levels 5 and 7 with identical physical current, fill and envelope.",
    );
    let mut c = c;
    c.family = "pancake".into();
    c.count = 7;
    c.radius = 0.105;
    c.build = 0.05;
    c.height = 0.0084;
    c.gap = 0.0086;
    c.turns = 284;
    c.current = 50.;
    c.band = 0.002;
    c.former = 0.002;
    let p = geometry(&c).unwrap();
    let mesh = Mesh::new(&p, 5);
    put("Kozak SMES stack","Published comparison","H",mesh.matrix(&p).iter().flatten().sum(),1.,0.15,"Kozak et al. (2010), Table 1. Seven homogenized double pancakes. Uncertain winding positions dominate the comparison.");
    let pitch = balanced_pitch(3.);
    let h = 1e-5;
    let derivative = (torus_l(3. + h, 1., pitch) - torus_l(3. - h, 1., pitch)) / (2. * h * MU0);
    put("Force-balanced torus derivative","Published comparison","1",derivative,0.,1e-8,"Sato et al. (1998), thin-torus reference for ∂L/∂R at A = 3. Tests the reference equation only.");
    let mut hel = helical_fixture(2);
    let low = evaluate(&hel, 5, false).unwrap();
    hel.pitch_number = 6;
    let near = evaluate(&hel, 5, true).unwrap();
    put("Helical centering force reduction","Helical regression","N/N",near.major_radial_force_n.abs()/low.major_radial_force_n.abs(),0.,0.3,"Force ratio at pitches 6 and 2. Six phased 30-turn bundles at 15 A, R = 0.9 m and a = 0.3 m. This is a numerical trend check against the thin-torus prediction.");
    put("Helical virial residual","Consistency","%",100.*near.virial_residual,0.,12.,"Closed helical segment paths, integrated Lorentz force moments and finite-core inductance.");
    put("Helical field energy","Consistency","%",100.*near.field_residual.unwrap(),0.,10.,"Independent three-dimensional whole-space quadrature compared with helical inductive energy.");
    let sc = database()
        .superconductors
        .iter()
        .find(|m| m.id == "rebco")
        .unwrap();
    put("REBCO perpendicular critical current","Published comparison","A/mm²",critical_j(sc,1.,0.,0.)/1e6,2885.47,0.1,"SP066 tape, 20 K and 1 T normal to the tape, assumed engineering thickness 0.100 mm. Wimbush et al., dataset v3.");
    let circle = verified_evaluation(&contour_fixture(false)).unwrap();
    let mut contour = contour_fixture(true);
    let energy = evaluate(&contour, circle.level, false).unwrap().energy_j;
    contour.current *= (circle.energy_j / energy).sqrt();
    let shaped = verified_evaluation(&contour).unwrap();
    put("Eight-coil D-contour crushing ratio","Shape discovery","ratio",shaped.crushing_ratio/circle.crushing_ratio,0.,0.99,"Ratio to circular coils at equal stored energy, 0.15 m centerline bore radius and equal poloidal aperture area. This measures the selected ground structures.");
    put("Truss station and attachment equilibrium","Shape discovery","relative",shaped.diagnostics.equilibrium_residual,0.,1e-6,"Largest residual over all force nodes and support stations, divided by the largest applied Lorentz component.");
    put(
        "Thick cylindrical band",
        "Mechanics",
        "MPa",
        crate::mechanics::lame(1., 1.3, 1., 12e6, 0., 1.).1 / 1e6,
        12. * (1. + 1.3_f64.powi(2)) / (1.3_f64.powi(2) - 1.),
        1e-9,
        "Inner hoop stress at a thickness-to-bore-radius ratio of 0.3.",
    );
    rows
}

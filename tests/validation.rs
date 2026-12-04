use fluxlab::{em::*, model::*, optimizer::*, solver::*};

fn close(x: f64, y: f64, tol: f64) {
    assert!(
        (x / y - 1.).abs() < tol,
        "measured {x}, reference {y}, tolerance {tol}"
    );
}

#[test]
fn circular_loop_axis_and_refinement() {
    for z in [0., 0.12, 0.8, 10.] {
        close(
            loop_field(0.25, 0., z, 0.).1,
            MU0 * 0.25_f64.powi(2) / (2. * (0.25_f64.powi(2) + z * z).powf(1.5)),
            1e-10,
        );
    }
    let r = 0.37;
    let z = 0.18;
    let a = 0.24;
    let (br, bz) = loop_field(a, r, z, 0.);
    let mut reference = [0.; 2];
    for i in 0..4096 {
        let t = (i as f64 + 0.5) * std::f64::consts::TAU / 4096.;
        let c = t.cos();
        let d = (a * a + r * r - 2. * a * r * c + z * z).powf(1.5);
        reference[0] += MU0 * a * z * c / (8192. * d);
        reference[1] += MU0 * a * (a - r * c) / (8192. * d);
    }
    close(br, reference[0], 1e-9);
    close(bz, reference[1], 1e-9);
}

#[test]
fn coaxial_mutual_reference_and_far_field() {
    // Grover/Maxwell expression for identical 1 m loops, separation 1 m.
    close(mutual(1., 1., 1., 0.), 4.940784630798269e-7, 2e-8);
    close(
        mutual(0.1, 0.1, 100., 0.),
        MU0 * std::f64::consts::PI * 0.1_f64.powi(4) / (2. * 100_f64.powi(3)),
        1e-5,
    );
}
#[test]
fn pressure_and_hoop() {
    close(pressure(2.), 1_591_549.431, 1e-8);
    close(hoop(5e6, 0.4, 0.02), 100e6, 1e-12);
}

#[test]
fn long_solenoid() {
    let mut c = default_config();
    c.family = "single".into();
    c.count = 1;
    c.radius = 0.1;
    c.build = 0.005;
    c.height = 3.;
    c.turns = 900;
    c.current = 15.;
    let coils = geometry(&c).unwrap();
    let mesh = Mesh::new(&coils, 5);
    close(mesh.field_at([0., 0., 0.])[2], MU0 * 900. * 15. / 3., 0.015);
    let l = mesh.matrix(&coils)[0][0];
    close(
        l,
        MU0 * 900_f64.powi(2) * std::f64::consts::PI * (0.1025_f64).powi(2) / 3.,
        0.08,
    );
}

#[test]
fn symmetry_psd_and_reverse_currents() {
    let mut c = default_config();
    c.count = 2;
    let packs = geometry(&c).unwrap();
    let m = Mesh::new(&packs, 4).matrix(&packs);
    close(m[0][1], m[1][0], 1e-14);
    assert!(m[0][0] * m[1][1] > m[0][1].powi(2));
    let e = evaluate(&c, 4, false).unwrap().energy_j;
    c.connection = "opposing".into();
    let reversed = evaluate(&c, 4, false).unwrap().energy_j;
    assert!(reversed > 0. && reversed < e);
}

#[test]
fn energy_integral_virial_and_convergence() {
    let c = default_config();
    let coarse = evaluate(&c, 2, false).unwrap();
    let fine = evaluate(&c, 5, true).unwrap();
    let finer = evaluate(&c, 7, false).unwrap();
    close(fine.energy_j, finer.energy_j, 0.012);
    assert!(
        (fine.energy_j / finer.energy_j - 1.).abs() < (coarse.energy_j / finer.energy_j - 1.).abs()
    );
    close(fine.field_energy_j.unwrap(), fine.energy_j, 0.10);
    close(fine.virial_j, fine.energy_j, 0.08);
    assert!(fine.feasible, "{:?}", fine.violations);
}

#[test]
fn published_kozak_stack() {
    let mut c = default_config();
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
    let packs = geometry(&c).unwrap();
    let mesh = Mesh::new(&packs, 5);
    let l: f64 = mesh.matrix(&packs).iter().flatten().sum();
    close(l, 1., 0.15);
    close(0.5 * l * 50_f64.powi(2), 1250., 0.15);
}

#[test]
fn invalid_inputs_never_enter_archive() {
    let mut c = default_config();
    c.current = 1e6;
    assert!(!evaluate(&c, 3, false).unwrap().feasible);
    c = default_config();
    c.sc.temperature = c.sc.tc;
    assert!(!evaluate(&c, 3, false).unwrap().feasible);
    c = default_config();
    c.band = 0.;
    assert!(geometry(&c).is_err());
    c = default_config();
    c.gap = -0.1;
    assert!(geometry(&c).is_err());
    c = default_config();
    c.support.density = 0.;
    assert!(evaluate(&c, 3, false).is_err());
}
#[test]
fn seeded_search_reproducible() {
    let mut s = default_search();
    s.budget = 8;
    let a = run_search(&s, |_| {}, || false).unwrap();
    let b = run_search(&s, |_| {}, || false).unwrap();
    assert!(!a.candidates.is_empty());
    assert_eq!(
        serde_json::to_string(&a).unwrap(),
        serde_json::to_string(&b).unwrap()
    );
}

#[test]
fn published_force_balance_and_measured_rebco_surface() {
    let b = fluxlab::reference::benchmarks();
    assert!(b.iter().all(|r| r.passed), "{b:#?}");
    let sc = database()
        .superconductors
        .iter()
        .find(|m| m.id == "rebco")
        .unwrap();
    close(critical_j(sc, 0., 1., 0.), 3.94106e9, 2e-5);
    assert_eq!(critical_j(sc, 8.1, 0., 0.), 0.);
    assert_eq!(critical_j(sc, 0.1, 0., sc.strain_limit), 0.);
}
#[test]
fn full_mass_and_geometry_guards() {
    let mut c = default_config();
    let r = evaluate(&c, 4, false).unwrap();
    close(r.mass.total(), r.mass_kg, 1e-12);
    assert!(r.mass.supports > 0. && r.mass.reinforcement > 0. && r.mass.winding_matrix > 0.);
    c.poses = vec![
        Pose::default(),
        Pose {
            z: -c.height - c.gap,
            ..Default::default()
        },
    ];
    assert!(geometry(&c).is_err());
    c = default_config();
    c.limits.mass = Some(1.);
    assert!(!evaluate(&c, 3, false).unwrap().feasible);
    c = default_config();
    c.limits.probe_radius = 0.02;
    assert!(!evaluate(&c, 3, false).unwrap().feasible);
    c = default_config();
    c.support.compressive = 1.;
    assert!(!evaluate(&c, 3, false).unwrap().feasible);
    c = default_config();
    c.family = "toroidal".into();
    c.count = 4;
    let t = evaluate(&c, 2, false).unwrap();
    assert!(!t.feasible && !t.mechanical_supported && t.energy_j > 0.);
}
#[test]
fn invalid_bounds_cancellation_and_empty_archive() {
    let mut s = default_search();
    s.bounds[0].max = -1.;
    assert!(Engine::new(s).is_err());
    let mut s = default_search();
    s.budget = 16;
    assert!(run_search(&s, |_| {}, || true).unwrap().cancelled);
    s.config.limits.mass = Some(1.);
    let r = run_search(&s, |_| {}, || false).unwrap();
    assert!(r.candidates.is_empty() && r.frontier.is_empty() && !r.rejections.is_empty());
}
#[test]
fn homogeneous_k_and_axial_symmetry() {
    let mut c = default_config();
    c.reinforcement = c.support.clone();
    let r = evaluate(&c, 4, false).unwrap();
    close(
        r.k.unwrap(),
        r.energy_j * c.support.density
            / ((r.mass.supports + r.mass.reinforcement) * c.support.tensile / c.safety),
        1e-12,
    );
    let axial: f64 = r.loads.iter().map(|l| l.axial_n).sum();
    assert!(axial.abs() < 1e-6);
}

#[test]
fn toroidal_array_energy_and_net_force_equilibrium() {
    let mut c = default_config();
    c.family = "toroidal".into();
    c.count = 4;
    let r = evaluate(&c, 3, true).unwrap();
    let ratio = r.field_energy_j.unwrap() / r.energy_j;
    assert!(
        (ratio - 1.).abs() < 0.18,
        "3-D whole-space cross-check, ratio {ratio}"
    );
    for k in 0..3 {
        assert!(r.loads.iter().map(|l| l.net_force_n[k]).sum::<f64>().abs() < 1e-4)
    }
    assert!(!r.feasible);
}
#[test]
fn exhaustive_discrete_grid_and_fixed_inputs() {
    let mut s = default_search();
    s.algorithm = "grid".into();
    s.bounds = vec![Bound {
        key: "count".into(),
        min: 2.,
        max: 4.,
        steps: 5,
    }];
    let r = run_search(&s, |_| {}, || false).unwrap();
    assert_eq!(r.evaluated, 3);
    assert!(r
        .candidates
        .iter()
        .all(|v| v.config.turns == s.config.turns));
    s.bounds.clear();
    assert_eq!(run_search(&s, |_| {}, || false).unwrap().evaluated, 1);
}

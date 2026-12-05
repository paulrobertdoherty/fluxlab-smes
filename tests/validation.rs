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
    assert!(
        t.mechanical_supported
            && t.structures
                .iter()
                .any(|m| m.kind == "vault" && m.mass > 0.)
            && t.energy_j > 0.
    );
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

#[test]
fn mirrored_freeform_conversion_and_reversed_axes() {
    let mut c = default_config();
    c.count = 2;
    c.connection = "parallel".into();
    c.poses = vec![
        Pose::default(),
        Pose {
            tilt: 180.,
            ..Default::default()
        },
    ];
    let p = geometry(&c).unwrap();
    assert!(p[1].coaxial());
    let r = evaluate(&c, 5, true).unwrap();
    let f = to_freeform(&c).unwrap();
    let q = evaluate(&f, 5, true).unwrap();
    close(q.energy_j, r.energy_j, 1e-11);
    close(q.mass_kg, r.mass_kg, 1e-11);
    assert!(q.packs[1].current < 0. && r.matrix[0][1] < 0.);
    close(q.loads[0].axial_n, r.loads[0].axial_n, 1e-10);
    let mut f = f;
    f.count = 1;
    f.poses = vec![Pose {
        z: 0.17,
        ..Default::default()
    }];
    f.mirror_z = true;
    f.mirror_reverse = true;
    f.connection = "parallel".into();
    let p = geometry(&f).unwrap();
    assert_eq!(p.len(), 2);
    assert_eq!(p[0].current, c.current / 2.);
    assert_eq!(p[0].current, -p[1].current);
    assert_eq!(p[0].center[2], -p[1].center[2]);
    f.count = 9;
    f.poses.resize(9, f.poses[0].clone());
    assert!(geometry(&f).is_err());
}
fn stepped() -> Config {
    let mut c = default_config();
    c.family = "freeform".into();
    c.count = 2;
    c.current = 90.;
    c.poses = vec![
        Pose {
            z: -0.09,
            ..Default::default()
        },
        Pose {
            radius: Some(0.55),
            z: 0.09,
            ..Default::default()
        },
    ];
    c
}
#[test]
fn stepped_plate_mass_strength_and_absolute_envelope() {
    let mut c = stepped();
    let r = verified_evaluation(&c).unwrap();
    let plate = r.structures.iter().find(|p| p.kind == "plate").unwrap();
    assert!(r.feasible && plate.stress_pa > 10e6);
    close(
        plate.mass,
        std::f64::consts::PI
            * (plate.outer.powi(2) - plate.inner.powi(2))
            * plate.height
            * c.support.density,
        1e-12,
    );
    close(
        r.mass.supports,
        r.structures.iter().map(|s| s.mass).sum(),
        1e-12,
    );
    close(
        r.tension_virial_j + r.compression_virial_j,
        r.virial_j,
        1e-12,
    );
    let mut s = default_search();
    s.config = c.clone();
    s.algorithm = "ga".into();
    s.budget = 1;
    s.bounds.clear();
    s.topology.axial_limit = 0.15;
    assert!(plate.z + plate.height / 2. > s.topology.axial_limit);
    assert_eq!(run_search(&s, |_| {}, || false).unwrap().feasible, 0);
    c.plate_thickness = 0.0002;
    let thin = verified_evaluation(&c).unwrap();
    assert!(!thin.feasible && thin.loads[0].utilization > 1.);
    c.plate_thickness = 0.;
    assert!(geometry(&c).is_err());
}
#[test]
fn signed_axial_resultants_and_buckling() {
    use fluxlab::mechanics::{BandFormer, BodyLoad, Loads, StructuralModel};
    let mut c = default_config();
    c.family = "single".into();
    c.count = 1;
    c.height = 3.;
    c.former = 0.001;
    c.support.transverse_tensile = 1e12;
    let p = geometry(&c).unwrap();
    for sign in [-1., 1.] {
        let body: Vec<_> = [-1., 1.]
            .iter()
            .map(|&z| {
                let f = z * sign * 1e6;
                BodyLoad {
                    coil: 0,
                    position: [c.radius, 0., z],
                    force: [0., 0., f],
                    radius: c.radius,
                    radial_unit: [1., 0., 0.],
                    axial_coordinate: z,
                    axial_n: f,
                    radial_n: 0.,
                    volume_m3: 1.,
                }
            })
            .collect();
        let mut l = vec![Loads::default()];
        let response = BandFormer.solve(&c, &p, &body, &mut l).unwrap();
        assert!(response.supported);
        if sign > 0. {
            assert_eq!(l[0].axial_tension_n, 1e6);
            assert_eq!(l[0].axial_compression_n, 0.);
            assert_eq!(l[0].buckling_utilization, 0.)
        } else {
            assert_eq!(l[0].axial_tension_n, 0.);
            assert_eq!(l[0].axial_compression_n, 1e6);
            assert!(l[0].buckling_utilization > 1.)
        }
    }
}
#[test]
fn coupled_band_preload_in_both_load_states() {
    let mut c = default_config();
    c.family = "single".into();
    c.count = 1;
    let plain = evaluate(&c, 5, false).unwrap();
    c.prestress_mpa = 2.;
    let pre = evaluate(&c, 5, false).unwrap();
    assert!(
        pre.strain < plain.strain
            && pre.loads[0].buckling_utilization > plain.loads[0].buckling_utilization
    );
    c.current = 0.001;
    c.prestress_mpa = 150.;
    let cold = evaluate(&c, 5, false).unwrap();
    assert!(!cold.feasible && cold.loads[0].buckling_utilization > 1.);
}
#[test]
fn helical_centering_virial_and_clearances() {
    let mut c = default_config();
    c.family = "helical".into();
    c.major_radius = 0.9;
    c.radius = 0.3;
    c.build = 0.02;
    c.height = 0.025;
    c.count = 6;
    c.turns = 30;
    c.current = 15.;
    c.band = 0.002;
    c.former = 0.002;
    c.pitch_number = 2;
    let low = evaluate(&c, 5, false).unwrap();
    c.pitch_number = 6;
    let r = verified_evaluation(&c).unwrap();
    assert!(r.feasible && r.virial_residual < 0.12 && r.field_residual.unwrap() < 0.10);
    assert!(
        r.major_radial_force_n.abs() < 0.3 * low.major_radial_force_n.abs()
            && r.force_balance_index > 0.
    );
    assert!(r.paths.len() == 6 && r.mass.supports > 0. && r.mass.reinforcement > 0.);
    c.pitch_number = 0;
    assert!(geometry(&c).is_err());
    c.pitch_number = 25;
    assert!(geometry(&c).is_err());
    c.pitch_number = 6;
    c.build = 1.3;
    assert!(geometry(&c).is_err());
    c.build = 0.02;
    c.former = 0.;
    assert!(geometry(&c).is_err());
}
#[test]
fn unequal_modules_and_unsupported_pose_mass() {
    let mut c = default_config();
    c.family = "toroidal".into();
    c.count = 4;
    c.current = 20.;
    c.poses = vec![Pose {
        radius: Some(0.25),
        turns: Some(840),
        ..Default::default()
    }];
    let r = evaluate(&c, 3, true).unwrap();
    assert!(r.mechanical_supported);
    let ties: Vec<_> = r.structures.iter().filter(|s| s.link.is_some()).collect();
    assert_eq!(ties.len(), 3);
    assert!(ties.iter().all(|s| s.mass > 0. && s.stress_pa > 0.));
    assert!(r.loads[0].utilization != r.loads[1].utilization);
    c.family = "coaxial".into();
    c.poses[0].x = 1.4;
    let r = evaluate(&c, 2, false).unwrap();
    assert!(!r.mechanical_supported && !r.feasible);
    let detached = &r.packs[0];
    let shell = std::f64::consts::PI
        * (detached.radius.powi(2) - (detached.radius - detached.former).powi(2))
        * detached.height
        * detached.support.density;
    close(
        r.mass.supports,
        shell + r.structures.iter().map(|m| m.mass).sum::<f64>(),
        1e-12,
    );
}
fn fixed(key: &str, v: f64) -> Bound {
    Bound {
        key: key.into(),
        min: v,
        max: v,
        steps: 2,
    }
}
#[test]
fn genetic_coordinates_survive_repair_and_archive_replay() {
    let mut s = default_search();
    s.config = stepped();
    s.config.poses[1].radius = None;
    s.config.poses[1].z = s.config.poses[0].z;
    assert!(geometry(&s.config).is_err());
    s.algorithm = "ga".into();
    s.budget = 20;
    s.population = 4;
    s.topology.auto_size = true;
    let mut custom = s.config.support.clone();
    custom.id = "test-custom".into();
    custom.name = "Test custom alloy".into();
    s.materials = vec![custom.clone()];
    s.bounds = vec![
        fixed("family", 6.),
        fixed("connection", 3.),
        fixed("count", 2.),
        fixed("radius", 0.31),
        fixed("pose.0.z", -0.10),
        fixed("pose.1.current", 80.),
        fixed("pose.0.band", 0.014),
        fixed("support_grade", database().structures.len() as f64),
    ];
    for alg in ["ga", "nsga2", "map_elites"] {
        s.algorithm = alg.into();
        let mut e = Engine::new(s.clone()).unwrap();
        let mut inputs = std::collections::BTreeMap::new();
        while e.done < e.total {
            let batch = e
                .propose()
                .into_iter()
                .map(|t| {
                    let conf = s.configure(&t).unwrap();
                    let sc = score(&s, t.clone());
                    assert_eq!(sc.config.as_ref(), Some(&conf));
                    inputs.insert(t.id, conf);
                    sc
                })
                .collect();
            e.accept(batch).unwrap();
        }
        let r = e.report(false);
        assert!(r.feasible > 0);
        let replay = run_search(&s, |_| {}, || false).unwrap();
        assert_eq!(
            serde_json::to_string(&r.archive).unwrap(),
            serde_json::to_string(&replay.archive).unwrap()
        );
        for a in r
            .candidates
            .iter()
            .chain(r.archive.iter().map(|v| &v.candidate))
        {
            assert_eq!(a.config, inputs[&a.id]);
            assert_eq!(a.config.count, 2);
            assert_eq!(a.config.support.id, custom.id);
            let p = geometry(&a.config).unwrap();
            assert_eq!(p[0].radius, 0.31);
            assert_eq!(p[0].center[2], -0.10);
            assert_eq!(p[0].band, 0.014);
            assert_eq!(p[1].current.abs(), 80.);
            close(
                verified_evaluation(&a.config).unwrap().wh_kg,
                a.result.wh_kg,
                1e-10,
            );
        }
        assert!(r.frontier.iter().all(|p| p.config == inputs[&p.id]));
    }
    s.topology.max_coils = 1;
    assert!(s.validate().is_err());
}
#[test]
fn helical_family_and_connection_coordinates() {
    let mut s = default_search();
    s.algorithm = "ga".into();
    s.bounds = vec![
        fixed("family", 7.),
        fixed("connection", 2.),
        fixed("count", 4.),
        fixed("radius", 0.25),
        fixed("height", 0.02),
        fixed("build", 0.017),
        fixed("major_radius", 1.),
        fixed("pitch_number", 3.),
        fixed("current", 60.),
    ];
    let t = Trial {
        id: 0,
        values: s.bounds.iter().map(|b| b.min).collect(),
        genome: Some(to_freeform(&s.config).unwrap()),
    };
    let c = s.configure(&t).unwrap();
    let p = geometry(&c).unwrap();
    assert_eq!(p.len(), 4);
    for pack in p {
        assert_eq!(pack.helix.unwrap()[1], 3.);
        assert_eq!(pack.current, 15.);
        assert_eq!(pack.radius, 0.25);
        assert_eq!(pack.build, 0.017)
    }
}

#[test]
fn genetic_envelopes_keep_independent_dimensions_and_mirror_plane() {
    let mut s = default_search();
    s.config = to_freeform(&s.config).unwrap();
    s.topology.auto_size = false;
    s.bounds = ["radius", "height", "build"]
        .iter()
        .map(|k| Bound {
            key: k.to_string(),
            min: 0.04,
            max: 0.6,
            steps: 4,
        })
        .collect();
    for alg in ["ga", "map_elites"] {
        s.algorithm = alg.into();
        s.population = 128;
        s.budget = 128;
        let mut engine = Engine::new(s.clone()).unwrap();
        let mut changed = [false; 3];
        for t in engine.propose() {
            let c = s.configure(&t).unwrap();
            for (k, key) in ["radius", "height", "build"].iter().enumerate() {
                let dims: Vec<_> = c
                    .poses
                    .iter()
                    .map(|p| match *key {
                        "radius" => p.radius.unwrap_or(c.radius),
                        "height" => p.height.unwrap_or(c.height),
                        _ => p.build.unwrap_or(c.build),
                    })
                    .collect();
                assert!(dims.iter().all(|v| (0.04..=0.6).contains(v)));
                changed[k] |= dims.windows(2).any(|v| (v[0] - v[1]).abs() > 1e-6);
            }
        }
        assert_eq!(changed, [true; 3], "{alg}");
    }
    s.bounds = vec![fixed("radius", 0.32)];
    s.config.count = 2;
    s.config.poses = vec![Pose::default(); 2];
    let t = Trial {
        id: 0,
        values: vec![0.32],
        genome: None,
    };
    let c = s.configure(&t).unwrap();
    assert!(geometry(&c).is_ok());
    assert!((c.poses[0].z + c.poses[1].z).abs() < 1e-12);
    s.config.mirror_z = true;
    for p in &mut s.config.poses {
        p.z = 0.06;
    }
    let ps = geometry(&s.configure(&t).unwrap()).unwrap();
    assert_eq!(ps.len(), 4);
    assert!((ps.iter().map(|p| p.center[2]).sum::<f64>()).abs() < 1e-12);
    s.config.mirror_z = false;
    s.lock_uniform = true;
    let c = s.configure(&t).unwrap();
    assert!(c.poses.iter().all(|p| p.radius.is_none()));
}

#[test]
fn thick_wall_boundary_conditions_and_sizing() {
    use fluxlab::mechanics::lame;
    let p = 12e6;
    close(
        lame(1., 1.000001, 1., p, 0., 1.).1,
        hoop(p, 1., 0.000001),
        1e-5,
    );
    for r in [1., 1.15, 1.3] {
        let (radial, theta) = lame(1., 1.3, r, p, 0., 1.);
        let a = p / (1.3_f64.powi(2) - 1.);
        let b = a * 1.3_f64.powi(2) / r.powi(2);
        assert!((radial - (a - b)).abs() < 1e-6);
        close(theta, a + b, 1e-12);
    }
    for k in [0.5, 2., 8.] {
        close(lame(0.7, 1., 0.7, 3e6, 1e6, k).0, -3e6, 1e-12);
        close(lame(0.7, 1., 1., 3e6, 1e6, k).0, -1e6, 1e-12);
    }
    let mut c = default_config();
    c.current = 90.;
    let v = size_structure(&c, |_, _| false).unwrap();
    assert_eq!(size_structure(&c, |_, _| false).unwrap(), v);
    let r = verified_evaluation(&v).unwrap();
    assert!(r.feasible, "{:?}", r.violations);
    assert!(r.mass_kg < verified_evaluation(&c).unwrap().mass_kg);
    let mut thinner = v.clone();
    let former = thinner.poses[1].former.unwrap();
    thinner.poses[1].former = Some((0.8 * former).max(0.0002));
    assert!(former <= 0.000201 || !evaluate(&thinner, 7, false).unwrap().feasible);
}

#[test]
fn bonded_rebco_strain_and_decoupled_bearing() {
    use fluxlab::mechanics::{BandFormer, BodyLoad, StructuralModel};
    let mut c = default_config();
    c.family = "single".into();
    c.count = 1;
    c.sc = database()
        .superconductors
        .iter()
        .find(|m| m.id == "rebco")
        .unwrap()
        .clone();
    c.reinforcement = database()
        .structures
        .iter()
        .find(|m| m.id == "carbon")
        .unwrap()
        .clone();
    close(c.sc.strain_limit, 0.004, 1e-12);
    let p = geometry(&c).unwrap();
    let stiffness =
        c.sc.young * c.fill * c.build + c.reinforcement.young * c.band + c.support.young * c.former;
    let outward = 0.0041 * std::f64::consts::TAU * c.height * stiffness / c.concentration;
    let body = [BodyLoad {
        force: [outward, 0., 0.],
        coil: 0,
        position: [c.radius, 0., 0.],
        radius: c.radius,
        axial_coordinate: 0.,
        radial_unit: [1., 0., 0.],
        radial_n: outward,
        axial_n: 0.,
        volume_m3: p[0].volume(),
    }];
    let solve = |c: &Config| {
        let mut l = vec![Loads {
            outward_n: outward,
            ..Default::default()
        }];
        let m = BandFormer.solve(c, &p, &body, &mut l).unwrap();
        (m, l.remove(0))
    };
    let (m, b) = solve(&c);
    assert!(m.violations.iter().any(|x| x.contains("strain")));
    close(b.strain, 0.0041, 1e-8);
    c.coupling = Coupling::Decoupled;
    let (_, d) = solve(&c);
    assert!(d.strain < c.sc.strain_limit && d.fiber_stress_pa > b.fiber_stress_pa);
}

fn spatial(family: &str, count: usize) -> Config {
    let mut c = default_config();
    c.family = family.into();
    c.count = count;
    c.radius = 0.4;
    c.major_radius = 1.;
    c.build = 0.03;
    c.height = 0.025;
    c.current = 20.;
    c.turns = 30;
    c.coupling = Coupling::Decoupled;
    c
}
#[test]
fn fourier_loop_and_toroid_match_circular_windings() {
    for (family, legacy, n) in [("curve_3d", "single", 1), ("contour_toroid", "toroidal", 4)] {
        let c = spatial(family, n);
        let mut reference = c.clone();
        reference.family = legacy.into();
        reference.radius -= c.build / 2.;
        let r = verified_evaluation(&c).unwrap();
        let old = evaluate(&reference, 5, false).unwrap();
        assert!(r.feasible, "{:?}", r.violations);
        close(r.energy_j, old.energy_j, 0.055);
        close(r.matrix[0][0], old.matrix[0][0], 0.055);
        assert!(positive_matrix(&r.matrix) && r.diagnostics.equilibrium_residual < 1e-6);
        let moment: f64 = r
            .structures
            .iter()
            .filter(|s| s.kind != "winding beam")
            .map(|s| s.stress_pa * std::f64::consts::PI * s.outer.powi(2) * s.height)
            .sum();
        close(moment, r.virial_j, 1e-8);
        close(moment, r.energy_j, 0.12);
        assert_eq!(r.model, "truss_membrane_lp");
        assert!(r.field_residual.unwrap() < 0.1);
        assert!(r
            .diagnostics
            .active_constraints
            .windows(2)
            .all(|s| s[0].headroom <= s[1].headroom));
    }
}

#[test]
fn fourier_d_contour_crushing_at_equal_bore_and_energy() {
    let base = verified_evaluation(&fluxlab::reference::contour_fixture(false)).unwrap();
    let mut d = fluxlab::reference::contour_fixture(true);
    let energy = evaluate(&d, base.level, false).unwrap().energy_j;
    d.current *= (base.energy_j / energy).sqrt();
    let shaped = verified_evaluation(&d).unwrap();
    assert!(
        base.feasible && shaped.feasible,
        "{:?} {:?}",
        base.violations,
        shaped.violations
    );
    close(shaped.energy_j, base.energy_j, 1e-12);
    assert!(shaped.crushing_ratio < base.crushing_ratio);
}
#[test]
fn spatial_geometry_clearance_curvature_symmetry_and_pitch() {
    use fluxlab::shapes::*;
    let mut c = spatial("curve_3d", 1);
    let mut shape = SpaceCurve::circle(c.radius);
    shape.center = [0.8, 0., 0.3];
    c.curves = vec![shape.clone()];
    c.mirror_z = true;
    c.rotational_symmetry = 2;
    c.connection = "parallel".into();
    let packs = geometry(&c).unwrap();
    assert_eq!(packs.len(), 4);
    close(packs[0].current, c.current / 4., 1e-12);
    c.curves[0].center[2] = 0.;
    assert!(geometry(&c).is_err());
    c.rotational_symmetry = 1;
    c.mirror_z = false;
    c.min_bend_radius = 0.45;
    assert!(geometry(&c).is_err());
    c.min_bend_radius = 0.;
    c.curves[0].v.swap(0, 1);
    assert!(geometry(&c).is_err());
    c.curves = vec![shape];
    c.keep_out.push(KeepOut {
        center: [1.2, 0., 0.3],
        radius: 0.02,
    });
    assert!(geometry(&c).is_err());
    let mut c = spatial("contour_toroid", 2);
    c.pitch_number = 2;
    c.contour = Some(Contour {
        continuous: true,
        alpha: [0.12, 0., 0.],
        ..Contour::circle(0.4)
    });
    let packs = geometry(&c).unwrap();
    let p = &packs[0];
    assert!(norm(sub(p.point(0.), p.point(std::f64::consts::TAU))) < 1e-12);
    assert!(p.path_length() > std::f64::consts::TAU);
}

#[test]
fn replay_implicit_fourier_coordinates_and_verify_a_nonplanar_winding() {
    let mut s = default_search();
    s.config = spatial("curve_3d", 1);
    s.bounds.clear();
    s.algorithm = "cmaes".into();
    let mut engine = Engine::new(s.clone()).unwrap();
    let trial = engine.propose().remove(0);
    let mut c = s.configure(&trial).unwrap();
    assert_eq!(engine.search.configure(&trial).unwrap(), c);
    c.curves[0].u[1][2] = 0.025;
    let r = verified_evaluation(&c).unwrap();
    assert!(r.feasible, "{:?}", r.violations);
    assert!(r.diagnostics.equilibrium_residual < 1e-6);
    close(r.virial_j, r.energy_j, 0.12);
}

#[test]
fn cma_and_tournament_replay_and_large_budgets() {
    for algorithm in ["cmaes", "tournament"] {
        let mut s = default_search();
        s.algorithm = algorithm.into();
        s.budget = 12;
        s.population = 4;
        if algorithm == "tournament" {
            s.families = vec!["freeform".into(), "curve_3d".into()];
            s.config = spatial("curve_3d", 1);
            s.bounds.clear();
        }
        let r = run_search(&s, |_| {}, || false).unwrap();
        let rr = run_search(&s, |_| {}, || false).unwrap();
        assert_eq!(
            serde_json::to_value(&r).unwrap(),
            serde_json::to_value(&rr).unwrap()
        );
        assert_eq!(r.evaluated, 12);
        assert!(!r.candidates.is_empty());
        if algorithm == "tournament" {
            assert_eq!(r.family_champions.len(), 2);
        }
        s.budget = 100_000;
        assert_eq!(Engine::new(s).unwrap().total, 100_000);
    }
}

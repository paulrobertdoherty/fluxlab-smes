use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, f64::consts::PI, sync::OnceLock};

pub type V3 = [f64; 3];
pub fn add(a: V3, b: V3) -> V3 {
    std::array::from_fn(|i| a[i] + b[i])
}
pub fn sub(a: V3, b: V3) -> V3 {
    std::array::from_fn(|i| a[i] - b[i])
}
pub fn scale(a: V3, k: f64) -> V3 {
    a.map(|x| x * k)
}
pub fn dot(a: V3, b: V3) -> f64 {
    a.iter().zip(b).map(|(x, y)| x * y).sum()
}
pub fn norm(a: V3) -> f64 {
    dot(a, a).sqrt()
}

#[derive(Clone, Serialize, Deserialize, Debug, PartialEq)]
pub struct Curve {
    pub temperatures: Vec<f64>,
    pub fields: Vec<f64>,
    pub angles: Vec<f64>,
    pub factors: Vec<f64>,
}
#[derive(Clone, Serialize, Deserialize, Debug, PartialEq)]
#[serde(rename_all = "camelCase")]
pub struct Material {
    pub id: String,
    pub name: String,
    pub density: f64,
    pub tensile: f64,
    pub compressive: f64,
    pub young: f64,
    pub transverse_young: f64,
    pub transverse_tensile: f64,
    pub transverse_compressive: f64,
    pub shear: f64,
    pub poisson: f64,
    pub strain_limit: f64,
    pub alpha: f64,
    #[serde(default)]
    pub temperature: f64,
    #[serde(default)]
    pub tc: f64,
    #[serde(default)]
    pub bc2: f64,
    #[serde(default)]
    pub je0: f64,
    #[serde(default)]
    pub b0: f64,
    #[serde(default)]
    pub anisotropy: f64,
    #[serde(default)]
    pub reference_temperature: f64,
    #[serde(default)]
    pub curve: Option<Curve>,
    #[serde(flatten)]
    pub metadata: BTreeMap<String, serde_json::Value>,
}
#[derive(Deserialize)]
pub struct Database {
    pub superconductors: Vec<Material>,
    pub structures: Vec<Material>,
}
pub fn database() -> &'static Database {
    static DB: OnceLock<Database> = OnceLock::new();
    DB.get_or_init(|| {
        serde_json::from_str(include_str!("../data/materials.json")).expect("material catalog")
    })
}

#[derive(Clone, Serialize, Deserialize, Debug, Default, PartialEq)]
#[serde(default)]
pub struct Pose {
    pub x: f64,
    pub y: f64,
    pub z: f64,
    pub tilt: f64,
    pub azimuth: f64,
    pub reverse: bool,
    pub current: Option<f64>,
    pub radius: Option<f64>,
    pub build: Option<f64>,
    pub turns: Option<u32>,
    pub height: Option<f64>,
    pub band: Option<f64>,
    pub former: Option<f64>,
    pub prestress_mpa: Option<f64>,
    pub reinforcement: Option<Material>,
    pub support: Option<Material>,
}
#[derive(Clone, Serialize, Deserialize, Debug, PartialEq)]
pub struct Limits {
    pub mass: Option<f64>,
    pub diameter: Option<f64>,
    pub height: Option<f64>,
    pub min_kwh: Option<f64>,
    pub stray_mt: Option<f64>,
    pub probe_radius: f64,
}
#[derive(Clone, Copy, Debug, Default, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Coupling {
    #[default]
    Bonded,
    Decoupled,
}
fn one() -> usize {
    1
}
fn strand() -> f64 {
    0.0001
}
#[derive(Clone, Serialize, Deserialize, Debug, PartialEq)]
pub struct Config {
    #[serde(default)]
    pub coupling: Coupling,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub contour: Option<crate::shapes::Contour>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub curves: Vec<crate::shapes::SpaceCurve>,
    #[serde(default = "one")]
    pub rotational_symmetry: usize,
    #[serde(default)]
    pub clearance: f64,
    #[serde(default)]
    pub min_bend_radius: f64,
    #[serde(default = "strand")]
    pub strand_thickness: f64,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub keep_out: Vec<crate::shapes::KeepOut>,
    #[serde(default)]
    pub mirror_z: bool,
    #[serde(default)]
    pub mirror_reverse: bool,
    #[serde(default = "pitch")]
    pub pitch_number: u32,
    #[serde(default = "plate")]
    pub plate_thickness: f64,
    pub family: String,
    pub count: usize,
    pub radius: f64,
    pub build: f64,
    pub height: f64,
    pub gap: f64,
    pub turns: u32,
    pub current: f64,
    pub connection: String,
    pub band: f64,
    pub former: f64,
    pub fill: f64,
    pub prestress_mpa: f64,
    pub auxiliary_mass: f64,
    pub major_radius: f64,
    pub safety: f64,
    pub concentration: f64,
    pub sc: Material,
    pub reinforcement: Material,
    pub support: Material,
    pub limits: Limits,
    #[serde(default)]
    pub poses: Vec<Pose>,
}
fn pitch() -> u32 {
    6
}
fn plate() -> f64 {
    0.012
}
pub fn default_config() -> Config {
    let db = database();
    let select = |items: &[Material], id: &str| items.iter().find(|m| m.id == id).unwrap().clone();
    Config {
        coupling: Default::default(),
        contour: None,
        curves: vec![],
        rotational_symmetry: 1,
        clearance: 0.,
        min_bend_radius: 0.,
        strand_thickness: strand(),
        keep_out: vec![],
        mirror_z: false,
        mirror_reverse: false,
        pitch_number: pitch(),
        plate_thickness: plate(),
        family: "coaxial".into(),
        count: 3,
        radius: 0.32,
        build: 0.075,
        height: 0.105,
        gap: 0.062,
        turns: 640,
        current: 420.,
        connection: "series".into(),
        band: 0.012,
        former: 0.012,
        fill: 0.72,
        prestress_mpa: 0.,
        auxiliary_mass: 0.,
        major_radius: 1.6,
        safety: 1.5,
        concentration: 1.25,
        sc: select(&db.superconductors, "nbti"),
        reinforcement: select(&db.structures, "steel"),
        support: select(&db.structures, "stainless"),
        limits: Limits {
            mass: None,
            diameter: None,
            height: None,
            min_kwh: None,
            stray_mt: None,
            probe_radius: 3.,
        },
        poses: vec![],
    }
}

#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct Pack {
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub path: Vec<V3>,
    #[serde(default)]
    pub bend_radius: f64,
    pub band: f64,
    pub former: f64,
    pub prestress_mpa: f64,
    pub reinforcement: Material,
    pub support: Material,
    pub helix: Option<[f64; 3]>, // major radius, poloidal turns, phase

    pub center: V3,
    pub axis: V3,
    pub radius: f64,
    pub build: f64,
    pub height: f64,
    pub turns: u32,
    pub current: f64,
}
impl Pack {
    pub fn outer(&self) -> f64 {
        self.radius + self.build
    }
    pub fn coaxial(&self) -> bool {
        self.path.is_empty()
            && self.helix.is_none()
            && self.axis[2].abs() > 1. - 1e-12
            && self.center[0].abs() + self.center[1].abs() < 1e-12
    }
    pub fn point(&self, t: f64) -> V3 {
        if !self.path.is_empty() {
            let phase = t.rem_euclid(2. * PI) / (2. * PI) * self.path.len() as f64;
            let i = phase.floor() as usize % self.path.len();
            return add(
                self.path[i],
                scale(
                    sub(self.path[(i + 1) % self.path.len()], self.path[i]),
                    phase.fract(),
                ),
            );
        }
        let [r, n, phase] = self.helix.unwrap();
        let angle = n * t + phase;
        let rho = r + self.radius * angle.cos();
        [rho * t.cos(), rho * t.sin(), self.radius * angle.sin()]
    }
    pub fn path_length(&self) -> f64 {
        if !self.path.is_empty() {
            return self
                .path
                .iter()
                .enumerate()
                .map(|(i, x)| norm(sub(*x, self.path[(i + 1) % self.path.len()])))
                .sum();
        }
        let [r, n, _] = self.helix.unwrap();
        (0..96)
            .map(|i| {
                (r + self.radius * (std::f64::consts::TAU * (i as f64 + 0.5) / 96.).cos())
                    .hypot(n * self.radius)
            })
            .sum::<f64>()
            * std::f64::consts::TAU
            / 96.
    }
    pub fn volume(&self) -> f64 {
        if !self.path.is_empty() || self.helix.is_some() {
            return self.path_length() * self.build * self.height;
        }
        PI * (self.outer().powi(2) - self.radius.powi(2)) * self.height
    }
}

pub fn in_range(x: f64, lo: f64, hi: f64) -> bool {
    x.is_finite() && x >= lo && x <= hi
}
fn valid_material(m: &Material, sc: bool) -> bool {
    let mechanical = in_range(m.density, 1., 40_000.)
        && in_range(m.poisson, -0.9, 0.4999)
        && in_range(m.strain_limit, 1e-6, 0.5)
        && in_range(m.alpha, -1e-3, 1e-3)
        && [
            m.tensile,
            m.compressive,
            m.young,
            m.transverse_young,
            m.transverse_tensile,
            m.transverse_compressive,
            m.shear,
        ]
        .iter()
        .all(|v| in_range(*v, 1., 5e12));
    let electrical = !sc
        || ([m.temperature, m.tc, m.bc2, m.je0, m.b0, m.anisotropy]
            .iter()
            .all(|x| x.is_finite() && *x > 0.)
            && in_range(m.reference_temperature, 0., m.tc - 1e-6));
    let curve = m.curve.as_ref().map_or(true, |c| {
        [&c.temperatures, &c.fields, &c.angles].iter().all(|v| {
            v.len() >= 2
                && v.len() <= 128
                && v.iter().all(|x| x.is_finite())
                && v.windows(2).all(|p| p[0] < p[1])
        }) && c.factors.len() == c.temperatures.len() * c.fields.len() * c.angles.len()
            && c.factors.iter().all(|x| x.is_finite() && *x >= 0.)
    });
    mechanical && electrical && curve
}

pub fn geometry(c: &Config) -> Result<Vec<Pack>, String> {
    if ![
        "single",
        "coaxial",
        "pancake",
        "concentric",
        "opposing",
        "toroidal",
        "helical",
        "curve_3d",
        "contour_toroid",
        "freeform",
    ]
    .contains(&c.family.as_str())
    {
        return Err("Unsupported geometry family".into());
    }
    if !(1..=16).contains(&c.count)
        || c.poses.len() > 16
        || !in_range(c.plate_thickness, 0.0001, 1.)
        || !(1..=24).contains(&c.pitch_number)
        || !(1..=100_000).contains(&c.turns)
        || !in_range(c.radius, 0.01, 10.)
        || !in_range(c.build, 0.001, 2.)
        || !in_range(c.height, 0.001, 10.)
        || !in_range(c.gap, 0., 10.)
        || !in_range(c.current, 0.001, 1e7)
        || !in_range(c.band, 0.0002, 1.)
        || !in_range(c.former, 0.0002, 1.)
        || !in_range(c.fill, 0.05, 0.95)
        || !in_range(c.auxiliary_mass, 0., 1e8)
        || !in_range(c.prestress_mpa, 0., 3000.)
        || !in_range(c.strand_thickness, 1e-6, 0.05)
        || !in_range(c.safety, 1., 10.)
        || !in_range(c.concentration, 1., 10.)
        || !in_range(c.limits.probe_radius, 0.01, 1e4)
        || !in_range(c.major_radius, 0.05, 100.)
    {
        return Err("Geometry or numerical inputs outside the supported bounds".into());
    }
    for v in [
        c.limits.mass,
        c.limits.diameter,
        c.limits.height,
        c.limits.min_kwh,
        c.limits.stray_mt,
    ]
    .into_iter()
    .flatten()
    {
        if !in_range(v, 0., 1e15) {
            return Err("Constraint values must be finite and nonnegative".into());
        }
    }
    if !valid_material(&c.sc, true)
        || !valid_material(&c.reinforcement, false)
        || !valid_material(&c.support, false)
    {
        return Err(
            "Material properties or critical-current curve outside the supported domain".into(),
        );
    }
    if !["series", "parallel", "opposing", "independent"].contains(&c.connection.as_str()) {
        return Err("Unknown electrical connection".into());
    }
    let free = c.family == "freeform";
    let hel = c.family == "helical";
    if free && c.mirror_z && c.poses.iter().any(|p| p.z < 0.) {
        return Err("Mirror primaries must have nonnegative z".into());
    }
    if free && c.poses.len() != c.count {
        return Err("Freeform requires one pose per primary coil".into());
    }
    let twins = if free && c.mirror_z {
        c.poses.iter().filter(|p| p.z > 1e-12).count()
    } else {
        0
    };
    if twins + c.count > 16 {
        return Err("Mirror expansion exceeds 16 coils".into());
    }
    let n = if c.family == "single" { 1 } else { c.count };
    let mut out: Vec<Pack> = Vec::with_capacity(n);
    for i in 0..n {
        let p = c.poses.get(i).cloned().unwrap_or_default();
        if ![p.x, p.y, p.z].iter().all(|v| in_range(*v, -20., 20.))
            || !in_range(p.tilt, -180., 180.)
            || !in_range(p.azimuth, -360., 360.)
        {
            return Err("Invalid coil pose".into());
        }
        let tor = c.family == "toroidal";
        let concentric = c.family == "concentric";
        let phi = i as f64 * 2. * PI / n as f64;
        let theta = (p.tilt + if tor { 90. } else { 0. }).to_radians();
        let az = p.azimuth.to_radians() + if tor { phi + PI / 2. } else { 0. };
        let center = [
            p.x + if tor { c.major_radius * phi.cos() } else { 0. },
            p.y + if tor { c.major_radius * phi.sin() } else { 0. },
            p.z + if tor || concentric || free || hel || crate::shapes::is_spatial(&c.family) {
                0.
            } else {
                (i as f64 - (n - 1) as f64 / 2.) * (c.height + c.gap)
            },
        ];
        let radius = p.radius.unwrap_or(
            c.radius
                + if concentric {
                    i as f64 * (c.build + c.band + c.former + c.gap)
                } else {
                    0.
                },
        );
        let sign = if (p.reverse as u8
            + ((c.family == "opposing" || c.connection == "opposing") && i % 2 == 1) as u8)
            % 2
            == 1
        {
            -1.
        } else {
            1.
        };
        let current = sign
            * match c.connection.as_str() {
                "parallel" => c.current / (n + twins) as f64,
                "independent" => p.current.unwrap_or(c.current),
                _ => c.current,
            };
        if crate::shapes::is_spatial(&c.family)
            && (norm(center) > 1e-12 || p.tilt != 0. || p.azimuth != 0.)
        {
            return Err("Specify spatial positions in the Fourier coefficients".into());
        }
        let coil = Pack {
            path: vec![],
            bend_radius: 0.,
            band: p.band.unwrap_or(c.band),
            former: p.former.unwrap_or(c.former),
            prestress_mpa: p.prestress_mpa.unwrap_or(c.prestress_mpa),
            reinforcement: p.reinforcement.unwrap_or_else(|| c.reinforcement.clone()),
            support: p.support.unwrap_or_else(|| c.support.clone()),
            helix: hel.then_some([c.major_radius, c.pitch_number as f64, phi]),
            center,
            axis: [theta.sin() * az.cos(), theta.sin() * az.sin(), theta.cos()],
            radius,
            build: p.build.unwrap_or(c.build),
            height: p.height.unwrap_or(c.height),
            turns: p.turns.unwrap_or(c.turns),
            current,
        };
        if !valid_material(&coil.reinforcement, false)
            || !valid_material(&coil.support, false)
            || !in_range(coil.prestress_mpa, 0., 3000.)
            || !in_range(coil.height, 0.001, 10.)
            || !in_range(coil.band, 0.0002, 1.)
            || !in_range(coil.former, 0.0002, 1.)
            || !in_range(radius, coil.former + 0.001, 25.)
            || !in_range(coil.build, 0.001, 2.)
            || !(1..=100_000).contains(&coil.turns)
            || !in_range(current.abs(), 0.00001, 1e7)
        {
            return Err("Invalid winding or former dimensions, turns or current".into());
        }
        if free && !coil.coaxial() {
            return Err("Freeform requires coaxial poses".into());
        }
        if hel
            && (norm(center) > 1e-12
                || p.tilt != 0.
                || p.azimuth != 0.
                || p.radius.is_some_and(|r| r != c.radius)
                || c.major_radius
                    <= radius
                        + coil.build.hypot(coil.height) / 2.
                        + coil.band.max(coil.former)
                        + c.former)
        {
            return Err("Invalid common torus or inner shell clearance".into());
        }
        out.push(coil.clone());
        if free && c.mirror_z && p.z > 1e-12 {
            let mut twin = coil.clone();
            twin.center[2] = -p.z;
            if c.mirror_reverse {
                twin.current *= -1.
            }
            out.push(twin)
        }
    }
    if crate::shapes::is_spatial(&c.family) {
        return crate::shapes::expand(c, out);
    }
    if c.family == "toroidal"
        && out
            .iter()
            .any(|p| c.major_radius <= p.outer() + p.band + c.former)
    {
        return Err("Insufficient bucking cylinder clearance".into());
    }
    if hel {
        // Lower bound on centerline separation between different phase bundles
        // or successive poloidal revolutions. Bound each sampled angular interval.
        let r = c.radius;
        let big = c.major_radius;
        let k = c.pitch_number as f64;
        let width = out
            .iter()
            .map(|p| p.build.hypot(p.height) + 2. * p.band.max(p.former))
            .fold(0., f64::max);
        let step = PI / (128. * k);
        let speed = (big + r).hypot(k * r);
        for phase in 0..n {
            for i in 0..=(PI / step).ceil() as usize {
                let dt = i as f64 * step;
                if phase == 0 && dt < PI / k {
                    continue;
                }
                let da = k * dt - 2. * PI * phase as f64 / n as f64;
                let bound = 2. * ((big - r) * (dt / 2.).sin()).hypot(r * (da / 2.).sin().abs())
                    - speed * step / 2.;
                if bound < width {
                    return Err("Helical bundle clearance is insufficient".into());
                }
            }
        }
        return Ok(out);
    }
    for (i, coil) in out.iter().enumerate() {
        for q in &out[..i] {
            let separated = if coil.coaxial() && q.coaxial() {
                (coil.center[2] - q.center[2]).abs() >= (coil.height + q.height) / 2. - 1e-10
                    || coil.radius - coil.former >= q.outer() + q.band - 1e-10
                    || q.radius - q.former >= coil.outer() + coil.band - 1e-10
            } else {
                norm(sub(coil.center, q.center))
                    >= (coil.outer() + coil.band).hypot(coil.height / 2.)
                        + (q.outer() + q.band).hypot(q.height / 2.)
            };
            if !separated {
                return Err("Winding or structural envelopes intersect".into());
            }
        }
    }
    // A former bridging an axial gap can intersect a third, differently sized
    // winding even when every pair of winding packs is disjoint.
    for p in out.iter().filter(|p| p.coaxial()) {
        let connected = out
            .iter()
            .filter(|q| q.coaxial() && (q.radius - p.radius).abs() < 1e-9);
        let lo = connected
            .clone()
            .map(|q| q.center[2] - q.height / 2.)
            .fold(f64::INFINITY, f64::min);
        let mut hi = connected
            .map(|q| q.center[2] + q.height / 2.)
            .fold(f64::NEG_INFINITY, f64::max);
        if needs_plate(&out) {
            hi = plate_z(&out);
        }
        for q in out
            .iter()
            .filter(|q| q.coaxial() && (q.radius - p.radius).abs() >= 1e-9)
        {
            if q.center[2] + q.height / 2. > lo + 1e-10
                && q.center[2] - q.height / 2. < hi - 1e-10
                && q.outer() + q.band > p.radius - p.former + 1e-10
                && q.radius - q.former < p.radius - 1e-10
            {
                return Err("Continuous former intersects a neighbouring load path".into());
            }
        }
    }
    Ok(out)
}

/// The common plate takes reactions from sleeves terminating at its lower face.
pub fn needs_plate(p: &[Pack]) -> bool {
    p.iter().all(Pack::coaxial) && p.iter().any(|q| (q.radius - p[0].radius).abs() > 1e-9)
}
pub fn plate_z(p: &[Pack]) -> f64 {
    p.iter()
        .map(|q| q.center[2] + q.height / 2.)
        .fold(f64::NEG_INFINITY, f64::max)
}
pub fn to_freeform(c: &Config) -> Result<Config, String> {
    let packs = geometry(c)?;
    if !packs.iter().all(Pack::coaxial) {
        return Err("Conversion requires coaxial packs".into());
    }
    let mut v = c.clone();
    v.family = "freeform".into();
    v.connection = "independent".into();
    v.count = packs.len();
    v.mirror_z = false;
    v.poses = packs
        .iter()
        .map(|p| Pose {
            z: p.center[2],
            radius: Some(p.radius),
            build: Some(p.build),
            height: Some(p.height),
            turns: Some(p.turns),
            current: Some(p.current.abs()),
            reverse: p.current * p.axis[2] < 0.,
            band: Some(p.band),
            former: Some(p.former),
            prestress_mpa: Some(p.prestress_mpa),
            support: Some(p.support.clone()),
            reinforcement: Some(p.reinforcement.clone()),
            ..Pose::default()
        })
        .collect();
    Ok(v)
}

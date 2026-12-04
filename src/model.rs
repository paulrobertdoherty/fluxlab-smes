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
#[derive(Clone, Serialize, Deserialize, Debug, PartialEq)]
pub struct Config {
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
pub fn default_config() -> Config {
    let db = database();
    let select = |items: &[Material], id: &str| items.iter().find(|m| m.id == id).unwrap().clone();
    Config {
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
        self.axis[2] > 1. - 1e-12 && self.center[0].abs() + self.center[1].abs() < 1e-12
    }
    pub fn volume(&self) -> f64 {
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
    ]
    .contains(&c.family.as_str())
    {
        return Err("Unsupported geometry family".into());
    }
    if !(1..=12).contains(&c.count)
        || c.poses.len() > 12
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
            p.z + if tor || concentric {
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
                "parallel" => c.current / n as f64,
                "independent" => p.current.unwrap_or(c.current),
                _ => c.current,
            };
        let coil = Pack {
            center,
            axis: [theta.sin() * az.cos(), theta.sin() * az.sin(), theta.cos()],
            radius,
            build: p.build.unwrap_or(c.build),
            height: c.height,
            turns: p.turns.unwrap_or(c.turns),
            current,
        };
        if !in_range(radius, c.former + 0.001, 25.)
            || !in_range(coil.build, 0.001, 2.)
            || !(1..=100_000).contains(&coil.turns)
            || !in_range(current.abs(), 0.00001, 1e7)
        {
            return Err("Invalid winding or former dimensions, turns or current".into());
        }
        for q in &out {
            let separated = if coil.coaxial() && q.coaxial() {
                (coil.center[2] - q.center[2]).abs() >= (coil.height + q.height) / 2. - 1e-10
                    || coil.radius - c.former >= q.outer() + c.band - 1e-10
                    || q.radius - c.former >= coil.outer() + c.band - 1e-10
            } else {
                // A conservative circumsphere test for the general-pose field model.
                norm(sub(coil.center, q.center))
                    >= (coil.outer() + c.band).hypot(coil.height / 2.)
                        + (q.outer() + c.band).hypot(q.height / 2.)
            };
            if !separated {
                return Err("Winding or structural envelopes intersect".into());
            }
        }
        out.push(coil);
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
        let hi = connected
            .map(|q| q.center[2] + q.height / 2.)
            .fold(f64::NEG_INFINITY, f64::max);
        for q in out
            .iter()
            .filter(|q| q.coaxial() && (q.radius - p.radius).abs() >= 1e-9)
        {
            if q.center[2] + q.height / 2. > lo + 1e-10
                && q.center[2] - q.height / 2. < hi - 1e-10
                && q.outer() + c.band > p.radius - c.former + 1e-10
                && q.radius - c.former < p.radius - 1e-10
            {
                return Err("Continuous former intersects a neighbouring load path".into());
            }
        }
    }
    Ok(out)
}

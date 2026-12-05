use crate::{model::*, solver::*};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct Bound {
    pub key: String,
    pub min: f64,
    pub max: f64,
    #[serde(default = "steps")]
    pub steps: u32,
}
fn steps() -> u32 {
    5
}
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct Search {
    #[serde(default = "default_top_k")]
    pub top_k: usize,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub auto_size: Option<bool>,
    #[serde(default)]
    pub lock_uniform: bool,
    #[serde(default)]
    pub families: Vec<String>,
    #[serde(default)]
    pub topology: Topology,
    #[serde(default = "default_goal")]
    pub goal: String,
    #[serde(default)]
    pub population: usize,
    pub config: Config,
    pub bounds: Vec<Bound>,
    pub seed: u32,
    pub budget: usize,
    pub algorithm: String,
    #[serde(default)]
    pub materials: Vec<Material>,
}
fn default_top_k() -> usize {
    8
}
fn default_goal() -> String {
    "wh_kg".into()
}
#[derive(Clone, Serialize, Deserialize, Debug)]
#[serde(default)]
pub struct Topology {
    pub min_coils: usize,
    pub max_coils: usize,
    pub radial_limit: f64,
    pub axial_limit: f64,
    pub auto_size: bool,
}
impl Default for Topology {
    fn default() -> Self {
        Self {
            min_coils: 1,
            max_coils: 16,
            radial_limit: 20.,
            axial_limit: 20.,
            auto_size: true,
        }
    }
}
pub fn default_search() -> Search {
    Search {
        top_k: default_top_k(),
        auto_size: None,
        lock_uniform: false,
        families: vec![],
        config: default_config(),
        topology: Topology::default(),
        goal: default_goal(),
        population: 0,
        seed: 42,
        budget: 64,
        algorithm: "de".into(),
        materials: vec![],
        bounds: [
            ("radius", 0.25, 0.45),
            ("build", 0.045, 0.12),
            ("current", 300., 720.),
            ("turns", 450., 900.),
        ]
        .into_iter()
        .map(|(k, min, max)| Bound {
            key: k.into(),
            min,
            max,
            steps: 5,
        })
        .collect(),
    }
}
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct Trial {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub genome: Option<Config>,
    pub id: usize,
    pub values: Vec<f64>,
}
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct Scored {
    pub config: Option<Config>,
    pub violation_score: f64,
    pub trial: Trial,
    pub result: Option<ResultSet>,
    pub reason: Option<String>,
    pub fitness: f64,
}
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct Candidate {
    pub id: usize,
    pub config: Config,
    pub result: ResultSet,
    pub values: Vec<f64>,
}
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct FrontierPoint {
    pub config: Config,
    pub crushing_ratio: f64,
    pub k: Option<f64>,
    pub id: usize,
    pub wh_kg: f64,
    pub energy_kwh: f64,
    pub mass_kg: f64,
    pub stray_mt: f64,
    pub values: Vec<f64>,
}
#[derive(Clone, Serialize, Deserialize, Debug, Default)]
pub struct Progress {
    pub best_fitness: Option<f64>,
    pub coverage: usize,
    pub evaluated: usize,
    pub total: usize,
    pub feasible: usize,
    pub best: Option<f64>,
}
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct Report {
    #[serde(default)]
    pub family_champions: BTreeMap<String, Candidate>,
    pub model_version: String,
    pub archive: Vec<Niche>,
    pub evaluated: usize,
    pub feasible: usize,
    pub cancelled: bool,
    pub candidates: Vec<Candidate>,
    pub frontier: Vec<FrontierPoint>,
    pub history: Vec<Progress>,
    pub rejections: BTreeMap<String, usize>,
    pub search: Search,
}

#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct Niche {
    pub x: usize,
    pub y: usize,
    pub candidate: Candidate,
}
fn niche(r: &ResultSet) -> (usize, usize) {
    (
        ((r.crushing_ratio.max(0.) / (1. + r.crushing_ratio.max(0.)) * 8.) as usize).min(7),
        ((r.packs.len() - 1) / 2).min(7),
    )
}
fn choices(key: &str) -> Option<&'static [&'static str]> {
    match key {
        "family" => Some(&[
            "single",
            "coaxial",
            "pancake",
            "concentric",
            "opposing",
            "toroidal",
            "freeform",
            "helical",
            "contour_toroid",
            "curve_3d",
        ]),
        "connection" => Some(&["series", "opposing", "parallel", "independent"]),
        _ => None,
    }
}
fn material_choices<'a>(s: &'a Search, k: &str) -> Vec<&'a Material> {
    let sc = k == "sc_grade";
    let base = if sc {
        &database().superconductors
    } else {
        &database().structures
    };
    let mut all: Vec<_> = base
        .iter()
        .map(|m| s.materials.iter().find(|e| e.id == m.id).unwrap_or(m))
        .collect();
    for m in &s.materials {
        if (m.tc > 0.) == sc && !all.iter().any(|x| x.id == m.id) {
            all.push(m)
        }
    }
    all
}
fn integer(k: &str) -> bool {
    matches!(
        k,
        "count"
            | "pitch_number"
            | "turns"
            | "family"
            | "connection"
            | "sc_grade"
            | "reinforcement_grade"
            | "support_grade"
    ) || k.ends_with(".turns")
        || k.ends_with(".reverse")
}
fn shape_path(k: &str) -> Option<Vec<&str>> {
    let path: Vec<_> = k.split('.').collect();
    let index = |v: &str, n| {
        v.parse::<usize>()
            .ok()
            .is_some_and(|i| i < n && i.to_string() == v)
    };
    match path.as_slice() {
        ["contour", f, i]
            if (["a", "b", "c", "d"].contains(f) && index(i, 4))
                || (*f == "alpha" && index(i, 3)) =>
        {
            Some(path)
        }
        ["curves", i, "center", j] if index(i, 8) && index(j, 3) => Some(path),
        ["curves", i, f, m, j]
            if index(i, 8) && ["u", "v"].contains(f) && index(m, 4) && index(j, 3) =>
        {
            Some(path)
        }
        _ => None,
    }
}
fn shape_value<'a>(
    mut v: &'a mut serde_json::Value,
    path: &[&str],
) -> Option<&'a mut serde_json::Value> {
    for p in path {
        v = if let Ok(i) = p.parse::<usize>() {
            v.get_mut(i)?
        } else {
            v.get_mut(*p)?
        };
    }
    Some(v)
}
fn materialize_shape(c: &mut Config) {
    if c.family == "curve_3d" && c.curves.is_empty() && c.count <= 8 {
        c.curves = (0..c.count)
            .map(|i| {
                crate::shapes::SpaceCurve::circle(
                    c.poses.get(i).and_then(|p| p.radius).unwrap_or(c.radius),
                )
            })
            .collect();
    } else if c.family == "contour_toroid" && c.contour.is_none() {
        c.contour = Some(crate::shapes::Contour::circle(c.radius));
    }
}
fn valid_bound(k: &str) -> Option<(f64, f64)> {
    if shape_path(k).is_some() {
        return Some((-20., 20.));
    }
    if let Some(opts) = choices(k) {
        return Some((0., (opts.len() - 1) as f64));
    }
    if let Some(path) = k.strip_prefix("pose.") {
        let (i, field) = path.split_once('.')?;
        if i.parse::<usize>().ok()? >= 16 {
            return None;
        }
        return match field {
            "x" | "y" | "z" => Some((-20., 20.)),
            "tilt" => Some((-180., 180.)),
            "azimuth" => Some((-360., 360.)),
            "reverse" => Some((0., 1.)),
            "radius" | "build" | "current" | "turns" | "band" | "former" | "height"
            | "prestress_mpa" => valid_bound(field),
            _ => None,
        };
    }
    match k {
        "pitch_number" => Some((1., 24.)),
        "plate_thickness" => Some((0.0001, 1.)),
        "count" => Some((1., 16.)),
        "radius" | "outer_radius" => Some((0.01, 10.)),
        "build" => Some((0.001, 2.)),
        "height" => Some((0.001, 10.)),
        "gap" => Some((0., 10.)),
        "turns" => Some((1., 100000.)),
        "current" => Some((0.001, 1e7)),
        "band" | "former" => Some((0.0002, 1.)),
        "fill" => Some((0.05, 0.95)),
        "prestress_mpa" => Some((0., 3000.)),
        "temperature" => Some((0.01, 500.)),
        "major_radius" => Some((0.05, 100.)),
        "sc_grade" => Some((0., (database().superconductors.len() - 1) as f64)),
        "reinforcement_grade" | "support_grade" => {
            Some((0., (database().structures.len() - 1) as f64))
        }
        _ => None,
    }
}
fn current_value(s: &Search, k: &str) -> f64 {
    let c = &s.config;
    if let Some(path) = shape_path(k) {
        let mut base = c.clone();
        materialize_shape(&mut base);
        return shape_value(&mut serde_json::json!(base), &path)
            .and_then(|v| v.as_f64())
            .unwrap_or(0.);
    }
    if let Some(opts) = choices(k) {
        return opts
            .iter()
            .position(|v| {
                *v == if k == "family" {
                    &c.family
                } else {
                    &c.connection
                }
            })
            .unwrap_or(0) as f64;
    }
    match k {
        "temperature" => c.sc.temperature,
        "outer_radius" => c.radius + c.build,
        "sc_grade" | "reinforcement_grade" | "support_grade" => {
            let mat = match k {
                "sc_grade" => &c.sc,
                "reinforcement_grade" => &c.reinforcement,
                _ => &c.support,
            };
            material_choices(s, k)
                .iter()
                .position(|m| m.id == mat.id)
                .unwrap_or(0) as f64
        }
        _ if k.starts_with("pose.") => {
            let path: Vec<_> = k.split('.').collect();
            let pose = c
                .poses
                .get(path[1].parse::<usize>().unwrap())
                .cloned()
                .unwrap_or_default();
            let v = serde_json::to_value(pose).unwrap();
            if path[2] == "reverse" {
                v["reverse"].as_bool().unwrap_or(false) as u8 as f64
            } else {
                v[path[2]]
                    .as_f64()
                    .unwrap_or_else(|| current_value(s, path[2]))
            }
        }
        _ => serde_json::to_value(c).unwrap()[k].as_f64().unwrap_or(0.),
    }
}
impl Search {
    /// Materialize the actual continuous coordinates so saved studies and
    /// worker-local scoring use the same CMA covariance dimension.
    pub fn prepare(&mut self) -> Result<(), String> {
        if self.algorithm != "cmaes" {
            return Ok(());
        }
        self.validate()?;
        let c = &mut self.config;
        materialize_shape(c);
        if self.bounds.is_empty() {
            let mut add = |key: String, x: f64, d: f64| {
                let (lo, hi) = valid_bound(&key).unwrap();
                self.bounds.push(Bound {
                    key,
                    min: (x - d).clamp(lo, hi),
                    max: (x + d).clamp(lo, hi),
                    steps: 5,
                });
            };
            match c.family.as_str() {
                "curve_3d" => {
                    for (i, curve) in c.curves.iter().enumerate() {
                        for (key, coeff) in [("u", &curve.u), ("v", &curve.v)] {
                            for (k, v) in coeff.iter().enumerate() {
                                for (j, &x) in v.iter().enumerate() {
                                    add(
                                        format!("curves.{i}.{key}.{k}.{j}"),
                                        x,
                                        0.2 * c.radius / (k + 1) as f64,
                                    );
                                }
                            }
                        }
                    }
                }
                "contour_toroid" => {
                    let f = c.contour.as_ref().unwrap();
                    for (name, coeff) in [("a", &f.a), ("b", &f.b), ("c", &f.c), ("d", &f.d)] {
                        for (k, &x) in coeff.iter().enumerate() {
                            add(
                                format!("contour.{name}.{k}"),
                                x,
                                0.25 * c.radius / (k + 1) as f64,
                            );
                        }
                    }
                    if f.continuous {
                        for (k, &x) in f.alpha.iter().enumerate() {
                            add(format!("contour.alpha.{k}"), x, 0.2);
                        }
                    }
                }
                _ => {
                    for (key, x) in [
                        ("radius", c.radius),
                        ("height", c.height),
                        ("build", c.build),
                        ("current", c.current),
                    ] {
                        add(key.into(), x, 0.3 * x);
                    }
                }
            }
        }
        if c.family == "freeform" && !self.lock_uniform {
            let global = self.bounds.clone();
            for b in global
                .iter()
                .filter(|b| matches!(b.key.as_str(), "radius" | "height" | "build" | "turns"))
            {
                for i in 0..c.count {
                    let key = format!("pose.{i}.{}", b.key);
                    if !self.bounds.iter().any(|v| v.key == key) {
                        self.bounds.push(Bound { key, ..b.clone() });
                    }
                }
            }
        }
        Ok(())
    }
    pub fn auto_size(&self) -> bool {
        self.auto_size.unwrap_or(self.topology.auto_size)
    }
    fn evolutionary(&self) -> bool {
        matches!(
            self.algorithm.as_str(),
            "ga" | "nsga2" | "map_elites" | "cmaes" | "tournament"
        )
    }
    pub fn validate(&self) -> Result<(), String> {
        let geom = geometry(&self.config);
        if let Err(e) = geom {
            if !(self.evolutionary() && self.config.family == "freeform" && e.contains("intersect"))
            {
                return Err(e);
            }
        }
        if self.families.len() > 5
            || self
                .families
                .iter()
                .any(|f| !DISCOVERY_FAMILIES.contains(&f.as_str()))
            || !self.families.is_empty()
                && !matches!(
                    self.algorithm.as_str(),
                    "map_elites" | "nsga2" | "tournament"
                )
            || (self.algorithm == "tournament" || !self.families.is_empty())
                && self.bounds.iter().any(|b| b.key == "family")
        {
            return Err("Invalid tournament family selection".into());
        }
        let top = &self.topology;
        if !(1..=16).contains(&top.min_coils)
            || !(top.min_coils..=16).contains(&top.max_coils)
            || !in_range(top.radial_limit, 0.01, 200.)
            || !in_range(top.axial_limit, 0.001, 200.)
            || !(self.population == 0 || (4..=128).contains(&self.population))
            || !["wh_kg", "force_balanced", "low_stray", "diversity"].contains(&self.goal.as_str())
        {
            return Err("Invalid search envelope, population or goal".into());
        }
        if !(1..=128).contains(&self.top_k)
            || self.budget == 0
            || self.budget
                > if cfg!(target_arch = "wasm32") {
                    2048
                } else {
                    1_000_000
                }
            || self.bounds.len() > if self.algorithm == "cmaes" { 256 } else { 32 }
            || self.materials.len() > 32
            || ![
                "de",
                "grid",
                "ga",
                "map_elites",
                "nsga2",
                "cmaes",
                "tournament",
            ]
            .contains(&self.algorithm.as_str())
        {
            return Err("Invalid optimizer budget, method or variable count".into());
        }
        let mut keys = vec![];
        for b in &self.bounds {
            let (lo, mut hi) =
                valid_bound(&b.key).ok_or_else(|| format!("Unsupported variable: {}", b.key))?;
            if b.key.ends_with("_grade") {
                hi = (material_choices(self, &b.key).len() - 1) as f64
            }
            if b.key == "count"
                && self.evolutionary()
                && (b.min < top.min_coils as f64 || b.max > top.max_coils as f64)
            {
                return Err("Count bounds conflict with topology bounds".into());
            }
            if keys.contains(&b.key.as_str())
                || !in_range(b.min, lo, hi)
                || !in_range(b.max, b.min, hi)
                || b.steps < 2
                || b.steps > 200
                || (integer(&b.key) && (b.min.fract() != 0. || b.max.fract() != 0.))
            {
                return Err(format!("Invalid bounds: {}", b.key));
            }
            keys.push(&b.key);
        }
        if keys.contains(&"build") && keys.contains(&"outer_radius") {
            return Err("Choose winding build or outer radius as a variable".into());
        }
        Ok(())
    }
    pub fn configure(&self, t: &Trial) -> Result<Config, String> {
        if t.values.len() != self.bounds.len() {
            if self.algorithm == "cmaes" {
                let mut prepared = self.clone();
                prepared.prepare()?;
                if prepared.bounds.len() == t.values.len() {
                    return prepared.configure(t);
                }
            }
            return Err("Mismatched trial dimensions".into());
        }
        let mut base = t.genome.as_ref().unwrap_or(&self.config).clone();
        if let Some((b, x)) = self
            .bounds
            .iter()
            .zip(&t.values)
            .find(|(b, _)| b.key == "family")
        {
            if !in_range(*x, b.min, b.max) || x.fract() != 0. {
                return Err("Invalid family coordinate".into());
            }
            let family = choices("family").unwrap()[*x as usize];
            if family != base.family {
                if family == "freeform" {
                    base = to_freeform(&base)?;
                } else {
                    base.poses.clear();
                    base.mirror_z = false;
                    base.family = family.into();
                }
            }
        }
        if self
            .bounds
            .iter()
            .any(|b| b.key.starts_with("contour.") || b.key.starts_with("curves."))
        {
            materialize_shape(&mut base);
        }
        let mut v = serde_json::to_value(&base).map_err(|e| e.to_string())?;
        let mut temperature = None;
        let mut outer = None;
        for (b, &x) in self.bounds.iter().zip(&t.values) {
            if !in_range(x, b.min, b.max) || (integer(&b.key) && x.fract() != 0.) {
                return Err("Trial outside bounds".into());
            }
            let k = b.key.as_str();
            let number = if integer(k) {
                serde_json::json!(x.round() as i64)
            } else {
                serde_json::json!(x)
            };
            if let Some(opts) = choices(k) {
                v[k] = serde_json::json!(opts[x as usize])
            } else if k.ends_with("_grade") {
                let m = material_choices(self, k)[x as usize];
                let slot = k.trim_end_matches("_grade");
                {
                    v[slot] = serde_json::to_value(
                        self.materials.iter().find(|a| a.id == m.id).unwrap_or(m),
                    )
                    .unwrap()
                }
            } else if k == "temperature" {
                temperature = Some(x)
            } else if k == "outer_radius" {
                outer = Some(x)
            } else if let Some(path) = shape_path(k) {
                if (self.algorithm == "tournament" || !self.families.is_empty())
                    && (path[0] == "contour" && base.family != "contour_toroid"
                        || path[0] == "curves" && base.family != "curve_3d")
                {
                    continue;
                }
                *shape_value(&mut v, &path)
                    .ok_or("Missing Fourier coordinate in configuration")? = number;
            } else if k.starts_with("pose.") {
                let path: Vec<_> = k.split('.').collect();
                let i = path[1].parse::<usize>().map_err(|_| "Invalid pose index")?;
                let poses = v["poses"].as_array_mut().ok_or("Invalid pose data")?;
                while poses.len() <= i {
                    poses.push(serde_json::to_value(Pose::default()).unwrap())
                }
                poses[i][path[2]] = if path[2] == "reverse" {
                    serde_json::json!(x >= 0.5)
                } else {
                    number
                }
            } else {
                v[k] = number
            }
        }
        if let Some(t) = temperature {
            v["sc"]["temperature"] = serde_json::json!(t)
        }
        if let Some(r) = outer {
            v["build"] = serde_json::json!(r - v["radius"].as_f64().unwrap())
        }
        let mut c: Config = serde_json::from_value(v).map_err(|e| e.to_string())?;
        if self.bounds.iter().any(|b| b.key.ends_with(".current")) && c.connection != "independent"
        {
            return Err("A per-coil current coordinate requires independent circuits".into());
        }
        if c.family == "single" && self.bounds.iter().any(|b| b.key == "count") && c.count != 1 {
            return Err("Single solenoid requires one coil".into());
        }
        if self.evolutionary() {
            crate::evolution::repair(self, &mut c, t.id != 0)?
        }
        Ok(c)
    }
}
pub fn score(s: &Search, t: Trial) -> Scored {
    let mut scored = Scored {
        trial: t,
        config: None,
        result: None,
        reason: None,
        fitness: -1.,
        violation_score: 1.,
    };
    let result = (|| {
        let c = s.configure(&scored.trial)?;
        scored.config = Some(c.clone());
        let packs = geometry(&c).map_err(|e| {
            scored.violation_score = crate::evolution::overlap(&c);
            e
        })?;
        let primary = if c.family == "single" { 1 } else { c.count };
        if s.bounds
            .iter()
            .filter_map(|b| b.key.strip_prefix("pose."))
            .filter_map(|p| p.split('.').next()?.parse::<usize>().ok())
            .any(|i| i >= primary)
        {
            return Err("Bounded coordinate is outside the active coil list".into());
        }
        if s.bounds.iter().any(|b| b.key == "count") && packs.len() != c.count {
            return Err("Bounded coil count differs from physical assembly".into());
        }
        let coarse = evaluate(&c, screening_level(&packs), false)?;
        if coarse.current_margin < -0.2 || coarse.loads.iter().any(|l| l.utilization > 1.35) {
            scored.violation_score = coarse.violation_score;
            return Err(coarse.violations.join(" · "));
        }
        let fine = verify_after_screen(&c, coarse.energy_j)?;
        if s.evolutionary() {
            let z = packs
                .iter()
                .map(|p| {
                    if !p.path.is_empty() {
                        p.path
                            .iter()
                            .map(|x| x[2].abs() + p.build.hypot(p.height) / 2.)
                            .fold(0., f64::max)
                    } else if p.helix.is_some() || c.family == "toroidal" {
                        fine.height / 2.
                    } else {
                        p.center[2].abs() + p.height / 2.
                    }
                })
                .chain(fine.structures.iter().map(|m| {
                    m.link.map_or(m.z.abs() + m.height / 2., |v| {
                        v[0][2].abs().max(v[1][2].abs()) + m.outer
                    })
                }))
                .fold(0., f64::max);
            if fine.diameter / 2. > s.topology.radial_limit
                || z > s.topology.axial_limit
                || !(s.topology.min_coils..=s.topology.max_coils).contains(&packs.len())
            {
                scored.violation_score = (fine.diameter / 2. / s.topology.radial_limit - 1.)
                    .max(0.)
                    + (z / s.topology.axial_limit - 1.).max(0.)
                    + 0.01;
                return Err("Topology envelope exceeded".into());
            }
        }
        if !fine.feasible {
            scored.violation_score = fine.violation_score;
            return Err(fine.violations.join(" · "));
        }
        Ok(fine)
    })();
    match result {
        Ok(r) => {
            scored.violation_score = 0.;
            scored.fitness = match s.goal.as_str() {
                "force_balanced" => {
                    r.wh_kg
                        / (1.
                            + r.crushing_ratio
                            + r.loads
                                .iter()
                                .map(|l| l.buckling_utilization.max(l.compression_utilization))
                                .fold(0., f64::max))
                }
                "low_stray" => r.wh_kg / (1. + r.stray_mt),
                _ => r.wh_kg,
            };
            scored.result = Some(r)
        }
        Err(e) => {
            scored.fitness = -scored.violation_score.max(1e-9);
            scored.reason = Some(e)
        }
    }
    scored
}
pub(crate) struct Random(u64);
impl Random {
    pub(crate) fn next(&mut self) -> f64 {
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        ((z ^ (z >> 31)) >> 11) as f64 / 9007199254740992.
    }
    pub(crate) fn index(&mut self, n: usize) -> usize {
        (self.next() * n as f64) as usize
    }
}

const DISCOVERY_FAMILIES: [&str; 5] = [
    "freeform",
    "toroidal",
    "helical",
    "contour_toroid",
    "curve_3d",
];
fn family_seed(base: &Config, family: &str) -> Config {
    if base.family == family {
        return base.clone();
    }
    let mut c = base.clone();
    c.family = family.into();
    c.poses.clear();
    c.mirror_z = false;
    c.rotational_symmetry = 1;
    match family {
        "freeform" => {
            let mut axial = base.clone();
            axial.family = "coaxial".into();
            axial.poses.clear();
            if let Ok(f) = to_freeform(&axial) {
                return f;
            }
        }
        "contour_toroid" => c.contour = Some(crate::shapes::Contour::circle(c.radius)),
        "curve_3d" => {
            c.count = 1;
            c.curves = vec![crate::shapes::SpaceCurve::circle(c.radius)]
        }
        _ => {}
    }
    c
}
pub struct Engine {
    champions: BTreeMap<String, Scored>,
    cma: Option<crate::cma::Cma>,
    pub search: Search,
    rng: Random,
    pop: Vec<Scored>,
    size: usize,
    pub done: usize,
    pub total: usize,
    all: Vec<Scored>,
    frontier: Vec<FrontierPoint>,
    niches: BTreeMap<(usize, usize), Scored>,
    feasible: usize,
    best: Option<f64>,
    best_fitness: Option<f64>,
    history: Vec<Progress>,
    rejections: BTreeMap<String, usize>,
}
impl Engine {
    pub fn new(mut s: Search) -> Result<Self, String> {
        s.prepare()?;
        s.validate()?;
        let size = if s.population > 0 {
            s.population
        } else {
            (s.bounds.len() * 4).clamp(8, 24)
        };
        let grid = s
            .bounds
            .iter()
            .fold(1usize, |n, b| n.saturating_mul(Self::grid_levels(b)));
        let total = if s.bounds.is_empty() && !s.evolutionary() {
            1
        } else if s.algorithm == "grid" {
            s.budget.min(grid)
        } else {
            s.budget
        };
        let cma = (s.algorithm == "cmaes").then(|| {
            crate::cma::Cma::new(
                s.bounds
                    .iter()
                    .map(|b| {
                        ((current_value(&s, &b.key) - b.min) / (b.max - b.min).max(1e-30))
                            .clamp(0., 1.)
                    })
                    .collect(),
            )
        });
        Ok(Self {
            champions: BTreeMap::new(),
            cma,
            rng: Random(s.seed as u64),
            search: s,
            pop: vec![],
            size,
            done: 0,
            total,
            all: vec![],
            frontier: vec![],
            niches: BTreeMap::new(),
            feasible: 0,
            best: None,
            best_fitness: None,
            history: vec![],
            rejections: BTreeMap::new(),
        })
    }
    fn grid_levels(b: &Bound) -> usize {
        if b.max == b.min {
            1
        } else if integer(&b.key) {
            (b.steps as usize).min((b.max - b.min + 1.) as usize)
        } else {
            b.steps as usize
        }
    }
    pub fn propose(&mut self) -> Vec<Trial> {
        let mut out = vec![];
        for j in 0..self.size.min(self.total - self.done) {
            let id = self.done + j;
            if let Some(cma) = &self.cma {
                let sample = if id == 0 {
                    vec![]
                } else {
                    cma.sample(&mut self.rng)
                };
                let values = self
                    .search
                    .bounds
                    .iter()
                    .enumerate()
                    .map(|(k, b)| {
                        let x = if id == 0 {
                            current_value(&self.search, &b.key).clamp(b.min, b.max)
                        } else {
                            b.min + (b.max - b.min) * sample[k]
                        };
                        if integer(&b.key) {
                            x.round()
                        } else {
                            x
                        }
                    })
                    .collect();
                out.push(Trial {
                    id,
                    values,
                    genome: None,
                });
                continue;
            }
            let dims = self.search.bounds.len();
            let mut dice = id;
            let grid = self.search.algorithm == "grid";
            let diff = self.pop.len() == self.size && !grid;
            let mut donors = vec![];
            if diff {
                while donors.len() < 3 {
                    let k = self.rng.index(self.size);
                    if k != j && !donors.contains(&k) {
                        donors.push(k)
                    }
                }
            }
            let force = self.rng.index(dims.max(1));
            let mut values = vec![];
            for (k, b) in self.search.bounds.iter().enumerate() {
                let x = if grid {
                    let n = Self::grid_levels(b);
                    let d = dice % n;
                    dice /= n;
                    b.min + (b.max - b.min) * d as f64 / (n - 1).max(1) as f64
                } else if id == 0 {
                    current_value(&self.search, &b.key)
                } else if diff {
                    if force == k || self.rng.next() < 0.85 {
                        self.pop[donors[0]].trial.values[k]
                            + 0.7
                                * (self.pop[donors[1]].trial.values[k]
                                    - self.pop[donors[2]].trial.values[k])
                    } else {
                        self.pop[j].trial.values[k]
                    }
                } else {
                    b.min + self.rng.next() * (b.max - b.min)
                };
                let x = x.clamp(b.min, b.max);
                values.push(if integer(&b.key) { x.round() } else { x })
            }
            let mut genome = None;
            if self.search.evolutionary() {
                let refine = !self.all.is_empty()
                    && id >= self.total.saturating_sub((self.total / 8).min(self.size));
                let parent = if refine {
                    self.all.get(((id / 2) % 3).min(self.all.len() - 1))
                } else if self.search.algorithm == "map_elites" && !self.niches.is_empty() {
                    self.niches.values().nth(self.rng.index(self.niches.len()))
                } else if self.pop.is_empty() {
                    None
                } else {
                    let a = &self.pop[self.rng.index(self.pop.len())];
                    let b = &self.pop[self.rng.index(self.pop.len())];
                    Some(if a.fitness > b.fitness { a } else { b })
                };
                if refine {
                    if let Some(p) = parent {
                        values = p.trial.values.clone();
                        if !values.is_empty() {
                            let k = (id / 2) % values.len();
                            let b = &self.search.bounds[k];
                            let delta =
                                (b.max - b.min) * 0.025 * if id % 2 == 0 { 1. } else { -1. };
                            let x = (values[k] + delta).clamp(b.min, b.max);
                            values[k] = if integer(&b.key) { x.round() } else { x }
                        }
                    }
                }
                let base = parent
                    .and_then(|p| p.config.as_ref())
                    .unwrap_or(&self.search.config);
                let mate = if self.pop.is_empty() {
                    None
                } else {
                    self.pop[self.rng.index(self.pop.len())].config.as_ref()
                };
                let family_base;
                let base =
                    if self.search.algorithm == "tournament" || !self.search.families.is_empty() {
                        let fs = &self.search.families;
                        let family = if fs.is_empty() {
                            DISCOVERY_FAMILIES[id % 5]
                        } else {
                            &fs[id % fs.len()]
                        };
                        if base.family == family {
                            base
                        } else if let Some(parent) = self.champions.get(family) {
                            parent.config.as_ref().unwrap()
                        } else {
                            family_base = family_seed(&self.search.config, family);
                            &family_base
                        }
                    } else {
                        base
                    };
                genome = Some(crate::evolution::offspring(
                    &self.search,
                    base,
                    mate,
                    &mut self.rng,
                    id,
                    refine,
                ));
            }
            out.push(Trial { id, values, genome })
        }
        out
    }
    pub fn accept(&mut self, mut batch: Vec<Scored>) -> Result<Progress, String> {
        batch.sort_by_key(|p| p.trial.id);
        if batch.is_empty()
            || batch.len() > self.total - self.done
            || batch
                .iter()
                .enumerate()
                .any(|(i, s)| s.trial.id != self.done + i)
        {
            return Err("Out-of-order generation".into());
        }
        if let Some(cma) = &mut self.cma {
            cma.update(&self.search.bounds, &batch);
        }
        let selected = if matches!(self.search.algorithm.as_str(), "nsga2" | "tournament") {
            Some(crate::evolution::select(
                self.pop.iter().chain(batch.iter()).cloned().collect(),
                self.size,
            ))
        } else {
            None
        };
        for (j, p) in batch.into_iter().enumerate() {
            self.done += 1;
            self.best_fitness = Some(self.best_fitness.map_or(p.fitness, |v| v.max(p.fitness)));
            if p.result.is_some() {
                let r = p.result.as_ref().unwrap();
                self.feasible += 1;
                self.best = Some(self.best.unwrap_or(0.).max(r.wh_kg));
                let family = &p.config.as_ref().unwrap().family;
                if self
                    .champions
                    .get(family)
                    .is_none_or(|old| old.fitness < p.fitness)
                {
                    self.champions.insert(family.clone(), p.clone());
                }
                let key = niche(r);
                if self
                    .niches
                    .get(&key)
                    .map_or(true, |old| old.result.as_ref().unwrap().wh_kg < r.wh_kg)
                {
                    self.niches.insert(key, p.clone());
                }
                let f = FrontierPoint {
                    config: p.config.clone().unwrap(),
                    crushing_ratio: r.crushing_ratio,
                    k: r.k,
                    id: p.trial.id,
                    wh_kg: r.wh_kg,
                    energy_kwh: r.energy_kwh,
                    mass_kg: r.mass_kg,
                    stray_mt: r.stray_mt,
                    values: p.trial.values.clone(),
                };
                let dominates = |a: &FrontierPoint, b: &FrontierPoint| {
                    a.wh_kg >= b.wh_kg
                        && a.energy_kwh >= b.energy_kwh
                        && a.mass_kg <= b.mass_kg
                        && a.stray_mt <= b.stray_mt
                };
                if !self.frontier.iter().any(|a| dominates(a, &f)) {
                    self.frontier.retain(|a| !dominates(&f, a));
                    self.frontier.push(f)
                }
                if !self.all.iter().any(|s| s.config == p.config) {
                    self.all.push(p.clone());
                    self.all.sort_by(|a, b| {
                        b.fitness
                            .total_cmp(&a.fitness)
                            .then(a.trial.id.cmp(&b.trial.id))
                    });
                    self.all.truncate(self.search.top_k);
                }
            } else {
                *self
                    .rejections
                    .entry(p.reason.clone().unwrap_or_default())
                    .or_default() += 1
            }
            if self.pop.len() < self.size {
                self.pop.push(p)
            } else if p.fitness >= self.pop[j].fitness {
                self.pop[j] = p
            }
            self.history.push(self.progress());
        }
        if let Some(pop) = selected {
            self.pop = pop
        }
        Ok(self.progress())
    }
    pub fn progress(&self) -> Progress {
        Progress {
            evaluated: self.done,
            total: self.total,
            feasible: self.feasible,
            best: self.best,
            best_fitness: self.best_fitness,
            coverage: self.niches.len(),
        }
    }
    pub fn report(&self, cancelled: bool) -> Report {
        let mut sorted: Vec<_> = self.all.iter().collect();
        sorted.sort_by(|a, b| {
            b.fitness
                .total_cmp(&a.fitness)
                .then(a.trial.id.cmp(&b.trial.id))
        });
        let mut candidates = vec![];
        let frontier = self.frontier.clone();
        for s in sorted {
            let r = s.result.as_ref().unwrap();
            if candidates.len() < self.search.top_k
                && !candidates
                    .iter()
                    .any(|c: &Candidate| Some(&c.config) == s.config.as_ref())
            {
                candidates.push(Candidate {
                    id: s.trial.id,
                    config: s.config.clone().unwrap(),
                    result: r.clone(),
                    values: s.trial.values.clone(),
                })
            }
        }
        let archive = self
            .niches
            .iter()
            .map(|(&(x, y), p)| Niche {
                x,
                y,
                candidate: Candidate {
                    id: p.trial.id,
                    values: p.trial.values.clone(),
                    config: p.config.clone().unwrap(),
                    result: p.result.clone().unwrap(),
                },
            })
            .collect();
        Report {
            family_champions: self
                .champions
                .iter()
                .map(|(k, p)| {
                    (
                        k.clone(),
                        Candidate {
                            id: p.trial.id,
                            config: p.config.clone().unwrap(),
                            result: p.result.clone().unwrap(),
                            values: p.trial.values.clone(),
                        },
                    )
                })
                .collect(),
            model_version: env!("CARGO_PKG_VERSION").into(),
            archive,
            evaluated: self.done,
            feasible: self.feasible,
            cancelled,
            candidates,
            frontier,
            history: self.history.clone(),
            rejections: self.rejections.clone(),
            search: self.search.clone(),
        }
    }
}
#[cfg(not(target_arch = "wasm32"))]
pub fn run_search(
    s: &Search,
    mut progress: impl FnMut(Progress),
    cancel: impl Fn() -> bool,
) -> Result<Report, String> {
    use rayon::prelude::*;
    let mut e = Engine::new(s.clone())?;
    while e.done < e.total && !cancel() {
        let batch = e
            .propose()
            .into_par_iter()
            .map(|t| score(&e.search, t))
            .collect();
        progress(e.accept(batch)?)
    }
    Ok(e.report(e.done < e.total))
}

/// Resolve a raw config, exported study, CLI archive, or saved UI report.
pub fn import_design(v: serde_json::Value, budget_cap: usize) -> Result<serde_json::Value, String> {
    let run = v.get("run").unwrap_or(&v);
    let search = if v.get("bounds").is_some() {
        Some(&v)
    } else {
        run.get("search")
    };
    let mut study: Option<Search> = search
        .cloned()
        .map(serde_json::from_value)
        .transpose()
        .map_err(|e| e.to_string())?;
    if let Some(s) = &mut study {
        s.budget = s.budget.min(budget_cap);
        s.validate()?;
    }
    let config = v
        .pointer("/current/configuration")
        .or_else(|| run.pointer("/candidates/0/config"))
        .or(v.get("config"))
        .or_else(|| search.and_then(|s| s.get("config")))
        .unwrap_or(&v);
    let c: Config = serde_json::from_value(config.clone()).map_err(|e| e.to_string())?;
    geometry(&c)?;
    Ok(serde_json::json!({"config":c,"study":study}))
}

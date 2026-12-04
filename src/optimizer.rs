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
    pub config: Config,
    pub bounds: Vec<Bound>,
    pub seed: u32,
    pub budget: usize,
    pub algorithm: String,
    #[serde(default)]
    pub materials: Vec<Material>,
}
pub fn default_search() -> Search {
    Search {
        config: default_config(),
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
    pub id: usize,
    pub values: Vec<f64>,
}
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct Scored {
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
    pub id: usize,
    pub wh_kg: f64,
    pub energy_kwh: f64,
    pub mass_kg: f64,
    pub stray_mt: f64,
    pub values: Vec<f64>,
}
#[derive(Clone, Serialize, Deserialize, Debug, Default)]
pub struct Progress {
    pub evaluated: usize,
    pub total: usize,
    pub feasible: usize,
    pub best: Option<f64>,
}
#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct Report {
    pub evaluated: usize,
    pub feasible: usize,
    pub cancelled: bool,
    pub candidates: Vec<Candidate>,
    pub frontier: Vec<FrontierPoint>,
    pub history: Vec<Progress>,
    pub rejections: BTreeMap<String, usize>,
    pub search: Search,
}

fn choices(key: &str) -> Option<&'static [&'static str]> {
    match key {
        "family" => Some(&["single", "coaxial", "pancake", "concentric", "opposing"]),
        "connection" => Some(&["series", "opposing", "parallel", "independent"]),
        _ => None,
    }
}
fn material_choices(key: &str) -> &'static [Material] {
    if matches!(key, "sc_grade") {
        &database().superconductors
    } else {
        &database().structures
    }
}
fn integer(k: &str) -> bool {
    matches!(
        k,
        "count"
            | "turns"
            | "family"
            | "connection"
            | "sc_grade"
            | "reinforcement_grade"
            | "support_grade"
    ) || k.ends_with(".turns")
        || k.ends_with(".reverse")
}
fn valid_bound(k: &str) -> Option<(f64, f64)> {
    if let Some(opts) = choices(k) {
        return Some((0., (opts.len() - 1) as f64));
    }
    if let Some(path) = k.strip_prefix("pose.") {
        let (i, field) = path.split_once('.')?;
        if i.parse::<usize>().ok()? >= 12 {
            return None;
        }
        return match field {
            "x" | "y" | "z" => Some((-20., 20.)),
            "tilt" => Some((-180., 180.)),
            "azimuth" => Some((-360., 360.)),
            "reverse" => Some((0., 1.)),
            "radius" | "build" | "current" | "turns" => valid_bound(field),
            _ => None,
        };
    }
    match k {
        "count" => Some((1., 12.)),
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
fn current_value(c: &Config, k: &str) -> f64 {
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
        "sc_grade" => database()
            .superconductors
            .iter()
            .position(|m| m.id == c.sc.id)
            .unwrap_or(0) as f64,
        "reinforcement_grade" | "support_grade" => database()
            .structures
            .iter()
            .position(|m| {
                m.id == if k == "support_grade" {
                    &c.support.id
                } else {
                    &c.reinforcement.id
                }
                .as_str()
            })
            .unwrap_or(0) as f64,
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
                    .unwrap_or_else(|| current_value(c, path[2]))
            }
        }
        _ => serde_json::to_value(c).unwrap()[k].as_f64().unwrap_or(0.),
    }
}
impl Search {
    pub fn validate(&self) -> Result<(), String> {
        geometry(&self.config)?;
        if self.budget == 0
            || self.budget > 2048
            || self.bounds.len() > 32
            || self.materials.len() > 32
            || !["de", "grid"].contains(&self.algorithm.as_str())
        {
            return Err("Invalid optimizer budget (1–2048), method or variable count".into());
        }
        let mut keys = vec![];
        for b in &self.bounds {
            let (lo, hi) =
                valid_bound(&b.key).ok_or_else(|| format!("Unsupported variable: {}", b.key))?;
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
            return Err("Mismatched trial dimensions".into());
        }
        let mut v = serde_json::to_value(&self.config).map_err(|e| e.to_string())?;
        let mut temperature = None;
        let mut outer = None;
        for (b, &x) in self.bounds.iter().zip(&t.values) {
            if !in_range(x, b.min, b.max) {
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
                let m = &material_choices(k)[x as usize];
                let slot = k.trim_end_matches("_grade");
                if v[slot]["id"] != m.id {
                    v[slot] = serde_json::to_value(
                        self.materials.iter().find(|a| a.id == m.id).unwrap_or(m),
                    )
                    .unwrap()
                }
            } else if k == "temperature" {
                temperature = Some(x)
            } else if k == "outer_radius" {
                outer = Some(x)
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
        serde_json::from_value(v).map_err(|e| e.to_string())
    }
}
pub fn score(s: &Search, t: Trial) -> Scored {
    let evaluation = (|| {
        let c = s.configure(&t)?;
        let packs = geometry(&c)?;
        if !packs.iter().all(Pack::coaxial) {
            return Err("Unsupported three-dimensional load path".into());
        }
        let mass = mass_budget(&c, &packs).total();
        let (d, h, _) = envelope(&packs, &c);
        if c.limits.mass.is_some_and(|x| mass > x)
            || c.limits.diameter.is_some_and(|x| d > x)
            || c.limits.height.is_some_and(|x| h > x)
        {
            return Err("Mass or dimension screen".into());
        }
        if c.sc.temperature >= c.sc.tc {
            return Err("Temperature above critical surface".into());
        }
        let coarse = evaluate(&c, 2, false)?;
        // Only screen clearly infeasible points. Close calls get the fine pass.
        if coarse.current_margin < -0.2 {
            return Err("Critical-current screen".into());
        }
        if coarse.loads.iter().any(|l| l.utilization > 1.35) {
            return Err("Structural stress screen".into());
        }
        let fine = verified_evaluation(&c)?;
        if !fine.feasible {
            return Err(fine.violations.join(" · "));
        }
        if (fine.energy_j / coarse.energy_j - 1.).abs() > 0.08 {
            return Err("Energy changes by more than 8% under refinement".into());
        }
        Ok(fine)
    })();
    match evaluation {
        Ok(result) => Scored {
            trial: t,
            fitness: result.wh_kg,
            result: Some(result),
            reason: None,
        },
        Err(reason) => Scored {
            trial: t,
            fitness: -1.,
            result: None,
            reason: Some(reason),
        },
    }
}
struct Random(u64);
impl Random {
    fn next(&mut self) -> f64 {
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        ((z ^ (z >> 31)) >> 11) as f64 / 9007199254740992.
    }
    fn index(&mut self, n: usize) -> usize {
        (self.next() * n as f64) as usize
    }
}

pub struct Engine {
    pub search: Search,
    rng: Random,
    pop: Vec<Scored>,
    size: usize,
    pub done: usize,
    pub total: usize,
    all: Vec<Scored>,
    history: Vec<Progress>,
    rejections: BTreeMap<String, usize>,
}
impl Engine {
    pub fn new(s: Search) -> Result<Self, String> {
        s.validate()?;
        let size = (s.bounds.len() * 4).clamp(8, 24);
        let grid = s
            .bounds
            .iter()
            .fold(1usize, |n, b| n.saturating_mul(Self::grid_levels(b)));
        let total = if s.bounds.is_empty() {
            1
        } else if s.algorithm == "grid" {
            s.budget.min(grid)
        } else {
            s.budget
        };
        Ok(Self {
            rng: Random(s.seed as u64),
            search: s,
            pop: vec![],
            size,
            done: 0,
            total,
            all: vec![],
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
                    current_value(&self.search.config, &b.key)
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
            out.push(Trial { id, values })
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
        for (j, p) in batch.into_iter().enumerate() {
            self.done += 1;
            if p.result.is_some() {
                self.all.push(p.clone())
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
        Ok(self.progress())
    }
    pub fn progress(&self) -> Progress {
        Progress {
            evaluated: self.done,
            total: self.total,
            feasible: self.all.len(),
            best: self.all.iter().map(|p| p.fitness).reduce(f64::max),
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
        let mut frontier: Vec<FrontierPoint> = vec![];
        for s in sorted {
            let r = s.result.as_ref().unwrap();
            if candidates.len() < 8
                && !candidates
                    .iter()
                    .any(|c: &Candidate| c.values == s.trial.values)
            {
                candidates.push(Candidate {
                    id: s.trial.id,
                    config: self.search.configure(&s.trial).unwrap(),
                    result: r.clone(),
                    values: s.trial.values.clone(),
                })
            }
            let f = FrontierPoint {
                id: s.trial.id,
                wh_kg: r.wh_kg,
                energy_kwh: r.energy_kwh,
                mass_kg: r.mass_kg,
                stray_mt: r.stray_mt,
                values: s.trial.values.clone(),
            };
            let dominates = |a: &FrontierPoint, b: &FrontierPoint| {
                a.wh_kg >= b.wh_kg
                    && a.energy_kwh >= b.energy_kwh
                    && a.mass_kg <= b.mass_kg
                    && a.stray_mt <= b.stray_mt
            };
            if !frontier.iter().any(|a| dominates(a, &f)) {
                frontier.retain(|a| !dominates(&f, a));
                frontier.push(f)
            }
        }
        Report {
            evaluated: self.done,
            feasible: self.all.len(),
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
        let batch = e.propose().into_par_iter().map(|t| score(s, t)).collect();
        progress(e.accept(batch)?)
    }
    Ok(e.report(e.done < e.total))
}

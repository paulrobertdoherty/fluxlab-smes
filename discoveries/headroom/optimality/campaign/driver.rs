//! JSON Lines driver for an isolated comparison, never the production server.
#![allow(dead_code, unused_imports)]
mod em;
mod mechanics;
mod model;
mod ring;
mod shapes;
mod solver;
mod truss;
use em::{cross, Mesh};
use mechanics::{BodyLoad, Loads, StructuralModel};
use model::*;
use serde_json::{json, Value};
use solver::{critical_j, envelope};
use std::{
    cell::Cell,
    f64::consts::PI,
    io::{self, Write},
};

thread_local! { static PROJECTED: Cell<f64> = const { Cell::new(0.) }; }
thread_local! { static SECTIONS: Cell<Option<usize>> = const { Cell::new(None) }; }
thread_local! { static FACTOR: Cell<usize> = const { Cell::new(1) }; }
thread_local! { static LP_STEPS: Cell<i32> = const { Cell::new(25000) }; }
fn path_factor() -> usize {
    FACTOR.get()
}

fn energy(c: &Config, level: usize) -> Result<f64, String> {
    let p = geometry(c)?;
    let m = Mesh::new(&p, level).matrix(&p);
    if !em::positive_matrix(&m) {
        return Err("Non-positive matrix".into());
    }
    Ok(0.5
        * m.iter()
            .enumerate()
            .map(|(i, row)| {
                row.iter()
                    .enumerate()
                    .map(|(j, x)| x * p[i].current * p[j].current)
                    .sum::<f64>()
            })
            .sum::<f64>()
        / 3.6e6)
}

fn run(q: &Value) -> Result<Value, String> {
    let mut c: Config = serde_json::from_value(q["config"].clone()).map_err(|e| e.to_string())?;
    let level = q["level"].as_u64().ok_or("level")? as usize;
    let factor = q["factor"].as_u64().unwrap_or(1) as usize;
    let stations = q["stations"].as_u64().unwrap_or(0) as usize;
    let steps = q["lp_steps"].as_u64().unwrap_or(25000);
    if !(25000..=250000).contains(&steps) {
        return Err("Invalid simplex limit".into());
    }
    LP_STEPS.set(steps as i32);
    let spatial = shapes::is_spatial(&c.family);
    if !(1..=10).contains(&level)
        || !(1..=12).contains(&factor)
        || (factor != 1 && c.family != "curve_3d" && c.family != "contour_toroid")
        || (stations != 0 && (!spatial || !(12..=512).contains(&stations)))
        || c.coupling != Coupling::Decoupled
    {
        return Err("Invalid O1 request".into());
    }
    FACTOR.set(factor);
    let seg = q["segments"].as_u64().map(|v| v as usize);
    if seg.is_some_and(|a| !(32..=1536).contains(&a) || c.family != "curve_3d") {
        return Err("Invalid angular refinement".into());
    }
    SECTIONS.set(seg);
    if q["mode"] == "screen" {
        let counts: Vec<usize> =
            serde_json::from_value(q["counts"].clone()).map_err(|e| e.to_string())?;
        let packs = geometry(&c)?;
        if !spatial
            || packs.iter().any(|p| {
                p.turns != c.turns
                    || p.current != c.current
                    || p.build != c.build
                    || p.height != c.height
            })
            || counts.iter().any(|&n| n < 12 || n > 512 / packs.len())
        {
            return Err("Screen needs equal positive packs and valid station counts".into());
        }
        return screen(&c, level, &counts);
    }
    if q["mode"] == "energy" {
        return Ok(json!({"kwh":energy(&c,level)?}));
    }
    if q["mode"] == "size" {
        if spatial {
            return Err("Use the truss solver for paths".into());
        }
        let ratio = (36674.233 / energy(&c, level)?).sqrt();
        c.current *= ratio;
        for p in &mut c.poses {
            if let Some(v) = &mut p.current {
                *v *= ratio;
            }
        }
        if q["walls"].as_bool().unwrap_or(true) {
            c = solver::size_structure(&c, |_, _| false)?;
        }
        // Decoupled load paths and the field are independent of fill for these materials.
        let r = solver::evaluate(&c, level, false)?;
        let fill = if r.current_margin <= -1. {
            1.
        } else {
            (c.fill * (1. - r.current_margin) / 0.84).max(0.05)
        };
        c.fill = fill.min(0.95);
        let pack_vol =
            r.mass.conductor / (q["config"]["fill"].as_f64().ok_or("fill")? * c.sc.density);
        let kg = r.mass.reinforcement
            + r.mass.supports
            + pack_vol * (1500. + (c.sc.density - 1500.) * c.fill);
        let util = r
            .loads
            .iter()
            .map(|l| {
                l.utilization
                    .max(l.compression_utilization)
                    .max(l.buckling_utilization)
                    .max(l.strain / c.sc.strain_limit)
            })
            .fold(0., f64::max);
        return Ok(
            json!({"config":c,"required_fill":fill,"kg":kg,"util":util,"peak":r.peak_t,
            "diameter":r.diameter,"virial":r.virial_residual,"violations":r.violations,
            "energy":r.energy_kwh,"bearing":bearing(&c,&r),"strain":r.strain}),
        );
    }
    if q["mode"] != "full" && q["mode"] != "local" {
        return Err("Unknown mode".into());
    }
    let integrated = q["integrate"].as_bool().unwrap_or(true);
    let r = if q.get("ring").is_some() {
        let s: ring::Ring = serde_json::from_value(q["ring"].clone()).map_err(|e| e.to_string())?;
        solver::evaluate_with(&c, level, integrated, &s)?
    } else if spatial {
        let s = truss::TrussMembraneModel {
            stations,
            screen: q["mode"] == "local",
        };
        solver::evaluate_with(&c, level, integrated, &s)?
    } else {
        solver::evaluate(&c, level, integrated)?
    };
    let mut out = serde_json::to_value(&r).map_err(|e| e.to_string())?;
    out["bearing_mpa"] = json!(bearing(&c, &r));
    Ok(out)
}
fn bearing(c: &Config, r: &solver::ResultSet) -> f64 {
    r.loads
        .iter()
        .zip(&r.packs)
        .map(|(l, p)| {
            if !p.path.is_empty() {
                (l.strain - c.strand_thickness / (2. * p.bend_radius - p.build.hypot(p.height)))
                    * c.sc.transverse_young
            } else if p.helix.is_some() {
                // Conservative upper estimate from strain, including the bending floor.
                l.strain * c.sc.transverse_young
            } else {
                let axial = c.concentration * l.axial_section_n
                    / (PI * (p.outer().powi(2) - p.radius.powi(2)));
                let inner = c.concentration * l.inward_n / (2. * PI * p.radius * p.height);
                let outer = l.outward_n / (2. * PI * p.outer() * p.height);
                axial.max(inner).max(outer)
            }
        })
        .fold(0., f64::max)
        / 1e6
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut out = io::BufWriter::new(io::stdout().lock());
    for q in serde_json::Deserializer::from_reader(io::stdin().lock()).into_iter::<Value>() {
        let r = run(&q?).unwrap_or_else(|e| json!({"error":e}));
        serde_json::to_writer(&mut out, &r)?;
        writeln!(&mut out)?;
        out.flush()?;
    }
    Ok(())
}

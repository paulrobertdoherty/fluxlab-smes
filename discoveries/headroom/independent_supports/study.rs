//! Single-threaded study driver. Accept pretty-printed requests and JSON Lines.
use em::{cross, Mesh};
use fluxlab::solver::{critical_j, envelope, evaluate_with};
use fluxlab::{em, mechanics, model};
use mechanics::{BodyLoad, Loads, StructuralModel};
use model::*;
use serde_json::{json, Value};
use std::{
    f64::consts::PI,
    io::{self, Write},
};
#[path = "../../../target/support/shapes.rs"]
mod shapes;
#[path = "../../../target/support/solver.rs"]
mod solver;
#[path = "../../../target/support/truss.rs"]
mod truss;

#[derive(Clone, Copy, PartialEq)]
pub enum Mode {
    Screen,
    Clp,
    Native,
}

extern "C" {
    fn fields(n: i32, x: *const [f64; 6], core: f64, r: *mut [V3; 3]) -> f64;
}

// Approximate magnetic loads once per geometry. Share across support counts.
fn screen(c: &Config, level: usize, counts: &[usize]) -> Result<Value, String> {
    let packs = geometry(c)?;
    let (diameter, _, _) = envelope(&packs, c);
    if diameter > 40.0 {
        return Err("diameter".to_string());
    }
    let seg = Mesh::new(&packs, level).segments;
    let geo: Vec<_> = seg
        .iter()
        .map(|s| [s.mid[0], s.mid[1], s.mid[2], s.dl[0], s.dl[1], s.dl[2]])
        .collect();
    let mut b = vec![[[0.; 3]; 3]; seg.len()];
    let m = unsafe { fields(seg.len() as i32, geo.as_ptr(), seg[0].core, b.as_mut_ptr()) };
    let target = 36674.23338092743 * 3.6e6;
    let amp = (target / (5e-8 * m)).sqrt();
    let drive = amp * 4. / (c.turns as f64);
    let mut force = vec![[0.; 3]; seg.len()];
    let mut peak = vec![0.0_f64; packs.len()];
    for (i, s) in seg.iter().enumerate() {
        let next = if s.node + 1 == s.loop_size {
            i - s.node
        } else {
            i + 1
        };
        for k in 0..2 {
            let f = scale(cross(s.dl, b[i][k]), 5e-8 * amp * amp);
            let t = 0.5 + (2. * k as f64 - 1.) / 12f64.sqrt();
            force[i] = add(force[i], scale(f, 1. - t));
            force[next] = add(force[next], scale(f, t));
        }
        peak[s.coil] = peak[s.coil]
            .max(1e-7 * amp * norm(b[i][2]) + 8e-7 * amp / (c.build * c.height / PI).sqrt());
    }
    let body: Vec<_> = seg
        .iter()
        .zip(force)
        .map(|(s, f)| BodyLoad {
            force: f,
            coil: s.coil,
            position: sub(s.mid, scale(s.dl, 0.5)),
            radius: 0.,
            axial_coordinate: 0.,
            radial_unit: [0.; 3],
            radial_n: 0.,
            axial_n: 0.,
            volume_m3: 0.,
        })
        .collect();
    let mut cases = vec![];
    let volume = packs.iter().map(Pack::volume).sum::<f64>();
    for &stations in counts {
        let mut loads = vec![Loads::default(); packs.len()];
        let design = truss::TrussMembraneModel {
            stations,
            mode: Mode::Screen,
        };
        let resp = design.solve(c, &packs, &body, &mut loads)?;
        let mut fill = 0.05_f64;
        let mut bearing = 0.0_f64;
        for (i, l) in loads.iter().enumerate() {
            // The reported compression also includes titanium strut stresses.
            let bend =
                c.strand_thickness / (2. * (packs[i].bend_radius - c.build.hypot(c.height) / 2.));
            bearing = bearing.max((l.strain - bend) * c.sc.transverse_young);
            let jc = critical_j(&c.sc, peak[i], 0., l.strain);
            fill = fill.max(if jc <= 0. {
                2.
            } else {
                amp * 4. / (c.build * c.height * jc * 0.84)
            });
        }
        let beam = resp
            .structures
            .iter()
            .filter(|s| s.kind == "winding beam")
            .map(|s| s.mass)
            .sum::<f64>();
        let local = resp.mass.reinforcement + resp.mass.supports;
        let pack = volume * (1500. + (c.sc.density - 1500.) * fill);
        cases.push(
            json!({"n":stations,"fill":fill,"bearing":bearing/1e6,"beam":beam,
                     "attachments":local-beam,"pack":pack}),
        );
    }
    Ok(
        json!({"cases":cases,"drive":drive,"peak":peak.iter().copied().fold(0.,f64::max),"diameter":diameter}),
    )
}

fn run(q: Value) -> Result<Value, String> {
    let c: Config = serde_json::from_value(q["config"].clone()).map_err(|e| e.to_string())?;
    let level = q["level"].as_u64().ok_or("missing level")? as usize;
    let counts: Vec<usize> =
        serde_json::from_value(q["counts"].clone()).map_err(|e| e.to_string())?;
    if !(1..=10).contains(&level)
        || c.coupling != Coupling::Decoupled
        || c.family != "contour_toroid"
        || !c.contour.as_ref().is_some_and(|s| s.continuous)
        || counts
            .iter()
            .any(|&v| v < 12 || v > 512 || v * c.count > 512)
    {
        return Err("Invalid study parameters".into());
    }
    let mode = match q["mode"].as_str() {
        Some("screen") => return screen(&c, level, &counts),
        Some("native") => Mode::Native,
        Some("clp") => Mode::Clp,
        _ => return Err("Expected screen, clp, or native".into()),
    };
    if counts.len() != 1 {
        return Err("Select one station count for a full solve".into());
    }
    let truss = truss::TrussMembraneModel {
        mode,
        stations: counts[0],
    };
    if q.get("loads").is_some() {
        return replay(&q, &c, &truss);
    }
    let result = evaluate_with(&c, level, q["integrate"].as_bool().unwrap_or(true), &truss)?;
    serde_json::to_value(&result).map_err(|e| e.to_string())
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut output = io::BufWriter::new(io::stdout().lock());
    let requests = serde_json::Deserializer::from_reader(io::stdin().lock()).into_iter::<Value>();
    for request in requests {
        let r = run(request?).unwrap_or_else(|e| json!({"error":e}));
        serde_json::to_writer(&mut output, &r)?;
        output.write_all(b"\n")?;
        output.flush()?;
    }
    Ok(())
}
// Evaluate full truss for the exact, fixed electromagnetic loading of a prior solution.
fn replay(q: &Value, c: &Config, design: &truss::TrussMembraneModel) -> Result<Value, String> {
    let positions: &Vec<Value> = q["loads"].as_array().ok_or("missing forces")?;
    let packs = geometry(c)?;
    let per_pack = 4
        * (16 + 4 * q["level"].as_u64().ok_or("missing level")? as usize)
        * c.pitch_number as usize;
    if positions.len() != per_pack * packs.len() {
        return Err("Unexpected number of saved force nodes".into());
    }
    let mut loads = Vec::with_capacity(positions.len());
    for (i, v) in positions.iter().enumerate() {
        let coil = i / per_pack;
        if v[2].as_u64() != Some(coil as u64) {
            return Err("Saved nodes must be grouped by winding bundle".into());
        }
        loads.push(BodyLoad {
            position: serde_json::from_value(v[0].clone()).map_err(|e| e.to_string())?,
            force: serde_json::from_value(v[1].clone()).map_err(|e| e.to_string())?,
            coil,
            radius: 0.,
            axial_coordinate: 0.,
            radial_unit: [0.; 3],
            radial_n: 0.,
            axial_n: 0.,
            volume_m3: 0.,
        });
    }
    let mut fields = vec![Loads::default(); packs.len()];
    let resp = design.solve(c, &packs, &loads, &mut fields)?;
    let mut diameter = envelope(&packs, c).0;
    let mut beam = 0.;
    for part in resp.structures {
        if part.kind == "winding beam" {
            beam += part.mass;
        }
        for point in part.link.unwrap() {
            diameter = diameter.max(2. * (point[0].hypot(point[1]) + part.outer));
        }
    }
    Ok(
        json!({"mass":resp.mass,"mass_kg":resp.mass.total(),"violations":resp.violations,"beam":beam,
    "diameter":diameter,"loads":fields,"virial_j":resp.stress_integral_j}),
    )
}

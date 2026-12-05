//! Newline-delimited JSON-RPC over stdio. Stdout is reserved for protocol frames.
use crate::headless;
use fluxlab::{model::*, optimizer::*};
use rayon::prelude::*;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
const VERSION: &str = "2025-11-25";
fn object(fields: Value, required: &[&str]) -> Value {
    json!({"type":"object","properties":fields,"required":required,"additionalProperties":false})
}
fn schema(v: &Value) -> Value {
    match v {
        Value::Object(map) => {
            json!({"type":"object","properties":map.iter().map(|(k,v)|(k.clone(),schema(v))).collect::<serde_json::Map<_,_>>()})
        }
        Value::Array(a) => {
            json!({"type":"array","items":a.first().map(schema).unwrap_or(json!({}))})
        }
        Value::Number(n) => json!({"type":if n.is_f64(){"number"}else{"integer"}}),
        Value::Bool(_) => json!({"type":"boolean"}),
        Value::String(_) => json!({"type":"string"}),
        Value::Null => json!({}),
    }
}
fn catalog() -> Value {
    let mut conf = schema(&json!(default_config()));
    conf["properties"]["sc"]["description"] =
        json!("Full superconducting material record returned by list_materials");
    conf["properties"]["family"] = json!({"enum":["single","coaxial","pancake","concentric","opposing","freeform","toroidal","helical","contour_toroid","curve_3d"]});
    conf["properties"]["contour"] = schema(&json!(fluxlab::shapes::Contour::circle(0.3)));
    conf["properties"]["curves"] = schema(&json!([fluxlab::shapes::SpaceCurve::circle(0.3)]));
    conf["properties"]["poses"] = schema(&json!([Pose::default()]));
    conf["properties"]["coupling"] = json!({"enum":["bonded","decoupled"]});
    for key in ["mass", "diameter", "height", "min_kwh", "stray_mt"] {
        conf["properties"]["limits"]["properties"][key] =
            json!({"type":["number","null"],"minimum":0});
    }
    for key in [
        "height",
        "radius",
        "build",
        "band",
        "former",
        "current",
        "prestress_mpa",
    ] {
        conf["properties"]["poses"]["items"]["properties"][key] = json!({"type":["number","null"]});
    }
    conf["properties"]["poses"]["items"]["properties"]["turns"] =
        json!({"type":["integer","null"],"minimum":1});
    let vector = json!({"type":"array","minItems":3,"maxItems":3,"items":{"type":"number"}});
    conf["properties"]["keep_out"] = json!({"type":"array","maxItems":32,"items":object(json!({"center":vector,"radius":{"type":"number","exclusiveMinimum":0}}),&["center","radius"])});
    for key in ["a", "b", "c", "d", "alpha"] {
        let len = if key == "alpha" { 3 } else { 4 };
        conf["properties"]["contour"]["properties"][key] =
            json!({"type":"array","minItems":len,"maxItems":len,"items":{"type":"number"}});
    }
    conf["properties"]["curves"]["maxItems"] = json!(8);
    conf["properties"]["curves"]["items"]["properties"]["center"] = vector.clone();
    for key in ["u", "v"] {
        conf["properties"]["curves"]["items"]["properties"][key] =
            json!({"type":"array","minItems":4,"maxItems":4,"items":vector});
    }
    conf["required"] = json!([
        "family",
        "count",
        "radius",
        "build",
        "height",
        "gap",
        "turns",
        "current",
        "connection",
        "band",
        "former",
        "fill",
        "prestress_mpa",
        "auxiliary_mass",
        "major_radius",
        "safety",
        "concentration",
        "sc",
        "reinforcement",
        "support",
        "limits"
    ]);
    let mut study = schema(&json!(default_search()));
    study["properties"]["config"] = conf.clone();
    study["required"] = json!(["config", "bounds", "budget", "seed", "algorithm"]);
    study["properties"]["auto_size"] = json!({"type":"boolean"});
    study["properties"]["algorithm"] =
        json!({"enum":["de","grid","ga","nsga2","map_elites","tournament","cmaes"]});
    study["properties"]["budget"] = json!({"type":"integer","minimum":1,"maximum":10000});
    study["properties"]["families"] = json!({"type":"array","uniqueItems":true,"items":{"enum":["freeform","helical","toroidal","curve_3d","contour_toroid"]}});
    let auto = json!({"type":"boolean","default":false});
    let array = |lo, hi| json!({"type":"array","minItems":lo,"maxItems":hi,"items":conf});
    let tool = |name, description, input| json!({"name":name,"description":description,"inputSchema":input});
    json!({"tools":[
        tool("list_materials","Material catalog, specific tensile strengths and a complete starter configuration.",object(json!({}),&[])),
        tool("evaluate_config","Verified physics, sized configuration and bottleneck diagnostics.",object(json!({"config":conf,"auto_size":auto}),&["config"])),
        tool("evaluate_batch","Evaluate 1–256 independent configurations in order.",object(json!({"configs":array(1,256),"auto_size":auto}),&["configs"])),
        tool("compare_designs","Compare 2–8 designs against the first design.",object(json!({"configs":array(2,8),"auto_size":auto}),&["configs"])),
        tool("run_evolution","Run a seeded study of up to 10000 trials. Returns ranked designs, family champions, frontier, niches and rejection counts.",object(json!({"study":study}),&["study"])),
        tool("export_to_workspace","Atomically replace the local workbench workspace JSON with a configuration.",object(json!({"config":conf}),&["config"]))
    ]})
}
fn call(name: &str, args: &Value) -> Result<Value, String> {
    let a = args.as_object().ok_or("Arguments must be an object")?;
    let allowed: &[&str] = match name {
        "list_materials" => &[],
        "evaluate_config" => &["config", "auto_size"],
        "evaluate_batch" | "compare_designs" => &["configs", "auto_size"],
        "run_evolution" => &["study"],
        "export_to_workspace" => &["config"],
        _ => return Err("Unknown tool".into()),
    };
    if a.keys().any(|k| !allowed.contains(&k.as_str())) {
        return Err("Unexpected tool argument".into());
    }
    let auto = a
        .get("auto_size")
        .map(|v| v.as_bool().ok_or("auto_size must be boolean"))
        .transpose()?
        .unwrap_or(false);
    match name {
        "list_materials" => {
            let summarize = |m: &Material| {
                let mut v = json!(m);
                v["specificTensileJPerKg"] = json!(m.tensile / m.density);
                v
            };
            Ok(
                json!({"superconductors":database().superconductors.iter().map(summarize).collect::<Vec<_>>(),"structures":database().structures.iter().map(summarize).collect::<Vec<_>>(),"default_config":default_config()}),
            )
        }
        "evaluate_config" => headless::evaluate_one(
            serde_json::from_value(args["config"].clone()).map_err(|e| e.to_string())?,
            auto,
        ),
        "evaluate_batch" | "compare_designs" => {
            let list = args["configs"].as_array().ok_or("Expected configs array")?;
            let compare = name == "compare_designs";
            let (lo, hi) = if compare { (2, 8) } else { (1, 256) };
            if !(lo..=hi).contains(&list.len()) {
                return Err(format!("Expected {lo} to {hi} configurations"));
            }
            let results: Vec<_> = list
                .par_iter()
                .map(|v| {
                    serde_json::from_value(v.clone())
                        .map_err(|e| e.to_string())
                        .and_then(|c| headless::evaluate_one(c, auto))
                })
                .collect();
            if !compare {
                return Ok(
                    json!({"results":results.into_iter().map(|v|v.unwrap_or_else(|e|json!({"error":e}))).collect::<Vec<_>>()}),
                );
            }
            let rows: Vec<_> = results.into_iter().collect::<Result<_, _>>()?;
            let diffs: Vec<_> = rows
                .iter()
                .map(|row| {
                    let mut diff = json!({});
                    for k in [
                        "wh_kg",
                        "mass_kg",
                        "energy_j",
                        "virial_residual",
                        "crushing_ratio",
                        "current_margin",
                        "structural_wh_kg",
                    ] {
                        diff[k] = json!(
                            row["result"][k].as_f64().unwrap()
                                - rows[0]["result"][k].as_f64().unwrap()
                        );
                    }
                    diff
                })
                .collect();
            Ok(json!({"designs":rows,"delta_from_first":diffs}))
        }
        "run_evolution" => {
            let s: Search =
                serde_json::from_value(args["study"].clone()).map_err(|e| e.to_string())?;
            if s.budget > 10000 {
                return Err("MCP budget exceeds 10000".into());
            }
            Ok(json!(run_search(&s, |_| {}, || false)?))
        }
        "export_to_workspace" => {
            let c: Config =
                serde_json::from_value(args["config"].clone()).map_err(|e| e.to_string())?;
            geometry(&c)?;
            let path = headless::workspace();
            headless::atomic_json(&path, &c).map_err(|e| e.to_string())?;
            Ok(json!({"path":path,"route":"/api/workspace"}))
        }
        _ => unreachable!(),
    }
}
fn error(id: &Value, code: i32, message: &str) -> Value {
    json!({"jsonrpc":"2.0","id":id,"error":{"code":code,"message":message}})
}
#[derive(Default)]
struct Session {
    initialized: bool,
    ready: bool,
}
impl Session {
    fn dispatch(&mut self, req: Value) -> Option<Value> {
        let id = &req["id"];
        if req["jsonrpc"] != "2.0"
            || !req["method"].is_string()
            || req.get("id").is_some() && !(id.is_string() || id.is_i64() || id.is_u64())
        {
            return Some(error(&Value::Null, -32600, "Invalid JSON-RPC request"));
        }
        let method = req["method"].as_str().unwrap();
        if req.get("id").is_none() {
            if method == "notifications/initialized" && self.initialized {
                self.ready = true;
            }
            return None;
        }
        let params = &req["params"];
        if !params.is_null() && !params.is_object() {
            return Some(error(id, -32602, "Expected parameter object"));
        }
        let result = match method {
            "initialize" if !self.initialized => {
                if !params["protocolVersion"].is_string()
                    || !params["capabilities"].is_object()
                    || !params["clientInfo"]["name"].is_string()
                    || !params["clientInfo"]["version"].is_string()
                {
                    return Some(error(id, -32602, "Invalid initialize parameters"));
                }
                self.initialized = true;
                let requested = params["protocolVersion"].as_str().unwrap();
                let v = if ["2024-11-05", "2025-03-26", "2025-06-18", VERSION].contains(&requested)
                {
                    requested
                } else {
                    VERSION
                };
                json!({"protocolVersion":v,"capabilities":{"tools":{}},"serverInfo":{"name":"fluxlab","version":env!("CARGO_PKG_VERSION")}})
            }
            "ping" => json!({}),
            _ if !self.ready => {
                return Some(error(id, -32002, "Server has not completed initialization"))
            }
            "tools/list" => catalog(),
            "tools/call" => {
                let Some(name) = params["name"].as_str() else {
                    return Some(error(id, -32602, "Missing tool name"));
                };
                if ![
                    "list_materials",
                    "evaluate_config",
                    "evaluate_batch",
                    "compare_designs",
                    "run_evolution",
                    "export_to_workspace",
                ]
                .contains(&name)
                {
                    return Some(error(id, -32602, "Unknown tool"));
                }
                let empty = json!({});
                match call(name, params.get("arguments").unwrap_or(&empty)) {
                    Ok(v) => {
                        json!({"content":[{"type":"text","text":v.to_string()}],"structuredContent":v,"isError":false})
                    }
                    Err(e) => json!({"content":[{"type":"text","text":e}],"isError":true}),
                }
            }
            _ => return Some(error(id, -32601, "Method not found")),
        };
        Some(json!({"jsonrpc":"2.0","id":id,"result":result}))
    }
}
pub fn serve() -> Result<(), headless::Error> {
    let mut state = Session::default();
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let reply = match serde_json::from_str(&line?) {
            Ok(v) => state.dispatch(v),
            Err(_) => Some(error(&Value::Null, -32700, "Parse error")),
        };
        if let Some(v) = reply {
            serde_json::to_writer(&mut out, &v)?;
            writeln!(out)?;
            out.flush()?;
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn lifecycle_tools_errors_and_batch() {
        let mut s = Session::default();
        let request = |m: &str, p: Value| json!({"jsonrpc":"2.0","id":3,"method":m,"params":p});
        assert!(s.dispatch(request("tools/list", json!({}))).unwrap()["error"].is_object());
        let init = request(
            "initialize",
            json!({"protocolVersion":VERSION,"capabilities":{},"clientInfo":{"name":"test","version":"1"}}),
        );
        assert_eq!(
            s.dispatch(init).unwrap()["result"]["protocolVersion"],
            VERSION
        );
        assert!(s
            .dispatch(json!({"jsonrpc":"2.0","method":"notifications/initialized"}))
            .is_none());
        assert_eq!(
            s.dispatch(request("tools/list", json!({}))).unwrap()["result"]["tools"]
                .as_array()
                .unwrap()
                .len(),
            6
        );
        let mut call = |name: &str, args: Value| {
            s.dispatch(request("tools/call", json!({"name":name,"arguments":args})))
                .unwrap()
        };
        assert_eq!(call("bad", json!({}))["error"]["code"], -32602);
        let c = default_config();
        let one = call("evaluate_config", json!({"config":c,"auto_size":true}));
        assert_eq!(one["result"]["isError"], false);
        let batch = call("evaluate_batch", json!({"configs":[c,{}]}));
        assert!(
            batch["result"]["structuredContent"]["results"][0]["result"]["diagnostics"].is_object()
        );
        assert!(batch["result"]["structuredContent"]["results"][1]["error"].is_string());
        let mut study = default_search();
        study.budget = 2;
        study.algorithm = "ga".into();
        assert_eq!(
            call("run_evolution", json!({"study":study}))["result"]["structuredContent"]
                ["evaluated"],
            2
        );
        assert_eq!(
            call("compare_designs", json!({"configs":[c,c]}))["result"]["structuredContent"]
                ["delta_from_first"][1]["wh_kg"],
            0.
        );
        assert_eq!(
            call("evaluate_batch", json!({"configs":[]}))["result"]["isError"],
            true
        );
    }
}

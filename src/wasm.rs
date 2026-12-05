//! A small, length-checked JSON ABI. Each worker owns its solver and search state.
use crate::{model::*, optimizer::*, solver::*};
use serde_json::{json, Value};
use std::cell::RefCell;
thread_local! {static SEARCH:RefCell<Option<Engine>>=const{RefCell::new(None)};static SETTINGS:RefCell<Option<Search>>=const{RefCell::new(None)};}
#[no_mangle]
pub extern "C" fn allocate(len: usize) -> *mut u8 {
    Box::into_raw(vec![0u8; len].into_boxed_slice()) as *mut u8
}
#[no_mangle]
pub unsafe extern "C" fn release(ptr: *mut u8, len: usize) {
    drop(Box::from_raw(std::ptr::slice_from_raw_parts_mut(ptr, len)))
}
fn read<T: serde::de::DeserializeOwned>(v: Value) -> Result<T, String> {
    serde_json::from_value(v).map_err(|e| e.to_string())
}
fn process(v: Value) -> Result<Value, String> {
    let args = v["args"].clone();
    match v["op"].as_str().unwrap_or("") {
        "freeform" => Ok(json!(to_freeform(&read(args)?)?)),
        "import" => import_design(args, 2048),
        "defaults" => Ok(json!(default_search())),
        "evaluate" => {
            let c: Config = read(args)?;
            Ok(json!(verified_evaluation(&c)?))
        }
        "map" => {
            let c: Config = read(args)?;
            Ok(json!(field_map(&c, 57)?))
        }
        "start" => {
            let e = Engine::new(read(args)?)?;
            let p = e.progress();
            SEARCH.with(|s| s.replace(Some(e)));
            Ok(json!(p))
        }
        "settings" => {
            let mut s: Search = read(args)?;
            s.prepare()?;
            s.validate()?;
            SETTINGS.with(|v| v.replace(Some(s)));
            Ok(Value::Null)
        }
        "score" => SETTINGS.with(|s| {
            let b = s.borrow();
            let cfg = b.as_ref().ok_or("Missing worker settings")?;
            Ok(json!(score(cfg, read(args)?)))
        }),
        "next" | "accept" | "finish" => SEARCH.with(|s| {
            let mut borrow = s.borrow_mut();
            let e = borrow.as_mut().ok_or("No active search")?;
            match v["op"].as_str().unwrap() {
                "next" => Ok(json!(e.propose())),
                "accept" => Ok(json!(e.accept(read(args)?)?)),
                _ => Ok(json!(e.report(args.as_bool().unwrap_or(false)))),
            }
        }),
        _ => Err("Unknown solver operation".into()),
    }
}
#[no_mangle]
pub unsafe extern "C" fn compute(ptr: *const u8, len: usize) -> *mut u8 {
    let input = std::slice::from_raw_parts(ptr, len);
    let result = serde_json::from_slice(input)
        .map_err(|e| e.to_string())
        .and_then(process);
    let data = serde_json::to_vec(&match result {
        Ok(v) => json!({"value":v}),
        Err(e) => json!({"error":e}),
    })
    .unwrap();
    let mut bytes = Vec::with_capacity(4 + data.len());
    bytes.extend_from_slice(&(data.len() as u32).to_le_bytes());
    bytes.extend(data);
    Box::into_raw(bytes.into_boxed_slice()) as *mut u8
}

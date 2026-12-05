use fluxlab::{model::default_config, optimizer::default_search};
use serde_json::{json, Value};
use std::{
    fs,
    io::Write,
    path::Path,
    process::{Command, Stdio},
};

#[test]
fn replay_interrupted_journal_and_drive_stdio() {
    let dir = std::env::temp_dir().join(format!("fluxlab-headless-test-{}", std::process::id()));
    fs::create_dir(&dir).unwrap();
    let exe = env!("CARGO_BIN_EXE_fluxlab");
    let run = |args: &[&str]| {
        let result = Command::new(exe)
            .args(args)
            .current_dir(&dir)
            .output()
            .unwrap();
        assert!(
            result.status.success(),
            "{}",
            String::from_utf8_lossy(&result.stderr)
        );
        result.stdout
    };
    let mut study = default_search();
    study.algorithm = "cmaes".into();
    study.budget = 10;
    study.population = 4;
    fs::write(dir.join("study.json"), serde_json::to_vec(&study).unwrap()).unwrap();
    run(&[
        "evolve",
        "study.json",
        "--checkpoint",
        "full.jsonl",
        "--out",
        "full.json",
    ]);
    let log = fs::read_to_string(dir.join("full.jsonl")).unwrap();
    assert_eq!(log.lines().count(), 4);
    let truncated = log.lines().take(2).collect::<Vec<_>>().join("\n") + "\n[{\"partial\":";
    fs::write(dir.join("stopped.jsonl"), truncated).unwrap();
    run(&[
        "evolve",
        "study.json",
        "--resume",
        "stopped.jsonl",
        "--out",
        "resumed.json",
    ]);
    assert_eq!(
        fs::read(dir.join("full.json")).unwrap(),
        fs::read(dir.join("resumed.json")).unwrap()
    );
    let config = default_config();
    let input = format!("{}\ninvalid\n", serde_json::to_string(&config).unwrap());
    fs::write(dir.join("batch.jsonl"), input).unwrap();
    let output = String::from_utf8(run(&["batch", "batch.jsonl"])).unwrap();
    let rows: Vec<Value> = output
        .lines()
        .map(|s| serde_json::from_str(s).unwrap())
        .collect();
    assert_eq!(rows[0]["result"]["model"], "band_former");
    assert_eq!(rows[1]["line"], 2);
    assert!(rows[1]["error"].is_string());
    let mut server = Command::new(exe)
        .arg("mcp")
        .current_dir(&dir)
        .env("FLUXLAB_WORKSPACE", dir.join("workspace.json"))
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .unwrap();
    {
        let mut input = server.stdin.take().unwrap();
        writeln!(input, "invalid").unwrap();
        for req in [
            json!({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"validation","version":"1"}}}),
            json!({"jsonrpc":"2.0","method":"notifications/initialized"}),
            json!({"jsonrpc":"2.0","id":"save","method":"tools/call","params":{"name":"export_to_workspace","arguments":{"config":config}}}),
        ] {
            writeln!(input, "{req}").unwrap();
        }
    }
    let output = server.wait_with_output().unwrap();
    assert!(output.status.success());
    let frames: Vec<Value> = std::str::from_utf8(&output.stdout)
        .unwrap()
        .lines()
        .map(|s| serde_json::from_str(s).unwrap())
        .collect();
    assert_eq!(frames.len(), 3);
    assert_eq!(frames[0]["error"]["code"], -32700);
    assert_eq!(frames[2]["id"], "save");
    assert_eq!(frames[2]["result"]["isError"], false);
    assert!(Path::new(&dir.join("workspace.json")).exists());
    let stored: Value =
        serde_json::from_slice(&fs::read(dir.join("workspace.json")).unwrap()).unwrap();
    assert_eq!(stored, json!(config));
    fs::remove_dir_all(dir).unwrap();
}

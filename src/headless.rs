//! Native compute commands. A journal contains an immutable study header
//! followed by one complete, ordered generation per line.
use fluxlab::{model::*, optimizer::*, solver::*};
use rayon::prelude::*;
use serde::{de::DeserializeOwned, Serialize};
use serde_json::{json, Value};
use std::{
    fs::{File, OpenOptions},
    io::{self, BufRead, BufReader, Write},
    path::{Path, PathBuf},
    sync::atomic::{AtomicBool, AtomicU64, Ordering},
};
pub type Error = Box<dyn std::error::Error>;
static STOP: AtomicBool = AtomicBool::new(false);
static TEMP: AtomicU64 = AtomicU64::new(0);
#[cfg(unix)]
extern "C" fn interrupt(_: libc::c_int) {
    STOP.store(true, Ordering::Relaxed);
}
#[cfg(windows)]
unsafe extern "system" fn interrupt(event: u32) -> i32 {
    if event <= 1 {
        STOP.store(true, Ordering::Relaxed);
        1
    } else {
        0
    }
}
fn catch_interrupt() -> io::Result<()> {
    #[cfg(unix)]
    unsafe {
        let mut action: libc::sigaction = std::mem::zeroed();
        action.sa_sigaction = interrupt as *const () as usize;
        libc::sigemptyset(&mut action.sa_mask);
        if libc::sigaction(libc::SIGINT, &action, std::ptr::null_mut()) != 0 {
            return Err(io::Error::last_os_error());
        }
    }
    #[cfg(windows)]
    unsafe {
        #[link(name = "Kernel32")]
        extern "system" {
            fn SetConsoleCtrlHandler(
                handler: Option<unsafe extern "system" fn(u32) -> i32>,
                add: i32,
            ) -> i32;
        }
        if SetConsoleCtrlHandler(Some(interrupt), 1) == 0 {
            return Err(io::Error::last_os_error());
        }
    }
    Ok(())
}
pub fn load<T: DeserializeOwned>(path: &Path) -> Result<T, Error> {
    Ok(serde_json::from_reader(BufReader::new(File::open(path)?))?)
}
pub fn atomic_json(path: &Path, v: &impl Serialize) -> Result<(), Error> {
    let name = path
        .file_name()
        .ok_or("Expected a file path")?
        .to_string_lossy();
    let temp = path.with_file_name(format!(
        ".{name}.{}.{}.tmp",
        std::process::id(),
        TEMP.fetch_add(1, Ordering::Relaxed)
    ));
    let mut f = File::create_new(&temp)?;
    let result = (|| -> Result<(), Error> {
        serde_json::to_writer(&mut f, v)?;
        writeln!(f)?;
        f.sync_all()?;
        std::fs::rename(&temp, path)?;
        Ok(())
    })();
    if result.is_err() {
        let _ = std::fs::remove_file(temp);
    }
    result
}
pub fn workspace() -> PathBuf {
    std::env::var_os("FLUXLAB_WORKSPACE")
        .map(PathBuf::from)
        .unwrap_or_else(|| "fluxlab-workspace.json".into())
}
pub fn evaluate_one(c: Config, auto: bool) -> Result<Value, String> {
    let config = if auto {
        size_structure(&c, |_, _| false)?
    } else {
        c
    };
    let result = verified_evaluation(&config)?;
    Ok(json!({"config":config,"result":result}))
}
pub fn batch(path: &Path) -> Result<(), Error> {
    let mut lines = BufReader::new(File::open(path)?).lines().enumerate();
    let mut stdout = io::BufWriter::new(io::stdout().lock());
    loop {
        let chunk: Vec<_> = lines.by_ref().take(64).collect();
        if chunk.is_empty() {
            break;
        }
        let results: Vec<_> = chunk
            .into_par_iter()
            .map(|(i, line)| {
                let parsed: Result<Value, String> = (|| {
                    let v: Value = serde_json::from_str(&line.map_err(|e| e.to_string())?)
                        .map_err(|e| e.to_string())?;
                    let auto = v
                        .get("auto_size")
                        .map(|v| v.as_bool().ok_or("auto_size must be boolean"))
                        .transpose()?
                        .unwrap_or(false);
                    evaluate_one(
                        serde_json::from_value(v.get("config").cloned().unwrap_or(v))
                            .map_err(|e| e.to_string())?,
                        auto,
                    )
                })();
                match parsed {
                    Ok(mut v) => {
                        v["line"] = json!(i + 1);
                        v
                    }
                    Err(e) => json!({"line":i+1,"error":e}),
                }
            })
            .collect();
        for r in results {
            serde_json::to_writer(&mut stdout, &r)?;
            writeln!(stdout)?;
        }
        stdout.flush()?;
    }
    Ok(())
}
fn open_journal(path: &Path, create: bool, append: bool) -> io::Result<File> {
    let mut options = OpenOptions::new();
    options.create_new(create).read(true).append(append);
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        options.share_mode(0);
    }
    let f = options.open(path)?;
    #[cfg(unix)]
    {
        use std::os::fd::AsRawFd;
        if unsafe { libc::flock(f.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } != 0 {
            return Err(io::Error::new(
                io::ErrorKind::WouldBlock,
                "Checkpoint is in use",
            ));
        }
    }
    Ok(f)
}
fn new_journal(path: &Path, header: &Value) -> Result<File, Error> {
    let mut f = open_journal(path, true, true)?;
    serde_json::to_writer(&mut f, header)?;
    writeln!(f)?;
    f.sync_data()?;
    Ok(f)
}
pub fn evolve(args: &[String]) -> Result<(), Error> {
    let path = Path::new(args.first().ok_or("Supply a study JSON file")?);
    let mut study: Search = load(path)?;
    let (mut checkpoint, mut resume, mut output) = (None, None, None);
    let mut flags = args[1..].chunks_exact(2);
    for pair in &mut flags {
        let v = Some(Path::new(&pair[1]));
        match pair[0].as_str() {
            "--top-k" => study.top_k = pair[1].parse()?,
            "--budget" => study.budget = pair[1].parse()?,
            "--checkpoint" => checkpoint = v,
            "--resume" => resume = v,
            "--out" => output = v,
            _ => return Err(format!("Unknown evolve option {}", pair[0]).into()),
        }
    }
    if !flags.remainder().is_empty() {
        return Err("Missing evolve option value".into());
    }
    let same = |a: &Path, b: &Path| {
        a == b
            || a.canonicalize()
                .ok()
                .zip(b.canonicalize().ok())
                .is_some_and(|(a, b)| a == b)
    };
    if output.is_some_and(|out| {
        [Some(path), checkpoint, resume]
            .into_iter()
            .flatten()
            .any(|p| same(p, out))
    }) {
        return Err("Result file overlaps an input or checkpoint".into());
    }
    let mut engine = Engine::new(study.clone())?;
    let header = json!({"format":"fluxlab-generations-v1","version":env!("CARGO_PKG_VERSION"),"study":study});
    let mut journal = None;
    catch_interrupt()?;
    if let Some(input) = resume {
        let dest = checkpoint.unwrap_or(input);
        let inplace = same(dest, input);
        let f = open_journal(input, false, inplace)?;
        let mut reader = BufReader::new(f);
        let mut line = String::new();
        reader.read_line(&mut line)?;
        if serde_json::from_str::<Value>(&line)? != header {
            return Err("Checkpoint study, version or budget differs".into());
        }

        let mut valid = line.len() as u64;
        if !inplace {
            journal = Some(new_journal(dest, &header)?);
        }
        loop {
            line.clear();
            if reader.read_line(&mut line)? == 0 || !line.ends_with('\n') {
                break;
            }
            let scored: Vec<Scored> = serde_json::from_str(&line)?;
            let trials = engine.propose();
            if trials.len() != scored.len()
                || !trials.iter().zip(&scored).all(|(t, s)| {
                    t.id == s.trial.id && t.values == s.trial.values && t.genome == s.trial.genome
                })
            {
                return Err("Checkpoint generation differs from seeded proposals".into());
            }
            engine.accept(scored)?;
            valid += line.len() as u64;
            if let Some(f) = &mut journal {
                f.write_all(line.as_bytes())?;
            }
        }
        if inplace {
            let f = reader.into_inner();
            f.set_len(valid)?;
            journal = Some(f);
        }
    } else if let Some(dest) = checkpoint {
        journal = Some(new_journal(dest, &header)?);
    }
    while engine.done < engine.total && !STOP.load(Ordering::Relaxed) {
        let batch: Vec<_> = engine
            .propose()
            .into_par_iter()
            .map(|t| score(&engine.search, t))
            .collect();
        if let Some(f) = &mut journal {
            let mut w = io::BufWriter::new(&mut *f);
            serde_json::to_writer(&mut w, &batch)?;
            writeln!(w)?;
            w.flush()?;
            drop(w);
            f.sync_data()?;
        }
        engine.accept(batch)?;
    }
    let report = engine.report(engine.done < engine.total);
    if let Some(out) = output {
        atomic_json(out, &report)?
    } else {
        serde_json::to_writer(io::stdout().lock(), &report)?;
        println!();
    }
    Ok(())
}

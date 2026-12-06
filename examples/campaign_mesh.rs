//! Evaluate installed campaign configurations on the level-7 mesh.
use fluxlab::{model::Config, solver::evaluate};
use std::io::{self, BufRead, Write};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut output = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let config: Config = serde_json::from_str(&line?)?;
        match evaluate(&config, 7, true) {
            Ok(result) => serde_json::to_writer(&mut output, &result)?,
            Err(error) => serde_json::to_writer(&mut output, &serde_json::json!({"error": error}))?,
        }
        output.write_all(b"\n")?;
        output.flush()?;
    }
    Ok(())
}

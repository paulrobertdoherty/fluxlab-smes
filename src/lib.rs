pub mod em;
pub mod model;
pub mod optimizer;
pub mod reference;
pub mod solver;
#[cfg(target_arch = "wasm32")]
mod wasm;

pub mod mechanics;

mod cma;
pub mod evolution;
pub mod shapes;
pub mod truss;

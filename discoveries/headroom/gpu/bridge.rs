//! Synchronous double-precision interface for the study driver only.
//! All buffers stay alive for the entire native call. A native failure stops
//! the worker so a failed launch cannot be recorded as a rejected design.
use crate::em::{Mesh, GW, GX};
use crate::model::{add, norm, scale, V3};
use std::cell::RefCell;
use std::ffi::{c_char, CStr};
use std::time::Instant;

type Segment = [f64; 14];
type Point = [f64; 4];
type Frame = [f64; 15];

extern "C" {
    fn gpu_error() -> *const c_char;
    fn gpu_info(buf: *mut c_char, capacity: i32) -> i32;
    fn gpu_screen(
        n: i32,
        geometry: *const [f64; 6],
        core: f64,
        out: *mut [V3; 3],
        energy: *mut f64,
    ) -> i32;
    fn gpu_matrix(n: i32, segments: *const Segment, bundles: i32, matrix: *mut f64) -> i32;
    fn gpu_fields(
        n: i32,
        segments: *const Segment,
        m: i32,
        points: *const Point,
        out: *mut V3,
    ) -> i32;
    fn gpu_loads(
        n: i32,
        segments: *const Segment,
        m: i32,
        points: *const [f64; 8],
        out: *mut V3,
    ) -> i32;
    fn gpu_pdf(n: i32, frames: *const Frame, m: i32, points: *const Point, out: *mut f64) -> i32;
}

fn check(status: i32) {
    if status != 0 {
        let message = unsafe { CStr::from_ptr(gpu_error()) };
        eprintln!(
            "Electromagnetic backend failed: {}",
            message.to_string_lossy()
        );
        std::process::exit(2);
    }
}

pub fn info() -> String {
    let mut label = [0; 256];
    unsafe {
        check(gpu_info(label.as_mut_ptr(), label.len() as i32));
        CStr::from_ptr(label.as_ptr())
            .to_string_lossy()
            .into_owned()
    }
}

thread_local! {
    static TIMES: RefCell<serde_json::Map<String, serde_json::Value>> = RefCell::default();
}

pub fn timed<T>(name: &str, f: impl FnOnce() -> T) -> T {
    let start = Instant::now();
    let result = f();
    let elapsed = start.elapsed().as_secs_f64();
    TIMES.with(|times| times.borrow_mut().insert(name.into(), elapsed.into()));
    result
}

pub fn take_times() -> serde_json::Value {
    TIMES.with(|times| times.take().into())
}

fn count(n: usize) -> i32 {
    i32::try_from(n).expect("native buffer too large")
}

pub fn screen(geom: &[[f64; 6]], core: f64, out: &mut [[V3; 3]]) -> f64 {
    assert_eq!(geom.len(), out.len());
    let mut energy = 0.;
    timed("screen_kernel", || unsafe {
        check(gpu_screen(
            count(geom.len()),
            geom.as_ptr(),
            core,
            out.as_mut_ptr(),
            &mut energy,
        ));
    });
    assert!(
        energy.is_finite() && energy > 0. && out.iter().flatten().flatten().all(|x| x.is_finite())
    );
    energy
}

fn packed(mesh: &Mesh) -> Vec<Segment> {
    mesh.segments
        .iter()
        .map(|s| {
            let [x, y, z] = s.mid;
            let [u, v, w] = s.direction;
            let [dx, dy, dz] = s.dl;
            [
                x,
                y,
                z,
                u,
                v,
                w,
                s.length,
                s.core,
                s.turns,
                s.amp,
                s.coil as f64,
                dx,
                dy,
                dz,
            ]
        })
        .collect()
}

pub fn matrix(mesh: &Mesh, bundles: usize) -> Vec<Vec<f64>> {
    let seg = packed(mesh);
    let mut out = vec![0.; bundles * bundles];
    unsafe {
        check(gpu_matrix(
            count(seg.len()),
            seg.as_ptr(),
            count(bundles),
            out.as_mut_ptr(),
        ));
    }
    assert!(out.iter().all(|x| x.is_finite()));
    out.chunks_exact(bundles).map(|row| row.to_vec()).collect()
}

fn fields(mesh: &Mesh, points: &[Point]) -> Vec<V3> {
    let seg = packed(mesh);
    let mut out = vec![[0.; 3]; points.len()];
    unsafe {
        check(gpu_fields(
            count(seg.len()),
            seg.as_ptr(),
            count(points.len()),
            points.as_ptr(),
            out.as_mut_ptr(),
        ));
    }
    assert!(out.iter().flatten().all(|x| x.is_finite()));
    out
}

// Issue one batch for all force quadrature points followed by the midpoints.
// The Rust load_case loop consumes weighted forces and midpoint fields
// in this same order, retaining force distribution and current checks.
pub fn loads(mesh: &Mesh) -> std::vec::IntoIter<V3> {
    let mut points = Vec::new();
    for seg in &mesh.segments {
        let n = (norm(seg.dl) / (2. * seg.core)).ceil().clamp(1., 128.) as usize;
        for j in 0..n {
            for (x, w) in GX.into_iter().zip(GW) {
                let t = (j as f64 + (1. + x) / 2.) / n as f64;
                let [a, b, c] = add(seg.mid, scale(seg.dl, t - 0.5));
                let [dx, dy, dz] = seg.dl;
                points.push([a, b, c, seg.core, dx, dy, dz, seg.amp * w / (2. * n as f64)]);
            }
        }
    }
    for seg in &mesh.segments {
        let [a, b, c] = seg.mid;
        points.push([a, b, c, 0., 0., 0., 0., 0.]);
    }
    let seg = packed(mesh);
    let mut out = vec![[0.; 3]; points.len()];
    unsafe {
        check(gpu_loads(
            count(seg.len()),
            seg.as_ptr(),
            count(points.len()),
            points.as_ptr(),
            out.as_mut_ptr(),
        ));
    }
    assert!(out.iter().flatten().all(|x| x.is_finite()));
    out.into_iter()
}

// Preserve FluxLab's whole-space sampling sequence and outer summation.
pub fn integrate(mesh: &Mesh, frames: &[(V3, [V3; 3], V3)], points: &[Point]) -> f64 {
    let packed: Vec<Frame> = frames
        .iter()
        .map(|&(o, axes, s)| {
            let mut frame = [0.; 15];
            frame[..3].copy_from_slice(&o);
            for (i, axis) in axes.iter().enumerate() {
                frame[3 + 3 * i..6 + 3 * i].copy_from_slice(axis);
            }
            frame[12..].copy_from_slice(&s);
            frame
        })
        .collect();
    let mut pdf = vec![0.; points.len()];
    unsafe {
        check(gpu_pdf(
            count(packed.len()),
            packed.as_ptr(),
            count(points.len()),
            points.as_ptr(),
            pdf.as_mut_ptr(),
        ));
    }
    let mut sum = 0.;
    for (field, density) in fields(mesh, points).into_iter().zip(pdf) {
        assert!(density.is_finite() && density > 0.);
        sum += crate::model::dot(field, field) / (2. * crate::em::MU0 * density);
    }
    assert!(sum.is_finite() && sum > 0.);
    sum / points.len() as f64
}

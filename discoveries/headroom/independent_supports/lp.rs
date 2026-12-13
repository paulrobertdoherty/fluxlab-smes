// The Debian CLP C interface uses 32-bit CoinBigIndex. Keep the original
// pair of nonnegative tension and compression variables for every bar.
type Handle = *mut std::ffi::c_void;
extern "C" {
    fn Clp_newModel() -> Handle;
    fn Clp_deleteModel(p: Handle);
    fn Clp_setLogLevel(p: Handle, level: i32);
    fn Clp_scaling(p: Handle, mode: i32);
    fn Clp_setMaximumIterations(p: Handle, steps: i32);
    fn Clp_setPrimalTolerance(p: Handle, tolerance: f64);
    fn Clp_setDualTolerance(p: Handle, tolerance: f64);
    fn Clp_loadProblem(
        p: Handle,
        cols: i32,
        rows: i32,
        starts: *const i32,
        indices: *const i32,
        values: *const f64,
        lower: *const f64,
        upper: *const f64,
        cost: *const f64,
        rhs_lower: *const f64,
        rhs_upper: *const f64,
    );
    fn Clp_dual(p: Handle, values_pass: i32) -> i32;
    fn Clp_isProvenOptimal(p: Handle) -> i32;
    fn Clp_getColSolution(p: Handle) -> *const f64;
}

fn sparse_lp(bars: &[Bar], loads: &[V3]) -> Result<Vec<f64>, String> {
    let scale = loads.iter().flatten().map(|x| x.abs()).fold(0., f64::max);
    if scale < 1e-30 {
        return Ok(vec![0.; bars.len()]);
    }
    // The four final nodes are FluxLab's tetrahedral core. Remove six
    // dependent equations using three noncollinear vertices. No force is
    // applied at these points. The final residual still includes all rows.
    let h = 3 * (loads.len() - 4);
    let omit = [h, h + 1, h + 2, h + 4, h + 5, h + 8];
    let mut rhs = Vec::new();
    let mut mapping = vec![None; 3 * loads.len()];
    for (i, x) in loads.iter().flatten().enumerate() {
        if !omit.contains(&i) {
            mapping[i] = Some(rhs.len() as i32);
            rhs.push(x / scale);
        }
    }
    let mut starts = vec![0];
    let mut indices = vec![];
    let mut values = vec![];
    let mut costs = vec![];
    for bar in bars {
        for (k, sign) in [1., -1.].into_iter().enumerate() {
            for (node, s) in [(bar.i, -sign), (bar.j, sign)] {
                for axis in 0..3 {
                    if let Some(row) = mapping[node * 3 + axis] {
                        indices.push(row);
                        values.push(s * bar.dir[axis]);
                    }
                }
            }
            starts.push(indices.len() as i32);
            costs.push(bar.cost[k] * 1e6);
        }
    }
    // The original truss code checks equilibrium,
    // buckling, mass, and virial identity after the solution is recovered.
    unsafe {
        let model = Clp_newModel();
        if model.is_null() {
            return Err("Cannot create CLP problem".into());
        }
        Clp_setLogLevel(model, 0);
        Clp_scaling(model, 0);
        Clp_setMaximumIterations(model, 25000);
        Clp_setPrimalTolerance(model, 1e-9);
        Clp_setDualTolerance(model, 1e-9);
        Clp_loadProblem(
            model,
            costs.len() as i32,
            rhs.len() as i32,
            starts.as_ptr(),
            indices.as_ptr(),
            values.as_ptr(),
            std::ptr::null(),
            std::ptr::null(),
            costs.as_ptr(),
            rhs.as_ptr(),
            rhs.as_ptr(),
        );
        let status = Clp_dual(model, 0);
        let result = if Clp_isProvenOptimal(model) != 0 {
            let x = std::slice::from_raw_parts(Clp_getColSolution(model), costs.len());
            Ok(x.chunks_exact(2).map(|v| (v[0] - v[1]) * scale).collect())
        } else {
            Err(format!("CLP could not establish optimality ({status})"))
        };
        Clp_deleteModel(model);
        result
    }
}

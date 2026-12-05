// Drive the exact JSON ABI used by the production Web Workers.
import { readFile } from "node:fs/promises";
import assert from "node:assert/strict";
const binary = await readFile("public/solver.wasm");
async function engine() {
  const { instance } = await WebAssembly.instantiate(binary, {}),
    wasm = instance.exports;
  return (op, args) => {
    const buffer = Buffer.from(JSON.stringify({ op, args })),
      p = wasm.allocate(buffer.length);
    new Uint8Array(wasm.memory.buffer, p, buffer.length).set(buffer);
    const out = wasm.compute(p, buffer.length);
    wasm.release(p, buffer.length);
    const n = new DataView(wasm.memory.buffer).getUint32(out, true);
    const v = JSON.parse(
      new TextDecoder().decode(new Uint8Array(wasm.memory.buffer, out + 4, n)),
    );
    wasm.release(out, n + 4);
    if (v.error) throw Error(v.error);
    return v.value;
  };
}
const reference = JSON.parse(await readFile("public/example.json", "utf8"));
const controller = await engine(),
  worker = await engine(),
  settings = reference.report.search;
const baseline = worker("evaluate", settings.config);
for (const key of [
  "energy_j",
  "wh_kg",
  "current_margin",
  "virial_residual",
  "field_energy_j",
  "peak_t",
])
  assert.ok(Math.abs(baseline[key] / reference.baseline[key] - 1) < 1e-8, key);
assert.equal(worker("map", settings.config).vectors.length, 57 * 57);
let p = controller("start", settings);
worker("settings", settings);
while (p.evaluated < p.total) {
  const trials = controller("next", null);
  // Finish trials in reverse order to check ordered acceptance.
  p = controller(
    "accept",
    trials.reverse().map((t) => worker("score", t)),
  );
}
const report = controller("finish", false);
assert.equal(report.feasible, reference.report.feasible);
assert.deepEqual(
  report.candidates.map((c) => c.id),
  reference.report.candidates.map((c) => c.id),
);
assert.deepEqual(
  report.frontier.map((c) => c.id),
  reference.report.frontier.map((c) => c.id),
);
for (const c of report.candidates) {
  assert.ok(c.result.feasible && c.result.field_residual <= 0.1);
  assert.ok(c.result.mass_kg > c.result.mass.conductor);
}
assert.throws(
  () => worker("evaluate", { ...settings.config, band: 0 }),
  /bounds/,
);
console.log(
  "Wasm/native parity passed for the baseline, field raster, seeded archive, Pareto frontier and invalid inputs.",
);

// Fixtures produced by the native Rayon executable during the example build.
for (const expected of JSON.parse(
  await readFile("examples/evolution-validation.json", "utf8"),
)) {
  const s = expected.study,
    ctrl = await engine(),
    evaluator = await engine();
  let progress = ctrl("start", s);
  evaluator("settings", s);
  while (progress.evaluated < progress.total) {
    const scores = ctrl("next", null).map((t) => evaluator("score", t));
    progress = ctrl("accept", scores.reverse());
  }
  const r = ctrl("finish", false);
  assert.ok(expected.feasible > 0, s.algorithm + " nonempty native archive");
  assert.equal(r.feasible, expected.feasible, s.algorithm + " feasible");
  assert.deepEqual(
    r.candidates.map((c) => c.id),
    expected.ranked,
    s.algorithm + " ranked IDs",
  );
  assert.deepEqual(
    r.archive.map((e) => [e.x, e.y, e.candidate.id]),
    expected.cells.map((e) => e.slice(0, 3)),
    s.algorithm + " niches",
  );
  for (const [i, e] of r.archive.entries()) {
    const q = e.candidate.result;
    for (const [actual, v] of [
      [q.wh_kg, expected.cells[i][3]],
      [q.crushing_ratio, expected.cells[i][4]],
    ])
      assert.ok(
        Math.abs(actual - v) < 1e-9 * Math.max(1, Math.abs(v)),
        s.algorithm + " objective",
      );
    assert.ok(
      Math.abs(
        evaluator("evaluate", e.candidate.config).energy_j / q.energy_j - 1,
      ) < 1e-8,
      s.algorithm + " replay",
    );
  }
  console.log(
    s.algorithm +
      " native/Wasm parity: " +
      r.feasible +
      " feasible, " +
      r.archive.length +
      " occupied niches",
  );
}

// Import the published files with the same operations as the viewer's WebAssembly worker.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";

const root = new URL("../../", import.meta.url);
const read = (name) => readFile(new URL(name, root));
const { instance } = await WebAssembly.instantiate(await read("public/solver.wasm"), {});
const wasm = instance.exports;

function call(op, args) {
  const input = Buffer.from(JSON.stringify({ op, args }));
  const ptr = wasm.allocate(input.length);
  let output;
  try {
    new Uint8Array(wasm.memory.buffer, ptr, input.length).set(input);
    output = wasm.compute(ptr, input.length);
  } finally {
    wasm.release(ptr, input.length);
  }
  const size = new DataView(wasm.memory.buffer).getUint32(output, true);
  try {
    const data = new Uint8Array(wasm.memory.buffer, output + 4, size);
    const response = JSON.parse(new TextDecoder().decode(data));
    if (response.error) throw new Error(response.error);
    return response.value;
  } finally {
    wasm.release(output, size + 4);
  }
}

const selections = JSON.parse(await read("discoveries/archives/verified_selections.json"));
const workspace = JSON.parse(await read("fluxlab-workspace.json"));
const report = [];
for (const [category, native] of Object.entries(selections)) {
  const file = await read("discoveries/" + native.file);
  const hash = createHash("sha256").update(file).digest("hex");
  assert.equal(hash, native.config_sha256, native.file);
  const original = JSON.parse(file);
  const { config, study } = call("import", original);
  assert.deepEqual(config, original, native.file);
  assert.equal(study, null);
  if (category === "B") assert.deepEqual(config, workspace);
  const r = call("evaluate", config);
  assert.ok(r.feasible && r.mechanical_supported && r.violations.length === 0, native.file);
  assert.ok(r.violation_score >= 0 && r.violation_score <= 1e-12 && r.field_energy_j > 0, native.file);
  assert.ok(r.virial_residual >= 0 && r.virial_residual <= 0.12, native.file);
  assert.ok(r.field_residual >= 0 && r.field_residual <= 0.10, native.file);
  report.push({ file: native.file, config_sha256: hash, native_wh_kg: native.wh_kg,
    viewer_wh_kg: r.wh_kg, feasible: r.feasible, violations: r.violations,
    virial_residual: r.virial_residual, field_residual: r.field_residual });
}
await writeFile(new URL("discoveries/archives/viewer_verification.json", root), JSON.stringify(report, null, 2) + "\n");
console.log(`Verified ${report.length} viewer imports, evaluations and the workspace export.`);

// Exercise the production React bundle without a display or listening socket.
// The test provides DOM primitives and a real CPU canvas. Compiled Web Workers
// execute the packaged Rust Wasm in independent JavaScript contexts.
import { readFile, writeFile, access } from "node:fs/promises";
import { join, resolve } from "node:path";
import vm from "node:vm";
import assert from "node:assert/strict";
import { JSDOM, VirtualConsole } from "jsdom";
import { createCanvas } from "@napi-rs/canvas";
const base = resolve("dist"),
  html = await readFile(join(base, "index.html"), "utf8");
const virtual = new VirtualConsole();
const errors = [];
virtual.on("jsdomError", (e) => errors.push(e.message));
const dom = new JSDOM(html, {
  url: "https://fluxlab.test/",
  runScripts: "outside-only",
  pretendToBeVisual: true,
  virtualConsole: virtual,
});
const win = dom.window,
  doc = win.document;
const localFetch = async (url) => {
  const path = new URL(String(url), "https://fluxlab.test/").pathname;
  if (path.startsWith("/api/"))
    return new Response("static build", { status: 404 });
  const file = resolve(base, "." + path);
  assert.ok(file.startsWith(base + "/"));
  return new Response(await readFile(file), {
    headers: {
      "content-type": path.endsWith(".json")
        ? "application/json"
        : "application/octet-stream",
    },
  });
};
win.fetch = localFetch;
win.structuredClone = structuredClone;
win.URL.createObjectURL = () => "blob:test-export";
win.URL.revokeObjectURL = () => {};
const downloads = [];
win.HTMLAnchorElement.prototype.click = function () {
  downloads.push(this.download);
};
win.HTMLDialogElement.prototype.showModal = function () {
  this.open = true;
};
win.HTMLDialogElement.prototype.close = function () {
  this.open = false;
};
const canvasMap = new WeakMap();
for (const key of ["width", "height"]) {
  const desc = Object.getOwnPropertyDescriptor(
    win.HTMLCanvasElement.prototype,
    key,
  );
  Object.defineProperty(win.HTMLCanvasElement.prototype, key, {
    ...desc,
    set(v) {
      desc.set.call(this, v);
      const c = canvasMap.get(this);
      if (c) c[key] = Math.max(1, Number(v));
    },
  });
}
win.HTMLCanvasElement.prototype.getContext = function (type) {
  if (type !== "2d") return null;
  let c = canvasMap.get(this);
  if (!c || c.width !== this.width || c.height !== this.height) {
    c = createCanvas(this.width || 1, this.height || 1);
    canvasMap.set(this, c);
  }
  const ctx = c.getContext("2d");
  return new Proxy(ctx, {
    get(target, key) {
      if (key === "drawImage")
        return (image, ...args) =>
          target.drawImage(canvasMap.get(image) ?? image, ...args);
      const value = target[key];
      return typeof value === "function" ? value.bind(target) : value;
    },
    set(target, key, value) {
      target[key] = value;
      return true;
    },
  });
};
Object.defineProperty(win.HTMLElement.prototype, "clientWidth", {
  get() {
    return 720;
  },
});
Object.defineProperty(win.HTMLElement.prototype, "clientHeight", {
  get() {
    return 338;
  },
});
win.ResizeObserver = class {
  observe() {}
  disconnect() {}
};
win.Worker = class {
  constructor(url) {
    this.ready = (async () => {
      const path = new URL(url, "https://fluxlab.test/").pathname;
      const self = {
        postMessage: (data) => setTimeout(() => this.onmessage?.({ data }), 0),
      };
      const ctx = vm.createContext({
        self,
        fetch: localFetch,
        WebAssembly,
        TextEncoder,
        TextDecoder,
        Uint8Array,
        DataView,
        JSON,
        Error,
      });
      vm.runInContext(await readFile(join(base, path), "utf8"), ctx);
      return self;
    })();
  }
  async postMessage(data) {
    const target = await this.ready;
    await target.onmessage({ data });
  }
  terminate() {}
};
const script = doc.querySelector("script[type=module]").getAttribute("src");
const bundle = (await readFile(join(base, script), "utf8")).replaceAll(
  "import.meta.url",
  JSON.stringify(new URL(script, "https://fluxlab.test/").href),
);
win.eval(bundle);
const until = async (f, why) => {
  const end = Date.now() + 30000;
  while (Date.now() < end) {
    const result = f();
    if (result) return result;
    await new Promise((ok) => setTimeout(ok, 20));
  }
  throw Error(
    "Timed out: " +
      why +
      " " +
      [
        ...doc.querySelectorAll(
          ".toast,.alert,.run-summary,.run-progress,.error-message",
        ),
      ]
        .map((e) => e.textContent)
        .join(" | ") +
      " " +
      errors.join(" "),
  );
};
const setNumber = async (label, value) => {
  const entry = [...doc.querySelectorAll("label")].find(
    (l) => l.firstElementChild?.textContent === label,
  );
  assert.ok(entry, label);
  const input = entry.querySelector("input");
  Object.getOwnPropertyDescriptor(
    win.HTMLInputElement.prototype,
    "value",
  ).set.call(input, String(value));
  input.dispatchEvent(new win.Event("input", { bubbles: true }));
  await new Promise((r) => setTimeout(r, 15));
  input.dispatchEvent(new win.FocusEvent("focusout", { bubbles: true }));
  await new Promise((r) => setTimeout(r, 15));
};
const button = (text) =>
  [...doc.querySelectorAll("button")].find(
    (b) => b.textContent.trim() === text,
  );
const click = async (text) => {
  (
    await until(() => {
      const b = button(text);
      return b && !b.disabled ? b : null;
    }, text)
  ).click();
  await new Promise((r) => setTimeout(r, 20));
};
await until(
  () => doc.querySelector(".scene-surface canvas"),
  "assembly geometry",
);
assert.equal(doc.querySelector("h1").textContent, "Configuration optimizer");
assert.equal(doc.querySelectorAll(".stat").length, 4);
if (process.env.FLUXLAB_TEST_RENDER) {
  const element = doc.querySelector(".scene-surface canvas");
  const canvas = canvasMap.get(element);
  const composed = createCanvas(canvas.width, canvas.height);
  const cx = composed.getContext("2d");
  const g = cx.createRadialGradient(
    canvas.width / 2,
    canvas.height / 2,
    0,
    canvas.width / 2,
    canvas.height / 2,
    canvas.width * 0.65,
  );
  g.addColorStop(0, "#233349");
  g.addColorStop(1, "#101b29");
  cx.fillStyle = g;
  cx.fillRect(0, 0, canvas.width, canvas.height);
  cx.drawImage(canvas, 0, 0);
  await writeFile(
    process.env.FLUXLAB_TEST_RENDER,
    composed.toBuffer("image/png"),
  );
}
const initialPixels = canvasMap
  .get(doc.querySelector(".scene-surface canvas"))
  .toBuffer("image/png");
doc.querySelector('[aria-label="Zoom in"]').click();
assert.ok(
  !initialPixels.equals(
    canvasMap
      .get(doc.querySelector(".scene-surface canvas"))
      .toBuffer("image/png"),
  ),
);
doc.querySelector('[aria-label="Reset camera"]').click();
await click("Section");
assert.ok(doc.querySelector(".flat-canvas"));
const sectionPixels = canvasMap
  .get(doc.querySelector(".flat-canvas"))
  .toBuffer("image/png");
await click("Lorentz force vectors");
assert.ok(
  !sectionPixels.equals(
    canvasMap.get(doc.querySelector(".flat-canvas")).toBuffer("image/png"),
  ),
  "Section force arrows change the drawing",
);
await click("3D model");
assert.ok(doc.querySelector(".force-key"));
await click("Lorentz force vectors");
await click("Field map");
assert.ok(doc.querySelector(".heat-key"));
await click("Export");
await click("Ranked candidates · CSV");
assert.equal(downloads.pop(), "fluxlab-ranked-candidates.csv");
await click("Materials");
assert.ok(
  [...doc.querySelectorAll("label")].some((l) =>
    l.textContent.includes("Tension reinforcement"),
  ),
);
await click("Constraints");
assert.ok(doc.querySelector('input[placeholder="No limit"]'));
await setNumber("Maximum mass", 100);
await until(
  () =>
    doc
      .querySelector(".alert")
      ?.textContent.includes("Total mass exceeds limit"),
  "constraint evaluated",
);
await setNumber("Maximum mass", "");
await until(
  () =>
    !doc.querySelector(".alert") &&
    doc.querySelector(".context-right .status")?.textContent === "Feasible",
  "constraint removed",
);
await click("Advanced parameters");
assert.ok(doc.querySelector("dialog[open]"));
await click("Cancel");
await click("Material library");
await click("REBCO");
assert.match(doc.body.textContent, /693 measured nodes/);
await click("Edit properties");
assert.ok(doc.querySelector("textarea"));
await setNumber("Density", 8200);
await click("Save material");
assert.match(doc.body.textContent, /User edited/);
await click("Create custom material");
assert.ok(doc.querySelector("dialog").textContent.includes("Material ID"));
await click("Save material");
assert.ok(
  doc.querySelector(".material-detail h2").textContent.includes("(custom)"),
);
assert.ok(
  JSON.parse(
    win.localStorage.getItem("fluxlab-v1-catalog"),
  ).superconductors.some((m) => m.id === "custom-1"),
);
await click("Reset catalog");
await click("Restore catalog");
assert.ok(
  !JSON.parse(
    win.localStorage.getItem("fluxlab-v1-catalog"),
  ).superconductors.some((m) => m.id === "custom-1"),
);
await click("Validation");
await until(
  () => doc.querySelectorAll("tbody tr").length >= 10,
  "numerical validation table",
);
await click("Kozak SMES stack");
assert.match(doc.querySelector("dialog").textContent, /double pancakes/);
doc.querySelector('[aria-label="Close dialog"]').click();
await click("Workspace");
await click("Run optimization");
await until(
  () =>
    doc.querySelector(".run-summary")?.textContent.includes("Search result"),
  "WebAssembly search completion",
);
assert.match(doc.querySelector(".run-summary").textContent, /feasible of 64/);
await until(() => !doc.querySelector(".run-progress"), "completed study");
assert.ok(doc.querySelector(".candidate-table tbody tr"));
await click("Inspect");
assert.ok(doc.querySelector("dialog .numeric"));
doc.querySelector('[aria-label="Close dialog"]').click();
await until(
  () => !button("Run optimization")?.disabled,
  "editable candidate loaded",
);
await click("Pareto frontier");
assert.ok(doc.querySelector('[aria-label="Pareto frontier scatter plot"]'));
await click("Inspect");
await until(() => doc.querySelector("dialog .numeric"), "pareto quantities");
doc.querySelector('[aria-label="Close dialog"]').click();
await click("Load");
await click("Architecture grid");
const occupied = doc.querySelector("button[aria-label^='Load niche']");
assert.ok(occupied);
occupied.click();
await until(
  () => !button("Run optimization")?.disabled,
  "grid occupant loaded",
);
await click("Geometry");
await click("Convert to Freeform");
await until(
  () =>
    doc.querySelector("dialog")?.textContent.includes("Freeform architecture"),
  "freeform conversion",
);
const before = JSON.parse(
  win.localStorage.getItem("fluxlab-v1-settings"),
).config;
assert.equal(before.family, "freeform");
await click("Duplicate");
assert.equal(
  JSON.parse(win.localStorage.getItem("fluxlab-v1-settings")).config.count,
  before.count + 1,
);
await setNumber("Band prestress", 1);
await click("Move up");
await click("Delete coil");
await click("Done");
await until(
  () => !button("Run optimization")?.disabled,
  "edited freeform evaluation",
);
doc.querySelector('[aria-label="Configure optimization"]').click();
await until(() => doc.querySelector("dialog[open]"), "search settings");
const method = [...doc.querySelectorAll("label")]
  .find((l) => l.textContent.startsWith("Search method"))
  .querySelector("select");
method.value = "ga";
method.dispatchEvent(new win.Event("change", { bubbles: true }));
await until(
  () => doc.querySelector("dialog").textContent.includes("Architecture limits"),
  "topology settings",
);
await setNumber("Evaluation budget", 256);
await click("Save settings");
await click("Run optimization");
await click("Cancel search");
await until(
  () => doc.querySelector(".run-summary .status")?.textContent === "Cancelled",
  "cancellation archive",
);
await click("Docs");
const hasRelease = await access(join(base, "downloads/fluxlab-smes.zip")).then(
  () => true,
  () => false,
);
if (hasRelease) {
  const releaseLink = await until(
    () => doc.querySelector('a[download="fluxlab-smes.zip"]'),
    "release download",
  );
  const releaseResponse = await localFetch(releaseLink.href);
  assert.ok(releaseResponse.ok);
  assert.equal(
    Buffer.from(await releaseResponse.arrayBuffer()).readUInt32LE(0),
    0x04034b50,
    "Download contains a ZIP file",
  );
} else
  assert.equal(
    doc.querySelector('a[download="fluxlab-smes.zip"]'),
    null,
    "Offline bundle omits recursive download",
  );
assert.ok(doc.querySelector(".doc-downloads"));
for (const link of doc.querySelectorAll(".doc-downloads a"))
  assert.ok((await localFetch(link.href)).ok);
doc.querySelector('[aria-label="Close dialog"]').click();
await click("Geometry");
const family = [...doc.querySelectorAll("label")]
  .find((l) => l.textContent.startsWith("Coil configuration"))
  .querySelector("select");
family.value = "helical";
family.dispatchEvent(new win.Event("change", { bubbles: true }));
await until(
  () =>
    doc.querySelector(".context-strip")?.textContent.includes("Helical torus"),
  "helical solver and field map",
);
await click("3D model");
assert.ok(doc.querySelector(".scene-surface canvas"));
await click("Section");
assert.ok(doc.querySelector(".view-notice"));
await click("Lorentz force vectors");
assert.ok(doc.querySelector(".force-key"));
await click("3D model");
const imported = JSON.parse(await readFile("examples/study.json", "utf8")).config;
Object.assign(imported, {family:"curve_3d",count:1,radius:0.4,build:0.03,height:0.025,current:20,turns:30});
const fileInput=doc.querySelector('input[type="file"]');
Object.defineProperty(fileInput,"files",{value:[{name:"curve.json",text:async()=>JSON.stringify(imported)}]});
fileInput.dispatchEvent(new win.Event("change",{bubbles:true}));
await until(()=>doc.querySelector(".context-strip")?.textContent.includes("3D Fourier curves"),"import and render spatial design");
assert.ok(doc.querySelector(".margins-card").textContent.includes("Active bottlenecks"));
assert.deepEqual(errors, []);
console.log(
  "Production UI passed: assembly, field and section views, export, material editing, constraints, validation, Wasm optimization and candidate inspection.",
);

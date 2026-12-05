import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import {
  arrows,
  axisymmetric,
  drawArrow,
  fieldPaths,
  physicalSurfaces,
  stressRgb,
  triangles,
  trussMembers,
} from "./viewerGeometry";
import type { Config, FieldMap, Metrics, Pack } from "./types";
export type Layers = {
  winding: boolean;
  band: boolean;
  support: boolean;
  lines: boolean;
  forces: boolean;
};
export type Mode = "material" | "tension" | "compression";
export type ViewActions = {
  zoom: (n: number) => void;
  reset: () => void;
  dispose: () => void;
};
const TAU = Math.PI * 2;
function dimension(
  ctx: CanvasRenderingContext2D,
  x: number,
  yTop: number,
  yBottom: number,
  height: number,
  w: number,
) {
  if (x > w - 45 || yBottom - yTop < 42) return;
  const mid = (yTop + yBottom) / 2;
  ctx.save();
  ctx.lineWidth = 0.8;
  ctx.strokeStyle = "rgba(165,185,204,.65)";
  ctx.fillStyle = "#b1c3d4";
  ctx.beginPath();
  ctx.moveTo(x, yTop);
  ctx.lineTo(x, mid - 10);
  ctx.moveTo(x, mid + 10);
  ctx.lineTo(x, yBottom);
  for (const y of [yTop, yBottom]) {
    ctx.moveTo(x - 9, y);
    ctx.lineTo(x + 5, y);
  }
  ctx.stroke();
  ctx.font = '10px "IBM Plex Mono", monospace';
  ctx.textAlign = "center";
  ctx.fillText(Math.round(height * 1000) + " mm", x, mid + 3);
  ctx.restore();
}
const structureColors: Record<string, string> = {
  carbon: "#454e59",
  aramid: "#c6a755",
  uhmwpe: "#d2d7d6",
  titanium: "#a2a3a4",
};
function ring(
  inside: number,
  outside: number,
  h: number,
  material: THREE.Material,
  start = 0,
  arc = TAU,
) {
  const bevel = Math.min(h * 0.14, (outside - inside) * 0.18, outside * 0.004);
  const b = bevel,
    y = h / 2;
  const path = [
    [inside + b, -y],
    [outside - b, -y],
    [outside, -y + b],
    [outside, y - b],
    [outside - b, y],
    [inside + b, y],
    [inside, y - b],
    [inside, -y + b],
    [inside + b, -y],
  ];
  const geom = new THREE.LatheGeometry(
    path.map(([x, y]) => new THREE.Vector2(x, y)),
    Math.max(16, Math.round((144 * arc) / TAU)),
    start,
    arc,
  );
  return new THREE.Mesh(geom, material);
}
function studio(renderer: THREE.WebGLRenderer) {
  const w = 192,
    h = 96,
    bytes = new Float32Array(w * h * 4);
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++) {
      const u = x / w,
        v = y / h;
      let value = 0.18 + 0.4 * v;
      for (const [a, b, width, height, intensity] of [
        [0.1, 0.66, 0.13, 0.12, 5],
        [0.45, 0.64, 0.08, 0.24, 3],
        [0.78, 0.7, 0.15, 0.12, 4.5],
        [0.95, 0.45, 0.04, 0.2, 2.5],
      ]) {
        const dx = Math.min(Math.abs(u - a), 1 - Math.abs(u - a)) / width,
          dy = (v - b) / height;
        value += intensity * Math.exp(-3 * dx ** 4 - 3 * dy ** 4);
      }
      const i = (y * w + x) * 4;
      bytes.set([value * 1.04, value, value * 0.98, 1], i);
    }
  const tex = new THREE.DataTexture(
    bytes,
    w,
    h,
    THREE.RGBAFormat,
    THREE.FloatType,
  );
  tex.mapping = THREE.EquirectangularReflectionMapping;
  tex.needsUpdate = true;
  const pm = new THREE.PMREMGenerator(renderer);
  const env = pm.fromEquirectangular(tex);
  pm.dispose();
  tex.dispose();
  return env;
}
const world = (p: number[]) => new THREE.Vector3(p[0], p[2], -p[1]);
export function startScene(
  host: HTMLDivElement,
  c: Config,
  r: Metrics,
  map: FieldMap,
  layers: Layers,
  mode: Mode,
  inspect: (index: number) => void,
): ViewActions {
  let renderer: THREE.WebGLRenderer;
  try {
    renderer = new THREE.WebGLRenderer({
      alpha: true,
      antialias: true,
      powerPreference: "low-power",
    });
  } catch {
    return canvasScene(host, r, map, layers, mode, inspect);
  }
  const scene = new THREE.Scene();
  const env = studio(renderer);
  scene.environment = env.texture;
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
  renderer.setClearColor(0x101a26, 0);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.1;
  host.append(renderer.domElement);
  const overlay = document.createElement("canvas");
  overlay.className = "dimension-overlay";
  host.append(overlay);
  const labels = overlay.getContext("2d")!;

  const span = Math.max(r.diameter, r.height * 1.28),
    target = r.packs
      .reduce((v, p) => v.add(world(p.center)), new THREE.Vector3())
      .multiplyScalar(1 / r.packs.length);
  const camera = new THREE.OrthographicCamera(
    -1,
    1,
    1,
    -1,
    span * 0.005,
    span * 30,
  );
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = false;
  controls.enablePan = false;
  controls.minZoom = 0.45;
  controls.maxZoom = 5;
  controls.minPolarAngle = 0.05;
  controls.maxPolarAngle = Math.PI * 0.91;
  controls.rotateSpeed = 0.8;
  const mats: THREE.Material[] = [];
  const mat = (
    color: THREE.ColorRepresentation,
    metalness: number,
    roughness: number,
  ) => {
    const a = new THREE.MeshStandardMaterial({
      color,
      metalness,
      roughness,
      side: THREE.DoubleSide,
    });
    mats.push(a);
    return a;
  };
  const copper = mat("#c78652", 0.8, 0.29),
    bright = mat("#d89256", 0.82, 0.24),
    dark = mat("#673e2c", 0.75, 0.39),
    steel = mat(
      structureColors[c.reinforcement.id] ?? "#93a1ad",
      c.reinforcement.id === "carbon" ? 0.4 : 0.9,
      0.24,
    ),
    support = mat(structureColors[c.support.id] ?? "#617b8d", 0.81, 0.32);
  const floor = target.y - r.height / 2 - span * 0.045,
    grid = new THREE.GridHelper(span * 7, 70, 0x4a6171, 0x40515f);
  grid.position.y = floor;
  grid.material.transparent = true;
  grid.material.opacity = 0.38;
  scene.add(grid);
  scene.fog = new THREE.FogExp2(0x141f2d, 0.18 / span);
  const soft = document.createElement("canvas");
  soft.width = soft.height = 128;
  const sx = soft.getContext("2d")!;
  const g = sx.createRadialGradient(64, 64, 4, 64, 64, 64);
  g.addColorStop(0, "rgba(0,0,0,.7)");
  g.addColorStop(0.59, "rgba(0,0,0,.48)");
  g.addColorStop(1, "transparent");
  sx.fillStyle = g;
  sx.fillRect(0, 0, 128, 128);
  const shadowTex = new THREE.CanvasTexture(soft);
  const shadow = new THREE.Mesh(
    new THREE.PlaneGeometry(span * 1.5, span * 1.5),
    new THREE.MeshBasicMaterial({
      map: shadowTex,
      transparent: true,
      depthWrite: false,
    }),
  );
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.set(target.x, floor + span * 0.001, target.z);
  scene.add(shadow);
  const ambient = new THREE.HemisphereLight(0xe0efff, 0x69717b, 1.4);
  scene.add(ambient);
  const key = new THREE.DirectionalLight(0xfff3e1, 2.55);
  key.position.set(-2, 4, 3);
  scene.add(key);
  const light = new THREE.DirectionalLight(0x9fcfff, 1.7);
  light.position.set(2, 1, -2);
  scene.add(light);
  const selectable: THREE.Object3D[] = [];
  const addTo = (
    group: THREE.Object3D,
    m: THREE.Mesh,
    y: number,
    index: number,
  ) => {
    m.position.y = y;
    m.userData.pack = index;
    group.add(m);
    selectable.push(m);
  };

  for (const [idx, p] of r.packs.entries()) {
    if (p.helix || p.path?.length) continue;
    const group = new THREE.Group();
    group.position.copy(world(p.center));
    group.quaternion.setFromUnitVectors(
      new THREE.Vector3(0, 1, 0),
      world(p.axis),
    );
    scene.add(group);
    const bandMat =
      p.reinforcement.id === c.reinforcement.id
        ? steel
        : mat(structureColors[p.reinforcement.id] ?? "#93a1ad", 0.72, 0.3);
    const formerMat =
      p.support.id === c.support.id
        ? support
        : mat(structureColors[p.support.id] ?? "#617b8d", 0.72, 0.35);
    const ro = p.radius + p.build,
      h = p.height;
    const stress =
      mode === "material"
        ? copper
        : mat("rgb(" + stressRgb(r, idx, mode).join(",") + ")", 0.38, 0.4);
    if (layers.winding) {
      addTo(group, ring(p.radius, ro, h, stress), 0, idx);
      // Representative turn courses are rendered on the outside and on the two
      // exposed annular faces. Physical turn counts remain in the Rust mesh.
      const courses = Math.max(
        8,
        Math.min(23, Math.round(0.65 * Math.sqrt(p.turns))),
      );
      for (let k = 0; k < courses; k++) {
        const pitch = h / courses;
        addTo(
          group,
          ring(
            ro - span * 0.0006,
            ro + span * 0.0015,
            pitch * 0.72,
            mode === "material" ? (k % 5 === 0 ? bright : copper) : stress,
          ),
          -h / 2 + (k + 0.5) * pitch,
          idx,
        );
      }
      for (let k = 1; k < 14; k++) {
        const rr = p.radius + (p.build * k) / 14;
        const m = ring(
          rr,
          rr + p.build * 0.023,
          h + span * 0.0007,
          mode === "material" ? dark : stress,
        );
        addTo(group, m, 0, idx);
      }
    }
    if (layers.band) {
      // The front section of the sleeve is cut away to expose its underlying pack.
      addTo(
        group,
        ring(
          ro,
          ro + p.band,
          h * 0.98,
          mode === "material" ? bandMat : stress,
          2.12,
          2.87,
        ),
        0,
        idx,
      );
      for (const sign of [-1, 1])
        addTo(
          group,
          ring(
            ro - span * 0.0008,
            ro + p.band,
            h * 0.095,
            mode === "material" ? bandMat : stress,
          ),
          sign * h * 0.451,
          idx,
        );
    }
    if (layers.support && !axisymmetric(p))
      addTo(group, ring(p.radius - p.former, p.radius, h, formerMat), 0, idx);
  }
  for (const s of physicalSurfaces(r, layers)) {
    const m =
      mode === "material"
        ? { winding: copper, band: steel, support }[s.layer]
        : mat(
            "rgb(" + stressRgb(r, s.idx, mode, s.stress).join(",") + ")",
            0.35,
            0.45,
          );
    addTo(scene, new THREE.Mesh(s.geometry.rotateX(-Math.PI / 2), m), 0, s.idx);
  }
  const members = trussMembers(r, layers);
  for (const tension of [true, false]) {
    const points = members.filter(m => m.tension === tension).flatMap(m => m.ends.map(world));
    if (!points.length) continue;
    const material = new THREE.LineBasicMaterial({color: tension ? 0xaac0d0 : 0x70889a});
    mats.push(material);
    scene.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(points), material));
  }
  if (layers.lines) {
    const material = new THREE.LineBasicMaterial({
      color: 0x55d0cb,
      transparent: true,
      opacity: 0.48,
    });
    mats.push(material);
    for (const pts of fieldPaths(r, map.lines))
      scene.add(
        new THREE.Line(
          new THREE.BufferGeometry().setFromPoints(pts.map(world)),
          material,
        ),
      );
  }
  if (layers.forces)
    for (const f of arrows(r)) {
      const a = world(f.a.toArray()),
        d = world(f.b.toArray()).sub(a),
        length = d.length();
      scene.add(
        new THREE.ArrowHelper(
          d.normalize(),
          a,
          length,
          f.inward ? 0xff9877 : 0x84deb5,
          length * 0.3,
          length * 0.14,
        ),
      );
    }
  const draw = () => {
    renderer.render(scene, camera);
    const w = host.clientWidth,
      h = host.clientHeight;
    labels.clearRect(0, 0, w, h);
    const right = new THREE.Vector3().setFromMatrixColumn(
      camera.matrixWorld,
      0,
    );
    right.y = 0;
    right.normalize();
    const point = target.clone().addScaledVector(right, r.diameter * 0.67);
    const a = point.clone(),
      b = point.clone();
    a.y += r.height / 2;
    b.y -= r.height / 2;
    a.project(camera);
    b.project(camera);
    dimension(
      labels,
      ((a.x + 1) * w) / 2,
      ((1 - a.y) * h) / 2,
      ((1 - b.y) * h) / 2,
      r.height,
      w,
    );
  };
  controls.addEventListener("change", draw);
  const reset = () => {
    camera.position
      .copy(target)
      .add(new THREE.Vector3(span * 1.25, span * 0.99, span * 1.72));
    camera.zoom = 1;
    camera.updateProjectionMatrix();
    controls.target.copy(target);
    controls.update();
    draw();
  };
  const resize = () => {
    const w = host.clientWidth,
      h = host.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h);
    overlay.width = w;
    overlay.height = h;
    const half = span * 0.55 * Math.max(1, (h / w) * 1.03);
    camera.left = (-half * w) / h;
    camera.right = -camera.left;
    camera.top = half;
    camera.bottom = -half;
    camera.updateProjectionMatrix();
    draw();
  };
  const observer = new ResizeObserver(resize);
  observer.observe(host);
  reset();
  resize();
  const ray = new THREE.Raycaster();
  let px = 0,
    py = 0;
  const down = (e: PointerEvent) => {
    px = e.clientX;
    py = e.clientY;
  };
  const up = (e: PointerEvent) => {
    if (Math.hypot(e.clientX - px, e.clientY - py) > 4) return;
    const rect = host.getBoundingClientRect();
    ray.setFromCamera(
      new THREE.Vector2(
        (2 * (e.clientX - rect.left)) / rect.width - 1,
        1 - (2 * (e.clientY - rect.top)) / rect.height,
      ),
      camera,
    );
    const hit = ray.intersectObjects(selectable)[0];
    if (hit) inspect(hit.object.userData.pack);
  };
  host.addEventListener("pointerdown", down);
  host.addEventListener("pointerup", up);
  return {
    reset,
    zoom(n) {
      camera.zoom = THREE.MathUtils.clamp(camera.zoom * n, 0.45, 5);
      camera.updateProjectionMatrix();
      draw();
    },
    dispose() {
      observer.disconnect();
      controls.dispose();
      host.removeEventListener("pointerdown", down);
      host.removeEventListener("pointerup", up);
      scene.traverse((o) => {
        if ("geometry" in o) (o as THREE.Mesh).geometry.dispose();
      });
      mats.forEach((m) => m.dispose());
      grid.material.dispose();
      shadow.material.dispose();
      shadowTex.dispose();
      env.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      renderer.domElement.remove();
      overlay.remove();
    },
  };
}

// CPU projection for environments without WebGL. It uses the same pack poses,
// representative turns and field samples. Depth ordering is per surface patch.
type Patch = { v: THREE.Vector3[]; rgb: number[]; idx: number };
function canvasScene(
  host: HTMLDivElement,
  r: Metrics,
  map: FieldMap,
  layers: Layers,
  mode: Mode,
  inspect: (id: number) => void,
): ViewActions {
  const canvas = document.createElement("canvas");
  host.append(canvas);
  const ctx = canvas.getContext("2d")!;
  const span = Math.max(r.diameter, r.height * 1.28);
  let yaw = 0.62,
    pitch = 0.43,
    zoom = 1,
    w = 1,
    h = 1,
    drag = false,
    moved = false,
    lx = 0,
    ly = 0;
  const target = r.packs
    .reduce((v, p) => v.add(world(p.center)), new THREE.Vector3())
    .multiplyScalar(1 / r.packs.length);
  const worldPoint = (p: Pack, rad: number, a: number, y: number) =>
    new THREE.Vector3(rad * Math.cos(a), y, rad * Math.sin(a))
      .applyQuaternion(
        new THREE.Quaternion().setFromUnitVectors(
          new THREE.Vector3(0, 1, 0),
          world(p.axis),
        ),
      )
      .add(world(p.center));
  const patches: Patch[] = [];
  const sides = 80;
  function surface(
    p: Pack,
    inside: number,
    out: number,
    lo: number,
    hi: number,
    type: string,
    idx: number,
    arc = [0, TAU],
  ) {
    for (let i = 0; i < sides; i++) {
      const a = arc[0] + ((arc[1] - arc[0]) * i) / sides,
        b = arc[0] + ((arc[1] - arc[0]) * (i + 1)) / sides;
      const val =
        type === "copper"
          ? [179, 105, 60]
          : type === "edge"
            ? [117, 68, 42]
            : type === "inner"
              ? [76, 100, 118]
              : [149, 164, 176];
      if (mode !== "material") val.splice(0, 3, ...stressRgb(r, idx, mode));
      const color = (m: number) =>
        val.map((v) => Math.min(255, Math.round(v * m)));
      const shade =
        0.7 +
        0.33 * Math.cos(a + 1.0) +
        0.55 * Math.pow(Math.max(0, Math.cos(a - 0.15)), 17) +
        0.42 * Math.pow(Math.max(0, Math.cos(a - 2.63)), 12);
      const face = (rs: number[], ys: number[], mul: number) =>
        patches.push({
          v: [a, b, b, a].map((t, k) => worldPoint(p, rs[k], t, ys[k])),
          rgb: color(mul),
          idx,
        });
      face([out, out, out, out], [lo, lo, hi, hi], shade);
      face(
        [inside, inside, inside, inside],
        [lo, lo, hi, hi],
        0.5 + 0.27 * Math.cos(a + 2.4),
      );
      face(
        [inside, inside, out, out],
        [hi, hi, hi, hi],
        1.25 + 0.14 * Math.cos(a + 1.1),
      );
      face([inside, inside, out, out], [lo, lo, lo, lo], 0.55);
    }
  }
  r.packs.forEach((p, j) => {
    if (p.helix || p.path?.length) return;
    const ro = p.radius + p.build,
      H = p.height;
    if (layers.winding) {
      const n = 15;
      for (let k = 0; k < n; k++) {
        const bottom = -H / 2 + (H * k) / n;
        surface(p, p.radius, ro, bottom, bottom + (H / n) * 0.89, "copper", j);
        if (k < n - 1)
          surface(
            p,
            p.radius,
            ro - span * 0.0009,
            bottom + (H / n) * 0.89,
            bottom + H / n,
            "edge",
            j,
          );
      }
      for (let k = 1; k < 13; k++) {
        const rad = p.radius + (k * p.build) / 13;
        surface(
          p,
          rad,
          rad + p.build * 0.021,
          H / 2 - span * 0.001,
          H / 2 + span * 0.0003,
          "edge",
          j,
        );
      }
    }
    if (layers.band) {
      surface(p, ro, ro + p.band, -H / 2, H / 2, "steel", j, [
        Math.PI * 0.95,
        Math.PI * 1.94,
      ]);
      for (const s of [-1, 1])
        surface(
          p,
          ro,
          ro + p.band,
          H * s * 0.45 - H * 0.05,
          H * s * 0.45 + H * 0.05,
          "steel",
          j,
        );
    }
    if (layers.support && !axisymmetric(p))
      surface(p, p.radius - p.former, p.radius, -H / 2, H / 2, "inner", j);
  });
  for (const s of physicalSurfaces(r, layers)) {
    const base =
      mode === "material"
        ? {
            winding: [179, 105, 60],
            band: [149, 164, 176],
            support: [83, 109, 129],
          }[s.layer]
        : stressRgb(r, s.idx, mode, s.stress);
    triangles(s.geometry, (a, b, c) => {
      const n = b.clone().sub(a).cross(c.clone().sub(a)).normalize(),
        shade = 0.72 + 0.28 * Math.abs(n.z * 0.7 + n.x * 0.3);
      patches.push({
        v: [a, b, c, c].map((p) => world(p.toArray())),
        rgb: base.map((x) => x * shade),
        idx: s.idx,
      });
    });
    s.geometry.dispose();
  }
  const members = trussMembers(r, layers);
  const lines = layers.lines ? fieldPaths(r, map.lines) : [],
    forces = layers.forces ? arrows(r) : [];
  const project = (p: THREE.Vector3) => {
    const x = p.x - target.x,
      y = p.y - target.y,
      z = p.z - target.z;
    const v = x * Math.sin(yaw) + z * Math.cos(yaw),
      s = Math.min(h / (span * 1.1), w / (span * 1.07)) * zoom;
    return [
      w / 2 + s * (x * Math.cos(yaw) - z * Math.sin(yaw)),
      h / 2 - s * (y * Math.cos(pitch) - v * Math.sin(pitch)),
      v * Math.cos(pitch) + y * Math.sin(pitch),
    ];
  };
  const line = (v: THREE.Vector3[], color: string, width: number) => {
    ctx.beginPath();
    v.forEach((p, i) => {
      const [x, y] = project(p);
      if (i) ctx.lineTo(x, y);
      else ctx.moveTo(x, y);
    });
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.stroke();
  };
  const buffer = document.createElement("canvas");
  const bufferCtx = buffer.getContext("2d")!;
  let pixelWidth = 0,
    pixelHeight = 0,
    depths = new Float32Array(),
    owners = new Int16Array(),
    pixels: ImageData;
  const draw = () => {
    const d = Math.min(1.6, devicePixelRatio);
    ctx.setTransform(d, 0, 0, d, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const floor = target.y - r.height / 2 - span * 0.035;
    for (let i = -28; i <= 28; i++) {
      const u = i * span * 0.1;
      line(
        [
          new THREE.Vector3(u, floor, -span * 3),
          new THREE.Vector3(u, floor, span * 3),
        ],
        "rgba(99,132,154,.21)",
        0.8,
      );
      line(
        [
          new THREE.Vector3(-span * 3, floor, u),
          new THREE.Vector3(span * 3, floor, u),
        ],
        "rgba(99,132,154,.21)",
        0.8,
      );
    }
    const aa = Math.max(2.1, d);
    const rw = Math.max(1, Math.round(w * aa)),
      rh = Math.max(1, Math.round(h * aa));
    if (rw !== pixelWidth || rh !== pixelHeight) {
      pixelWidth = rw;
      pixelHeight = rh;
      buffer.width = rw;
      buffer.height = rh;
      depths = new Float32Array(rw * rh);
      owners = new Int16Array(rw * rh);
      pixels = bufferCtx.createImageData(rw, rh);
    }
    depths.fill(-Infinity);
    owners.fill(-1);
    pixels.data.fill(0);
    // The software renderer uses the same orthographic camera and a depth buffer,
    // including occlusion of the field traces behind the winding pack.
    function triangle(
      a: number[],
      b: number[],
      c: number[],
      rgb: number[],
      id: number,
    ) {
      const denom =
        (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
      if (Math.abs(denom) < 1e-9) return;
      const xmin = Math.max(0, Math.floor(Math.min(a[0], b[0], c[0]))),
        xmax = Math.min(rw - 1, Math.ceil(Math.max(a[0], b[0], c[0])));
      const ymin = Math.max(0, Math.floor(Math.min(a[1], b[1], c[1]))),
        ymax = Math.min(rh - 1, Math.ceil(Math.max(a[1], b[1], c[1])));
      const du = (b[1] - c[1]) / denom,
        dv = (c[1] - a[1]) / denom;
      for (let y = ymin; y <= ymax; y++) {
        let u =
          ((b[1] - c[1]) * (xmin + 0.5 - c[0]) +
            (c[0] - b[0]) * (y + 0.5 - c[1])) /
          denom;
        let v =
          ((c[1] - a[1]) * (xmin + 0.5 - c[0]) +
            (a[0] - c[0]) * (y + 0.5 - c[1])) /
          denom;
        for (let x = xmin; x <= xmax; x++, u += du, v += dv) {
          if (u < -0.000001 || v < -0.000001 || u + v > 1.000001) continue;
          const i = y * rw + x,
            z = c[2] + u * (a[2] - c[2]) + v * (b[2] - c[2]);
          if (z < depths[i]) continue;
          depths[i] = z;
          owners[i] = id;
          const j = i * 4;
          pixels.data[j] = rgb[0];
          pixels.data[j + 1] = rgb[1];
          pixels.data[j + 2] = rgb[2];
          pixels.data[j + 3] = 255;
        }
      }
    }
    for (const f of patches) {
      const v = f.v.map((p) => {
        const q = project(p);
        q[0] *= aa;
        q[1] *= aa;
        return q;
      });
      triangle(v[0], v[1], v[2], f.rgb, f.idx);
      triangle(v[0], v[2], v[3], f.rgb, f.idx);
    }
    bufferCtx.putImageData(pixels, 0, 0);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(buffer, 0, 0, w, h);
    for (const member of members)
      line(member.ends.map(world), member.tension ? "#a0b8ca" : "#728da0", 0.8);
    for (const pts of lines) {
      ctx.beginPath();
      let previous = false;
      for (const point of pts) {
        const q = project(world(point));
        const ix = Math.floor(q[0] * aa),
          iy = Math.floor(q[1] * aa);
        const visible =
          ix >= 0 &&
          ix < rw &&
          iy >= 0 &&
          iy < rh &&
          q[2] >= depths[iy * rw + ix];
        if (visible) {
          if (previous) ctx.lineTo(q[0], q[1]);
          else ctx.moveTo(q[0], q[1]);
        }
        previous = visible;
      }
      ctx.lineWidth = 0.85;
      ctx.strokeStyle = "rgba(95,204,202,.45)";
      ctx.stroke();
    }
    for (const f of forces)
      drawArrow(
        ctx,
        project(world(f.a.toArray())),
        project(world(f.b.toArray())),
        f.inward,
      );
    const right = new THREE.Vector3(Math.cos(yaw), 0, -Math.sin(yaw))
      .multiplyScalar(r.diameter * 0.67)
      .add(target);
    const hi = right.clone(),
      lo = right.clone();
    hi.y += r.height / 2;
    lo.y -= r.height / 2;
    const a = project(hi),
      b = project(lo);
    dimension(ctx, a[0], a[1], b[1], r.height, w);
  };
  const resize = () => {
    w = host.clientWidth;
    h = host.clientHeight;
    const d = Math.min(1.6, devicePixelRatio);
    canvas.width = w * d;
    canvas.height = h * d;
    canvas.style.width = w + "px";
    canvas.style.height = h + "px";
    draw();
  };
  const ob = new ResizeObserver(resize);
  ob.observe(host);
  resize();
  const scaleView = (k: number) => {
    zoom = Math.max(0.45, Math.min(5, zoom * k));
    draw();
  };
  const wheel = (e: WheelEvent) => {
    e.preventDefault();
    scaleView(e.deltaY < 0 ? 1.1 : 1 / 1.1);
  };
  canvas.addEventListener("wheel", wheel, { passive: false });
  canvas.onpointerdown = (e) => {
    drag = true;
    moved = false;
    lx = e.clientX;
    ly = e.clientY;
    canvas.setPointerCapture(e.pointerId);
  };
  canvas.onpointermove = (e) => {
    if (!drag) return;
    const dx = e.clientX - lx,
      dy = e.clientY - ly;
    if (Math.abs(dx) + Math.abs(dy) > 1) moved = true;
    yaw -= dx * 0.009;
    pitch = Math.max(-1.2, Math.min(1.4, pitch + dy * 0.008));
    lx = e.clientX;
    ly = e.clientY;
    draw();
  };
  canvas.onpointerup = (e) => {
    drag = false;
    if (!moved) {
      const box = canvas.getBoundingClientRect();
      const x = Math.floor(((e.clientX - box.left) * pixelWidth) / w),
        y = Math.floor(((e.clientY - box.top) * pixelHeight) / h);
      const idx = owners[y * pixelWidth + x];
      if (idx >= 0) inspect(idx);
    }
  };
  return {
    zoom: scaleView,
    reset() {
      yaw = 0.62;
      pitch = 0.43;
      zoom = 1;
      draw();
    },
    dispose() {
      ob.disconnect();
      canvas.removeEventListener("wheel", wheel);
      canvas.remove();
    },
  };
}

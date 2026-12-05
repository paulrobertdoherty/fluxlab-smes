import * as T from "three";
import type { Metrics, Pack, Vec } from "./types";
import type { Layers, Mode } from "./scene";
import { heatColor } from "./field";
export const axisymmetric = (p: Pack) =>
  !p.path?.length && !p.helix &&
  Math.abs(p.axis[2]) > 0.999999 &&
  Math.hypot(p.center[0], p.center[1]) < 1e-9;
export const stressRgb = (
  r: Metrics,
  i: number,
  mode: Mode,
  stress?: number,
) => {
  const key = mode === "tension" ? "tensile_pa" : "compressive_pa";
  return heatColor((stress ?? r.loads[i][key]) / (r[key] || 1));
};
export type Surface = {
  geometry: T.BufferGeometry;
  idx: number;
  layer: "winding" | "band" | "support";
  stress?: number;
};
const vec = (p: Vec) => new T.Vector3(...p);
function cylinder(ri: number, ro: number, h: number) {
  const profile = [
    [ri, -h / 2],
    [ro, -h / 2],
    [ro, h / 2],
    [ri, h / 2],
    [ri, -h / 2],
  ];
  return new T.LatheGeometry(
    profile.map(([a, b]) => new T.Vector2(a, b)),
    80,
  ).rotateX(Math.PI / 2);
}
export function trussMembers(r: Metrics, layers: Layers) {
  if (r.model !== "truss_membrane_lp") return [];
  return r.structures.flatMap(member => {
    const tension = member.kind === "tension tie";
    const visible = tension ? layers.band : layers.support;
    return visible && member.link ? [{ ends: member.link, tension }] : [];
  });
}
// Geometries use laboratory coordinates. The scene rotates them into its y-up frame.
export function physicalSurfaces(
  r: Metrics,
  layers: Layers,
  all = false,
  cut = true,
): Surface[] {
  const out: Surface[] = [];
  r.packs.forEach((p, i) => {
    if (p.helix || p.path?.length) {
      if (layers.winding) {
        const points = r.paths[i].slice(0, -1).map(vec);
        const path = new T.CatmullRomCurve3(points, true);
        out.push({
          geometry: new T.TubeGeometry(
            path,
            points.length,
            Math.sqrt((p.build * p.height) / Math.PI),
            8,
            true,
          ),
          idx: i,
          layer: "winding",
        });
      }
      if (!p.helix) return;
      const [R] = p.helix,
        angle = (2 * Math.PI) / r.packs.length;
      for (const layer of ["band", "support"] as const)
        if (layers[layer]) {
          const a =
            p.radius +
            (layer === "band" ? 1 : -1) *
              (Math.hypot(p.height, p.build) / 2 +
                (layer === "band" ? p.band : p.former) / 2);
          const g = new T.TorusGeometry(
            R,
            a,
            32,
            Math.max(12, Math.ceil(96 / r.packs.length)),
            angle * (cut ? 0.56 : 1),
          );
          g.rotateZ(i * angle);
          out.push({ geometry: g, idx: i, layer });
        }
    } else if (all) {
      const orient = new T.Quaternion().setFromUnitVectors(
        new T.Vector3(0, 0, 1),
        vec(p.axis),
      );
      const shell = (ri: number, ro: number, layer: Surface["layer"]) => {
        if (layers[layer])
          out.push({
            idx: i,
            layer,
            geometry: cylinder(ri, ro, p.height)
              .applyQuaternion(orient)
              .translate(...p.center),
          });
      };
      shell(p.radius, p.radius + p.build, "winding");
      shell(p.radius + p.build, p.radius + p.build + p.band, "band");
      if (!axisymmetric(p)) shell(p.radius - p.former, p.radius, "support");
    }
  });
  if (layers.support || (all && layers.band && r.model === "truss_membrane_lp"))
    for (const s of r.structures) {
      if (r.model === "truss_membrane_lp") {
        if (!all || !(s.kind === "tension tie" ? layers.band : layers.support)) continue;
        const ys = s.link?.map(p => p[1]);
        if (ys && (Math.min(...ys) > s.outer || Math.max(...ys) < -s.outer)) continue;
      }
      if (s.link) {
        const [a, b] = s.link.map(vec),
          d = b.clone().sub(a),
          mid = a.clone().lerp(b, 0.5);
        const geom = new T.CylinderGeometry(s.outer, s.outer, d.length(), 12);
        geom
          .applyQuaternion(
            new T.Quaternion().setFromUnitVectors(
              new T.Vector3(0, 1, 0),
              d.normalize(),
            ),
          )
          .translate(mid.x, mid.y, mid.z);
        out.push({
          geometry: geom,
          idx: s.coil ?? 0,
          layer: "support",
          stress: s.stress_pa,
        });
        continue;
      }
      const idx = Math.max(
        0,
        r.packs.findIndex((p) => p.radius === s.outer),
      );
      out.push({
        geometry: cylinder(s.inner, s.outer, s.height).translate(0, 0, s.z),
        idx,
        layer: "support",
        stress: s.stress_pa || undefined,
      });
    }
  return out;
}
export function triangles(
  g: T.BufferGeometry,
  fn: (a: T.Vector3, b: T.Vector3, c: T.Vector3) => void,
) {
  const pos = g.getAttribute("position"),
    ids = g.index;
  const get = (i: number) =>
    new T.Vector3().fromBufferAttribute(pos, ids ? ids.getX(i) : i);
  for (let i = 0; i < (ids?.count ?? pos.count); i += 3)
    fn(get(i), get(i + 1), get(i + 2));
}
export type Section = {
  a: T.Vector3;
  b: T.Vector3;
  idx: number;
  layer: Surface["layer"];
  stress?: number;
};
export function section(r: Metrics, layers: Layers) {
  const segments: Section[] = [];
  for (const s of physicalSurfaces(r, layers, true, false)) {
    triangles(s.geometry, (a, b, c) => {
      const points: T.Vector3[] = [];
      for (const [u, v] of [
        [a, b],
        [b, c],
        [c, a],
      ])
        if (u.y <= 1e-9 !== v.y <= 1e-9)
          points.push(u.clone().lerp(v, (1e-9 - u.y) / (v.y - u.y)));
      if (points.length === 2)
        segments.push({
          a: points[0],
          b: points[1],
          idx: s.idx,
          layer: s.layer,
          stress: s.stress,
        });
    });
    s.geometry.dispose();
  }
  return segments;
}
export function fieldPaths(r: Metrics, lines: Vec[][]): Vec[][] {
  if (!r.packs.every(axisymmetric)) return lines;
  return [-0.4, Math.PI - 0.4, 0.4, Math.PI + 0.4].flatMap((phi) =>
    lines.map((line) =>
      line.map(
        ([x, y, z]) =>
          [
            Math.hypot(x, y) * Math.cos(phi),
            Math.hypot(x, y) * Math.sin(phi),
            z,
          ] as Vec,
      ),
    ),
  );
}
export function arrows(r: Metrics) {
  const span = Math.max(r.diameter, r.height),
    out: { a: T.Vector3; b: T.Vector3; inward: boolean }[] = [];
  for (const s of r.force_samples) {
    if (Math.hypot(...s.force) < 1e-18) continue;
    const p = r.packs[s.coil],
      a = vec(s.position),
      f = vec(s.force)
        .normalize()
        .multiplyScalar(span * 0.065);
    if (axisymmetric(p)) {
      const phi = Math.atan2(a.y, a.x);
      for (const rotation of [-phi, Math.PI - phi]) {
        const z = new T.Vector3(0, 0, 1);
        out.push({
          a: a.clone().applyAxisAngle(z, rotation),
          b: a.clone().add(f).applyAxisAngle(z, rotation),
          inward: s.inward,
        });
      }
    } else out.push({ a, b: a.clone().add(f), inward: s.inward });
  }
  return out;
}
export function drawArrow(
  ctx: CanvasRenderingContext2D,
  a: number[],
  b: number[],
  inward: boolean,
) {
  const dx = b[0] - a[0],
    dy = b[1] - a[1],
    d = Math.hypot(dx, dy);
  if (d < 1) return;
  const x = dx / d,
    y = dy / d,
    h = Math.min(5, d * 0.4);
  ctx.strokeStyle = inward ? "#ff9877" : "#84deb5";
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.moveTo(a[0], a[1]);
  ctx.lineTo(b[0], b[1]);
  ctx.lineTo(b[0] - h * x + h * 0.5 * y, b[1] - h * y - h * 0.5 * x);
  ctx.moveTo(b[0], b[1]);
  ctx.lineTo(b[0] - h * x - h * 0.5 * y, b[1] - h * y + h * 0.5 * x);
  ctx.stroke();
}

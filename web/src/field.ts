import type { FieldMap } from "./types";
export function at(m: FieldMap, x: number, z: number): [number, number] {
  const u = ((x / m.extent + 1) * (m.n - 1)) / 2,
    v = ((z / m.extent + 1) * (m.n - 1)) / 2;
  if (u < 0 || v < 0 || u > m.n - 1 || v > m.n - 1) return [0, 0];
  const i = Math.min(m.n - 2, Math.floor(u)),
    j = Math.min(m.n - 2, Math.floor(v)),
    s = u - i,
    t = v - j;
  const a = m.vectors[j * m.n + i],
    b = m.vectors[j * m.n + i + 1],
    c = m.vectors[(j + 1) * m.n + i],
    d = m.vectors[(j + 1) * m.n + i + 1];
  return [0, 1].map(
    (k) =>
      (1 - t) * ((1 - s) * a[k] + s * b[k]) + t * ((1 - s) * c[k] + s * d[k]),
  ) as [number, number];
}
export function traces(
  m: FieldMap,
  radius: number,
  z0 = 0,
): [number, number][][] {
  const lines: [number, number][][] = [],
    ds = m.extent / 120;
  for (const f of [0.4, 0.58, 0.73, 0.85, 0.95, 1.075]) {
    const start: [number, number] = [radius * f, z0];
    const side = (sign: number) => {
      let [x, z] = start;
      const pts: [number, number][] = [];
      for (let i = 0; i < 520; i++) {
        let [br, bz] = at(m, x, z);
        let mag = Math.hypot(br, bz);
        if (mag < 1e-10) break;
        [br, bz] = at(
          m,
          x + (sign * ds * br) / (2 * mag),
          z + (sign * ds * bz) / (2 * mag),
        );
        mag = Math.hypot(br, bz);
        if (mag < 1e-10) break;
        x += (sign * ds * br) / mag;
        z += (sign * ds * bz) / mag;
        if (Math.abs(z) > m.extent || x <= 0 || x > m.extent) break;
        pts.push([x, z]);
        if (i > 8 && Math.hypot(x - start[0], z - z0) < 1.1 * ds) break;
      }
      return pts;
    };
    const forward = side(1);
    const end = forward.at(-1);
    lines.push(
      end &&
        forward.length > 10 &&
        Math.hypot(end[0] - start[0], end[1] - z0) < 1.2 * ds
        ? [start, ...forward]
        : [...side(-1).reverse(), start, ...forward],
    );
  }
  return lines;
}
export const heatColor = (v: number) => {
  const colors = [
    [13, 26, 48],
    [27, 56, 107],
    [32, 119, 166],
    [51, 190, 185],
    [197, 219, 123],
    [255, 177, 86],
    [255, 114, 80],
  ];
  const q = Math.max(0, Math.min(1, v)) * (colors.length - 1),
    i = Math.min(colors.length - 2, Math.floor(q)),
    t = q - i;
  return colors[i].map((x, k) =>
    Math.round(x * (1 - t) + colors[i + 1][k] * t),
  );
};

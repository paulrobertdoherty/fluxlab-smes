import { useState } from "react";
import { type Report, type Frontier, sci } from "./types";
import { Select } from "./ui";
const axes = {
  wh_kg: "Energy density (Wh/kg)",
  energy_kwh: "Capacity (kWh)",
  mass_kg: "Magnet mass (kg)",
  stray_mt: "Stray field (mT)",
  crushing_ratio: "Crushing ratio",
  k: "Homogeneous virial K",
};
export function Explorer({
  report,
  grid,
  apply,
}: {
  report: Report;
  grid: boolean;
  apply: (c: Pick<Frontier, "id" | "config">) => void;
}) {
  const [x, setX] = useState<keyof typeof axes>("mass_kg"),
    [y, setY] = useState<keyof typeof axes>("wh_kg");
  if (grid) {
    const cells = new Map(
        report.archive.map((e) => [e.y * 8 + e.x, e.candidate]),
      ),
      max = Math.max(
        1e-30,
        ...report.archive.map((e) => e.candidate.result.wh_kg),
      );
    return (
      <div className="explorer">
        <h3>Architecture grid</h3>
        <p>
          Each occupied cell loads its highest-density design. Columns use u =
          crushing ratio / (1 + crushing ratio).
        </p>
        <div className="niche-grid">
          <span>Coils ↓ / u →</span>
          {Array.from({ length: 8 }, (_, i) => (
            <small key={i}>{sci(i / 8)}+</small>
          ))}
          {Array.from({ length: 8 }, (_, row) => (
            <div key={row} className="niche-row">
              <small>
                {row * 2 + 1}–{row * 2 + 2}
              </small>
              {Array.from({ length: 8 }, (_, col) => {
                const c = cells.get(row * 8 + col);
                return (
                  <button
                    key={col}
                    disabled={!c}
                    aria-label={
                      c
                        ? "Load niche " +
                          col +
                          "," +
                          row +
                          " candidate " +
                          (c.id + 1)
                        : "Empty niche"
                    }
                    title={c ? sci(c.result.wh_kg) + " Wh/kg" : "Empty"}
                    style={
                      c
                        ? {
                            background:
                              "hsl(214 65% " +
                              (90 - (40 * c.result.wh_kg) / max) +
                              "%)",
                          }
                        : {}
                    }
                    onClick={() => c && apply(c)}
                  >
                    {c ? "C" + (c.id + 1) : "·"}
                  </button>
                );
              })}
            </div>
          ))}
        </div>
      </div>
    );
  }
  const points = report.frontier.filter((p) => p[x] !== null && p[y] !== null);
  const extent = (key: keyof typeof axes) => {
    let a = Infinity,
      b = -Infinity;
    points.forEach((p) => {
      a = Math.min(a, p[key]!);
      b = Math.max(b, p[key]!);
    });
    return [a, b];
  };
  const [xmin, xmax] = extent(x),
    [ymin, ymax] = extent(y);
  const t = (v: number, a: number, b: number) =>
    a === b ? 0.5 : (v - a) / (b - a);
  return (
    <div className="explorer">
      <div className="form-grid">
        <Select
          label="Horizontal axis"
          options={axes}
          value={x}
          onChange={(v) => setX(v as typeof x)}
        />
        <Select
          label="Vertical axis"
          options={axes}
          value={y}
          onChange={(v) => setY(v as typeof y)}
        />
      </div>
      {points.length ? (
        <svg
          viewBox="0 0 640 160"
          role="img"
          aria-label="Pareto frontier scatter plot"
        >
          <path d="M72 12V127H620" fill="none" stroke="#8393a7" />
          {points.map((p) => (
            <circle
              key={p.id}
              cx={76 + t(p[x]!, xmin, xmax) * 540}
              cy={122 - t(p[y]!, ymin, ymax) * 105}
              r="4"
              fill="#4674e7"
              opacity=".8"
            >
              <title>
                {"C" +
                  (p.id + 1) +
                  " · " +
                  axes[x] +
                  " " +
                  sci(p[x]!) +
                  " · " +
                  axes[y] +
                  " " +
                  sci(p[y]!)}
              </title>
            </circle>
          ))}
          <text x="65" y="20" textAnchor="end">
            {sci(ymax)}
          </text>
          <text x="65" y="126" textAnchor="end">
            {sci(ymin)}
          </text>
          <text x="72" y="146">
            {sci(xmin)}
          </text>
          <text x="620" y="146" textAnchor="end">
            {sci(xmax)}
          </text>
        </svg>
      ) : (
        <p>
          No frontier designs have both selected quantities. Homogeneous K
          requires one isotropic structural grade.
        </p>
      )}
    </div>
  );
}

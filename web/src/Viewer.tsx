import {
  Box,
  Check,
  ChevronDown,
  Maximize2,
  Minimize2,
  Minus,
  Plus,
  RotateCcw,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { at, heatColor, traces } from "./field";
import { startScene, type Layers, type Mode, type ViewActions } from "./scene";
import {
  familyNames,
  num,
  type Config,
  type FieldMap,
  type Metrics,
} from "./types";
import { Segments } from "./ui";
type View = "3d" | "section" | "field";
function FlatView({
  map,
  r,
  c,
  view,
  layers,
  mode,
  pick,
}: {
  map: FieldMap;
  r: Metrics;
  c: Config;
  view: View;
  layers: Layers;
  mode: Mode;
  pick: (id: number) => void;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [probe, setProbe] = useState("");
  const [vectors, setVectors] = useState(true);
  const raster = useMemo(() => {
    const cv = document.createElement("canvas");
    cv.width = cv.height = map.n;
    const ctx = cv.getContext("2d")!;
    const img = ctx.createImageData(map.n, map.n);
    for (let j = 0; j < map.n; j++)
      for (let i = 0; i < map.n; i++) {
        const b = map.magnitude[(map.n - 1 - j) * map.n + i];
        const rgb = heatColor(Math.sqrt(b / map.max_t));
        img.data.set([...rgb, 255], 4 * (j * map.n + i));
      }
    ctx.putImageData(img, 0, 0);
    return cv;
  }, [map]);
  useEffect(() => {
    const cv = ref.current!,
      ctx = cv.getContext("2d")!;
    const plot = () => {
      const w = cv.clientWidth,
        h = cv.clientHeight,
        d = Math.min(devicePixelRatio, 2);
      cv.width = w * d;
      cv.height = h * d;
      ctx.setTransform(d, 0, 0, d, 0, 0);
      ctx.clearRect(0, 0, w, h);
      const extent =
          view === "field"
            ? map.extent
            : Math.max(r.diameter * 0.6, r.height * 0.77),
        scale = Math.min(w / (2.15 * extent), h / (2.02 * extent));
      const X = (v: number) => w / 2 + v * scale,
        Y = (v: number) => h / 2 - v * scale;
      if (view === "field") {
        const size = 2 * map.extent * scale;
        ctx.drawImage(raster, w / 2 - size / 2, h / 2 - size / 2, size, size);
      }
      ctx.lineWidth = 1;
      const spacing = extent / 6;
      for (let i = -16; i <= 16; i++) {
        ctx.strokeStyle = i === 0 ? "#69889d" : "#354250";
        ctx.globalAlpha = i === 0 ? 0.8 : 0.45;
        ctx.beginPath();
        ctx.moveTo(X(i * spacing), 0);
        ctx.lineTo(X(i * spacing), h);
        ctx.moveTo(0, Y(i * spacing));
        ctx.lineTo(w, Y(i * spacing));
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
      if (layers.lines && r.packs.every((p) => p.axis[2] > 0.999999)) {
        for (const pts of traces(map, r.packs[0].radius))
          for (const side of [-1, 1]) {
            ctx.beginPath();
            pts.forEach(([x, z], k) =>
              k ? ctx.lineTo(X(side * x), Y(z)) : ctx.moveTo(X(side * x), Y(z)),
            );
            ctx.strokeStyle = "rgba(104,234,218,.72)";
            ctx.lineWidth = 1;
            ctx.stroke();
          }
      }
      if (view === "field" && vectors) {
        for (let j = 1; j < 19; j++)
          for (let i = 1; i < 19; i++) {
            const x = map.extent * (i / 9.5 - 1),
              z = map.extent * (j / 9.5 - 1),
              [a, b] = at(map, x, z),
              mag = Math.hypot(a, b);
            if (!mag) continue;
            const len = 6,
              dx = (a / mag) * len,
              dy = (-b / mag) * len;
            ctx.beginPath();
            ctx.moveTo(X(x) - dx, Y(z) - dy);
            ctx.lineTo(X(x) + dx, Y(z) + dy);
            ctx.lineTo(
              X(x) + dx * 0.4 + dy * 0.35,
              Y(z) + dy * 0.4 - dx * 0.35,
            );
            ctx.moveTo(X(x) + dx, Y(z) + dy);
            ctx.lineTo(
              X(x) + dx * 0.4 - dy * 0.35,
              Y(z) + dy * 0.4 + dx * 0.35,
            );
            ctx.strokeStyle = "#ddeafaaa";
            ctx.stroke();
          }
      }
      const aligned = r.packs.every(
        (p) =>
          p.axis[2] > 0.99999 &&
          Math.abs(p.center[0]) + Math.abs(p.center[1]) < 1e-9,
      );
      if (aligned)
        r.packs.forEach((p, id) => {
          const inner = p.radius,
            outer = inner + p.build;
          for (const s of [-1, 1]) {
            const rect = (ri: number, ro: number, color: string) => {
              const left = X(s === 1 ? ri : -ro),
                top = Y(p.center[2] + p.height / 2);
              ctx.fillStyle = color;
              ctx.strokeStyle = color;
              ctx.lineWidth = 1.3;
              if (view === "section")
                ctx.fillRect(left, top, (ro - ri) * scale, p.height * scale);
              else
                ctx.strokeRect(left, top, (ro - ri) * scale, p.height * scale);
            };
            const ratio =
              r.loads[id][
                mode === "tension" ? "tensile_pa" : "compressive_pa"
              ] /
              Math.max(1, mode === "tension" ? r.tensile_pa : r.compressive_pa);
            if (layers.winding)
              rect(
                inner,
                outer,
                mode === "material"
                  ? "#ce8a55"
                  : "rgb(" + heatColor(ratio).join(",") + ")",
              );
            if (layers.support) rect(inner - c.former, inner, "#6f8ca3");
            if (layers.band) rect(outer, outer + c.band, "#becada");
            if (layers.winding && view === "section") {
              ctx.fillStyle = "#7e4d32";
              for (let k = 1; k < 9; k++)
                ctx.fillRect(
                  X(s === 1 ? inner : -outer),
                  Y(p.center[2] + p.height / 2 - (p.height * k) / 9),
                  p.build * scale,
                  0.7,
                );
            }
          }
        });
      ctx.font = '10px "IBM Plex Mono",monospace';
      ctx.fillStyle = "#9aafbf";
      ctx.fillText("z", X(0) + 6, 19);
      ctx.fillText("x", w - 18, Y(0) - 6);
    };
    const ob = new ResizeObserver(plot);
    ob.observe(cv);
    plot();
    return () => ob.disconnect();
  }, [map, r, c, view, layers, mode, raster, vectors]);
  const pos = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const ext =
        view === "field"
          ? map.extent
          : Math.max(r.diameter * 0.6, r.height * 0.77),
      s = Math.min(rect.width / (2.15 * ext), rect.height / (2.02 * ext));
    return [
      (e.clientX - rect.left - rect.width / 2) / s,
      (rect.height / 2 - e.clientY + rect.top) / s,
    ];
  };
  return (
    <>
      <canvas
        className="flat-canvas"
        ref={ref}
        aria-label={
          view === "field"
            ? "Calculated field magnitude and vectors in the x-z plane"
            : "Calculated meridional section"
        }
        onMouseLeave={() => setProbe("")}
        onMouseMove={(e) => {
          const [x, z] = pos(e);
          setProbe(
            Math.abs(x) <= map.extent && Math.abs(z) <= map.extent
              ? num(
                  map.magnitude[
                    Math.round(((z / map.extent + 1) * (map.n - 1)) / 2) *
                      map.n +
                      Math.round(((x / map.extent + 1) * (map.n - 1)) / 2)
                  ],
                  3,
                ) + " T"
              : "",
          );
        }}
        onClick={(e) => {
          const [x, z] = pos(e);
          const i = r.packs.findIndex(
            (p) =>
              Math.abs(x) >= p.radius - c.former &&
              Math.abs(x) <= p.radius + p.build + c.band &&
              Math.abs(z - p.center[2]) <= p.height / 2,
          );
          if (i >= 0) pick(i);
        }}
      />
      {view === "field" && (
        <>
          <button
            className={"hud-vector " + (vectors ? "active" : "")}
            onClick={() => setVectors(!vectors)}
          >
            Vector field {vectors && <Check size={12} />}
          </button>
          <div className="heat-key">
            <span>|B| (T) · √ scale</span>
            <i />
            <div>
              0 <span>{num(map.max_t, 2)}</span>
            </div>
          </div>
        </>
      )}
      {probe && <span className="probe">{probe}</span>}
    </>
  );
}
export default function Viewer({
  config: c,
  result: r,
  map,
  busy,
}: {
  config: Config;
  result: Metrics;
  map: FieldMap;
  busy: boolean;
}) {
  const [view, setView] = useState<View>("3d"),
    [mode, setMode] = useState<Mode>("material"),
    [expanded, setExpanded] = useState(false),
    [settings, setSettings] = useState(false),
    [selected, setSelected] = useState<number | null>(null);
  const [layers, setLayers] = useState<Layers>({
    winding: true,
    band: true,
    support: true,
    lines: true,
  });
  const holder = useRef<HTMLDivElement>(null),
    actions = useRef<ViewActions | null>(null);
  useEffect(() => {
    if (!r.mechanical_supported && mode !== "material") setMode("material");
    setSelected(null);
    if (view !== "3d" || !holder.current) return;
    const a = startScene(holder.current, c, r, map, layers, mode, setSelected);
    actions.current = a;
    return () => {
      a.dispose();
      actions.current = null;
    };
  }, [c, r, map, layers, mode, view]);
  useEffect(() => {
    if (!expanded) return;
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") setExpanded(false);
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [expanded]);
  const pick = selected !== null && r.packs[selected] ? selected : null;
  const aligned = r.packs.every(
    (p) =>
      p.axis[2] > 0.99999 &&
      Math.abs(p.center[0]) + Math.abs(p.center[1]) < 1e-9,
  );
  return (
    <section
      className={"card viewport-card " + (expanded ? "expanded" : "")}
      aria-label="Assembly viewport"
    >
      <div className="panel-head">
        <h2>
          <Box />
          Assembly viewport
        </h2>
        <div className="head-actions">
          <Segments<View>
            value={view}
            label="Viewport mode"
            items={[
              { id: "3d", label: "3D model" },
              { id: "section", label: "Section" },
              { id: "field", label: "Field map" },
            ]}
            change={(v) => {
              setView(v);
              setSelected(null);
            }}
          />
          <button
            className="icon-btn expand"
            title={expanded ? "Exit expanded view" : "Expand viewport"}
            aria-label={expanded ? "Exit expanded view" : "Expand viewport"}
            onClick={() => setExpanded(!expanded)}
          >
            {expanded ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
          </button>
        </div>
      </div>
      <div className="scene">
        <div
          className="scene-surface"
          ref={holder}
          role="img"
          aria-label={
            "Interactive " +
            familyNames[c.family] +
            " assembly. Drag to rotate and scroll to zoom."
          }
        />
        {view !== "3d" && (
          <FlatView
            r={r}
            c={c}
            map={map}
            view={view}
            layers={layers}
            mode={mode}
            pick={setSelected}
          />
        )}
        <div className="scene-label">
          <i />
          {busy
            ? "UPDATING"
            : view === "3d"
              ? "3D CUTAWAY"
              : view === "field"
                ? "FIELD MAGNITUDE"
                : "X–Z SECTION"}
        </div>
        {view === "3d" && (
          <div className="view-tools">
            <button
              title="Zoom in"
              aria-label="Zoom in"
              onClick={() => actions.current?.zoom(1.2)}
            >
              <Plus />
            </button>
            <button
              title="Zoom out"
              aria-label="Zoom out"
              onClick={() => actions.current?.zoom(1 / 1.2)}
            >
              <Minus />
            </button>
            <button
              title="Reset camera"
              aria-label="Reset camera"
              onClick={() => actions.current?.reset()}
            >
              <RotateCcw />
            </button>
          </div>
        )}
        {mode !== "material" && (
          <div className="stress-key">
            {mode === "tension" ? "Tensile" : "Compressive"} stress · 0–
            {num(
              (mode === "tension" ? r.tensile_pa : r.compressive_pa) / 1e6,
              1,
            )}{" "}
            MPa
          </div>
        )}
        {view === "section" && !aligned && (
          <div className="view-notice">
            Winding sections require coaxial packs. Inspect this geometry in the
            3D model or field map.
          </div>
        )}
        <div className="scene-bottom">
          <div className="axis-glyph" aria-label="Laboratory coordinates">
            <i className="ax-z" />
            <i className="ax-x" />
            <i className="ax-y" />
            <b className="letter-z">Z</b>
            <b className="letter-x">X</b>
            <b className="letter-y">Y</b>
          </div>
          <span className="scene-help">
            {view === "3d"
              ? "Drag to orbit · Scroll to zoom"
              : "Hover to probe field"}
          </span>
        </div>
        {pick !== null && (
          <div className="inspect-card">
            <button
              aria-label="Close coil inspection"
              onClick={() => setSelected(null)}
            >
              <X size={12} />
            </button>
            <strong>Coil {String(pick + 1).padStart(2, "0")}</strong>
            <span>
              {r.packs[pick].turns} turns · {num(r.packs[pick].current, 0)} A
            </span>
            <span>{num(r.loads[pick].peak_t, 3)} T peak</span>
          </div>
        )}
      </div>
      <div className="layer-bar">
        <div className="layer-list">
          {(
            [
              ["winding", "Conductor"],
              ["band", "Reinforcement"],
              ["support", "Support"],
              ["lines", "Field lines"],
            ] as const
          ).map(([k, label]) => (
            <button
              key={k}
              className={"layer " + k + (layers[k] ? "" : " hidden-layer")}
              aria-pressed={layers[k]}
              title={"Toggle " + label.toLowerCase()}
              onClick={() => setLayers({ ...layers, [k]: !layers[k] })}
            >
              <i />
              {label}
            </button>
          ))}
        </div>
        <div className="popover-anchor">
          <button
            className="display-btn"
            onClick={() => setSettings(!settings)}
            aria-expanded={settings}
            title="Display settings"
          >
            <SlidersHorizontal size={14} />
            <span>Display</span>
            <ChevronDown size={12} />
          </button>
          {settings && (
            <div className="popover display-menu">
              <h4>Color by</h4>
              {(["material", "tension", "compression"] as const).map((v) => (
                <button
                  key={v}
                  disabled={v !== "material" && !r.mechanical_supported}
                  onClick={() => {
                    setMode(v);
                    setSettings(false);
                  }}
                >
                  {v === "material"
                    ? "Material"
                    : v === "tension"
                      ? "Tensile stress"
                      : "Compressive stress"}
                  {v === mode && <Check size={14} />}
                </button>
              ))}
              <p>
                Sleeve cutaway and turn courses are visual approximations.
                Stress colors show pack-level estimates.
              </p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

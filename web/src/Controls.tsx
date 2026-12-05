import {
  ArrowUpRight,
  ChevronDown,
  Info,
  Minus,
  Plus,
  Settings2,
  SlidersHorizontal,
} from "lucide-react";
import Freeform from "./Freeform";
import { convert, native } from "./engine";
import type { Metrics } from "./types";
import { useEffect, useState } from "react";
import {
  connectionNames,
  emptyPose,
  familyNames,
  type Bound,
  type Config,
  type Database,
  type Pose,
  type Search,
} from "./types";
import { Modal, NumberField, Select } from "./ui";
type Props = {
  c: Config;
  db: Database;
  change: (c: Config) => void;
  openLibrary: () => void;
};
const thermalNames: Record<string, string> = {
  sc: "Superconductor",
  reinforcement: "Tension reinforcement",
  support: "Compression support",
};
export function Controls({
  c,
  db,
  change,
  openLibrary,
  advanced,
  result,
}: { advanced: () => void; result: Metrics | null } & Props) {
  const [tab, setTab] = useState("Geometry");
  const [builder, openBuilder] = useState(false),
    [message, notify] = useState("");
  async function openFree() {
    try {
      if (["helical","toroidal","curve_3d","contour_toroid"].includes(c.family))
        change({
          ...c,
          family: "freeform",
          count: 1,
          poses: [emptyPose()],
          mirror_z: false,
        });
      else if (c.family !== "freeform") change(await convert(c));
      openBuilder(true);
      notify("");
    } catch (e) {
      notify(String(e));
    }
  }
  const put = (k: keyof Config, v: unknown) => change({ ...c, [k]: v });
  const presets: Record<string, Partial<Config>> = {
    curve_3d:{count:1,radius:0.4,build:0.03,height:0.025,turns:30,current:20,curves:[]},
    contour_toroid:{count:4,radius:0.4,build:0.03,height:0.025,turns:30,current:20,major_radius:1.6,contour:undefined},
    helical: {
      count: 6,
      major_radius: 0.9,
      radius: 0.3,
      build: 0.02,
      height: 0.025,
      turns: 30,
      current: 15,
      band: 0.004,
      former: 0.004,
      pitch_number: 6,
      prestress_mpa: 0,
    },
    single: { count: 1, height: 0.28 },
    coaxial: { count: 3, height: 0.105, gap: 0.062 },
    pancake: { count: 5, height: 0.028, gap: 0.022 },
    concentric: { count: 3, height: 0.22, gap: 0.025 },
    opposing: { count: 2, height: 0.105, gap: 0.07 },
    toroidal: { count: 6, height: 0.105, major_radius: 1.6 },
  };
  return (
    <section className="card controls-card">
      <div className="panel-head">
        <h2>
          <SlidersHorizontal />
          Design parameters
        </h2>
        <span className="unit-tag">SI units</span>
      </div>
      <div className="tab-line" aria-label="Parameter groups">
        {["Geometry", "Materials", "Constraints"].map((x) => (
          <button
            key={x}
            aria-pressed={tab === x}
            className={tab === x ? "active" : ""}
            onClick={() => setTab(x)}
          >
            {x}
          </button>
        ))}
      </div>
      <div className="config-body">
        {tab === "Geometry" ? (
          <>
            <Select
              label="Coil configuration"
              value={c.family}
              options={familyNames}
              onChange={(v) =>
                v === "freeform"
                  ? void openFree()
                  : change({
                      ...c,
                      ...presets[v],
                      family: v,
                      rotational_symmetry:1,
                      mirror_z: false,
                      mirror_reverse: false,
                      poses: [],
                      connection:
                        c.connection === "opposing" ? "series" : c.connection,
                    })
              }
            />
            {!["helical","toroidal","curve_3d","contour_toroid"].includes(c.family) && (
              <button className="text-btn" onClick={openFree}>
                {c.family === "freeform"
                  ? "Edit freeform coils"
                  : "Convert to Freeform"}{" "}
                <ArrowUpRight size={14} />
              </button>
            )}
            {message && <p role="alert">{message}</p>}
            {builder && c.family === "freeform" && (
              <Freeform
                c={c}
                db={db}
                result={result}
                change={change}
                close={() => openBuilder(false)}
              />
            )}
            {c.family === "helical" && (
              <div className="form-grid">
                <NumberField
                  label="Major radius"
                  value={c.major_radius * 1000}
                  unit="mm"
                  onChange={(v) => put("major_radius", v / 1000)}
                />
                <NumberField
                  label="Poloidal turns per revolution"
                  value={c.pitch_number}
                  min={1}
                  max={24}
                  step={1}
                  onChange={(v) => put("pitch_number", v)}
                />
              </div>
            )}
            <div className="form-grid">
              <label className="field">
                <span>Coil count</span>
                <span className="stepper">
                  <button
                    aria-label="Remove one coil"
                    disabled={
                      c.count <= 1 || ["single", "freeform"].includes(c.family)
                    }
                    onClick={() => put("count", c.count - 1)}
                  >
                    <Minus size={13} />
                  </button>
                  <output>{c.family === "single" ? 1 : c.count}</output>
                  <button
                    aria-label="Add one coil"
                    disabled={
                      c.count >= 16 || ["single", "freeform"].includes(c.family)
                    }
                    onClick={() => put("count", c.count + 1)}
                  >
                    <Plus size={13} />
                  </button>
                </span>
              </label>
              <NumberField
                label="Turns per coil"
                value={c.turns}
                min={1}
                max={100000}
                step={1}
                onChange={(v) => put("turns", v)}
              />
              {[
                ["radius", "Inner radius"],
                ["build", "Winding build"],
                ["height", "Coil height"],
                ["gap", "Coil spacing"],
              ].map(([k, l]) => (
                <NumberField
                  key={k}
                  label={
                    k === "radius" && c.family === "helical"
                      ? "Minor radius"
                      : l
                  }
                  value={(c[k as keyof Config] as number) * 1000}
                  min={k === "gap" ? 0 : k === "radius" ? 10 : 1}
                  unit="mm"
                  onChange={(v) => put(k as keyof Config, v / 1000)}
                />
              ))}
            </div>
            <div className="current-control">
              <label htmlFor="current-range">Operating current</label>
              <span>
                <input
                  aria-label="Operating current in amperes"
                  type="number"
                  min=".001"
                  max="10000000"
                  step="any"
                  value={+c.current.toFixed(4)}
                  onChange={(e) => {
                    if (e.target.valueAsNumber > 0)
                      put("current", e.target.valueAsNumber);
                  }}
                />{" "}
                A
              </span>
              <input
                id="current-range"
                type="range"
                min={1}
                max={Math.max(1200, c.current)}
                step={1}
                value={c.current}
                style={
                  {
                    "--pct":
                      (c.current / Math.max(1200, c.current)) * 100 + "%",
                  } as React.CSSProperties
                }
                onChange={(e) => put("current", +e.target.value)}
              />
            </div>
          </>
        ) : tab === "Materials" ? (
          <>
            {(["sc", "reinforcement", "support"] as const).map((k) => (
              <Select
                key={k}
                label={thermalNames[k]}
                value={c[k].id}
                options={Object.fromEntries(
                  db[k === "sc" ? "superconductors" : "structures"].map((m) => [
                    m.id,
                    m.name,
                  ]),
                )}
                onChange={(id) =>
                  put(
                    k,
                    structuredClone(
                      db[k === "sc" ? "superconductors" : "structures"].find(
                        (m) => m.id === id,
                      )!,
                    ),
                  )
                }
              />
            ))}
            <NumberField
              label="Operating temperature"
              value={c.sc.temperature ?? 4.2}
              unit="K"
              min={0.01}
              onChange={(v) => put("sc", { ...c.sc, temperature: v })}
            />
            <button className="text-btn" onClick={openLibrary}>
              Edit material properties <ArrowUpRight size={14} />
            </button>
          </>
        ) : (
          <>
            <div className="form-grid">
              {(
                [
                  ["mass", "Maximum mass", "kg"],
                  ["min_kwh", "Minimum capacity", "kWh"],
                  ["diameter", "Maximum diameter", "m"],
                  ["height", "Maximum height", "m"],
                  ["stray_mt", "Maximum stray field", "mT"],
                  ["probe_radius", "Probe sphere radius", "m"],
                ] as const
              ).map(([k, l, u]) => (
                <NumberField
                  key={k}
                  label={l}
                  unit={u}
                  min={k === "probe_radius" ? 0.01 : 0}
                  value={c.limits[k]}
                  nullable={k !== "probe_radius"}
                  onChange={(v) =>
                    put("limits", {
                      ...c.limits,
                      [k]: Number.isNaN(v) ? null : v,
                    })
                  }
                />
              ))}
            </div>
            <p className="quiet-note">
              <Info size={15} />
              Stray field is sampled on a sphere centered at the laboratory
              origin. Blank limits are inactive.
            </p>
          </>
        )}
      </div>
      <button className="card-footer-btn" onClick={advanced}>
        <Settings2 size={15} />
        Advanced parameters
        <ChevronDown size={14} />
      </button>
    </section>
  );
}
export function Advanced({
  c,
  change,
  close,
}: {
  c: Config;
  change: (v: Config) => void;
  close: () => void;
}) {
  const [draft, set] = useState<Config>(structuredClone(c)),
    [coil, setCoil] = useState(0);
  const put = (k: keyof Config, v: unknown) =>
    set((prev) => ({ ...prev, [k]: v }));
  const p = draft.poses[coil] ?? emptyPose();
  const pose = (key: string, v: unknown) => {
    const poses = draft.poses.slice();
    while (poses.length <= coil) poses.push(emptyPose());
    poses[coil] = { ...poses[coil], [key]: v };
    put("poses", poses);
  };
  return (
    <Modal title="Advanced parameters" close={close} wide>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          change(draft);
          close();
        }}
      >
        <h3 className="form-heading">Winding and structure</h3>
        <div className="form-grid three">
          <Select
            label="Mechanical coupling" value={draft.coupling??"bonded"}
            options={{bonded:"Bonded winding",decoupled:"Strain-decoupled winding"}} onChange={v=>put("coupling",v)}
          />
          <Select
            label="Connection"
            value={draft.connection}
            options={connectionNames}
            onChange={(v) => put("connection", v)}
          />
          <NumberField
            label="Outer winding radius"
            value={(draft.radius + draft.build) * 1000}
            min={draft.radius * 1000 + 1}
            unit="mm"
            onChange={(v) => put("build", v / 1000 - draft.radius)}
          />
          <NumberField
            label="Toroid major radius"
            value={draft.major_radius}
            min={0.05}
            unit="m"
            onChange={(v) => put("major_radius", v)}
          />
          {(
            [
              ["band", "Band thickness", "mm", 1000],
              ["former", "Former thickness", "mm", 1000],
              ["plate_thickness", "Transfer plate thickness", "mm", 1000],
              ["fill", "Conductor fill", "%", 100],
              ["prestress_mpa", "Band prestress", "MPa", 1],
              ["safety", "Strength safety factor", "", 1],
              ["concentration", "Stress concentration", "", 1],
              ["auxiliary_mass", "Other modeled mass", "kg", 1],
            ] as const
          ).map(([k, l, u, m]) => (
            <NumberField
              key={k}
              label={l}
              unit={u}
              value={draft[k] * m}
              min={0}
              onChange={(v) => put(k, v / m)}
            />
          ))}
        </div>
        <h3 className="form-heading ruled">Individual coil settings</h3>
        <Select
          label="Selected coil"
          value={String(coil)}
          options={Object.fromEntries(
            Array.from(
              { length: draft.family === "single" ? 1 : draft.count },
              (_, i) => [i, "Coil " + String(i + 1).padStart(2, "0")],
            ),
          )}
          onChange={(v) => setCoil(+v)}
        />
        <div className="form-grid three separated">
          {(["x", "y", "z", "tilt", "azimuth"] as const).map((k) => (
            <NumberField
              key={k}
              label={
                k.length === 1
                  ? k.toUpperCase() + " offset"
                  : k === "tilt"
                    ? "Axial tilt"
                    : "Azimuth"
              }
              unit={k.length === 1 ? "m" : "°"}
              value={p[k]}
              onChange={(v) => pose(k, v)}
            />
          ))}
          <Select
            label="Current direction"
            value={p.reverse ? "reverse" : "forward"}
            options={{ forward: "Along winding", reverse: "Reversed" }}
            onChange={(v) => pose("reverse", v === "reverse")}
          />
          {(
            [
              "radius",
              "build",
              "turns",
              ...(draft.connection === "independent"
                ? ["current" as const]
                : []),
            ] as const
          ).map((k) => (
            <NumberField
              key={k}
              label={
                {
                  radius: "Inner radius override",
                  build: "Winding build override",
                  turns: "Turn count override",
                  current: "Coil current override",
                }[k]
              }
              unit={k === "current" ? "A" : k === "turns" ? "" : "m"}
              value={p[k] ?? null}
              nullable
              min={0.00001}
              onChange={(v) => pose(k, Number.isNaN(v) ? null : v)}
            />
          ))}
        </div>
        <p className="quiet-note">
          <Info size={15} />
          Coil overrides take precedence over shared inputs. Tilted and
          displaced windings support electromagnetic inspection. Their
          three-dimensional load paths require a structural model.
        </p>
        <div className="dialog-actions">
          <button className="btn secondary" type="button" onClick={close}>
            Cancel
          </button>
          <button className="btn primary" type="submit">
            Apply parameters
          </button>
        </div>
      </form>
    </Modal>
  );
}
export const variableLabels: Record<string, string> = {
  pitch_number: "Poloidal turns",
  plate_thickness: "Plate thickness",
  radius: "Inner radius",
  build: "Winding build",
  outer_radius: "Outer radius",
  height: "Coil height",
  count: "Coil count",
  gap: "Axial gap",
  turns: "Turns per coil",
  current: "Operating current",
  band: "Band thickness",
  former: "Former thickness",
  fill: "Winding fill fraction",
  prestress_mpa: "Band prestress",
  temperature: "Temperature",
  major_radius: "Toroid major radius",
  connection: "Connection index",
  family: "Geometry family index",
  sc_grade: "Superconductor index",
  reinforcement_grade: "Reinforcement index",
  support_grade: "Support index",
};
export const variableUnit = (k: string) =>
  k === "current" || k.endsWith(".current")
    ? "A"
    : k === "temperature"
      ? "K"
      : k === "prestress_mpa"
        ? "MPa"
        : k.endsWith(".tilt") || k.endsWith(".azimuth")
          ? "°"
          : [
                "radius",
                "build",
                "outer_radius",
                "height",
                "gap",
                "band",
                "former",
                "major_radius",
              ].includes(k) || /\.(x|y|z|radius|build)$/.test(k)
            ? "m"
            : "";
export function SearchSettings({
  search,
  change,
  close,
  db,
}: {
  search: Search;
  change: (s: Search) => void;
  close: () => void;
  db: Database;
}) {
  const [s, set] = useState<Search>(structuredClone(search)),
    [error, setError] = useState("");
  const [cap, setCap] = useState(2048);
  useEffect(() => {
    void native.then((n) => setCap(n ? 10000 : 2048));
  }, []);
  const [addKey, pick] = useState("height");
  const keys = { ...variableLabels };
  for (let i = 0; i < (s.config.family === "single" ? 1 : s.config.count); i++)
    for (const k of [
      "x",
      "y",
      "z",
      "tilt",
      "azimuth",
      "height",
      "band",
      "former",
      "prestress_mpa",
      "turns",
      "current",
      "reverse",
      "radius",
      "build",
    ])
      keys["pose." + i + "." + k] = "Coil " + (i + 1) + " · " + k;
  const harmonics: Record<string, number> = {};
  if (s.config.contour) {
    for (const field of ["a", "b", "c", "d", "alpha"] as const) {
      s.config.contour[field].forEach((value, i) => {
        const key = `contour.${field}.${i}`;
        keys[key] = `Contour ${field} · harmonic ${i + 1}`;
        harmonics[key] = value;
      });
    }
  }
  s.config.curves?.forEach((curve, i) => {
    for (const field of ["u", "v"] as const) {
      curve[field].forEach((coefficient, j) => {
        coefficient.forEach((value, k) => {
          const key = `curves.${i}.${field}.${j}.${k}`;
          keys[key] = `Curve ${i + 1} · ${field}${j + 1} ${"xyz"[k]}`;
          harmonics[key] = value;
        });
      });
    }
  });
  const presetLabels = {
    freeform: "REBCO + carbon fiber freeform",
    contour: "Fourier D-toroid discovery",
    pitch: "Variable-pitch helical FBC",
    curve: "3D curve discovery",
  };
  function preset(name: string) {
    const family = name === "freeform" ? "freeform" : name === "curve" ? "curve_3d" : "contour_toroid";
    const config: Config = {
      ...s.config,
      family,
      major_radius: 1.2, radius: 0.4, build: 0.03, height: 0.025,
      count: family === "curve_3d" ? 1 : name === "pitch" ? 2 : 4,
      turns: 40, current: 40, band: 0.008, former: 0.008, plate_thickness: 0.012,
      pitch_number: 2, mirror_z: false, rotational_symmetry: 1,
      connection: "series", coupling: "bonded", poses: [], curves: [], contour: undefined,
      sc: db.superconductors.find((m) => m.id === "rebco") ?? s.config.sc,
      reinforcement: db.structures.find((m) => m.id === "carbon") ?? s.config.reinforcement,
    };
    let shapeBound = { key: "radius", min: 0.2, max: 0.8, steps: 5 };
    if (family === "freeform") {
      config.poses = Array.from({ length: config.count }, (_, i) => ({
        ...emptyPose(),
        z: (i - 1.5) * 0.08,
      }));
    } else if (family === "curve_3d") {
      config.curves = [{
        center: [0, 0, 0],
        u: [[0.4, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0]],
        v: [[0, 0.4, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0]],
      }];
      shapeBound = { key: "curves.0.u.1.2", min: -0.12, max: 0.12, steps: 5 };
    } else {
      config.contour = {
        a: [0.4, name === "pitch" ? 0 : 0.03, 0, 0], b: [0, 0, 0, 0],
        c: [0.4, 0, 0, 0], d: [0, 0, 0, 0],
        alpha: [0, 0, 0], continuous: name === "pitch",
      };
      shapeBound = { key: name === "pitch" ? "contour.alpha.0" : "contour.a.1", min: -0.15, max: 0.15, steps: 5 };
    }
    set({
      ...s, config, auto_size: true, families: [], lock_uniform: false,
      algorithm: family === "freeform" ? "map_elites" : "cmaes",
      topology: { ...s.topology, auto_size: true },
      bounds: [shapeBound, { key: "current", min: 20, max: 320, steps: 5 }],
      budget: Math.min(cap, 512),
    });
  }
  const available = Object.fromEntries(
    Object.entries(keys).filter(([k]) => !s.bounds.some((b) => b.key === k)),
  );
  const update = (i: number, k: keyof Bound, v: number) =>
    set({
      ...s,
      bounds: s.bounds.map((b, j) => (i === j ? { ...b, [k]: v } : b)),
    });
  const add = () => {
    const k = available[addKey] ? addKey : Object.keys(available)[0];
    if (!k) return;
    const [, index, property] = k.split(".");
    const raw = k.startsWith("pose.")
      ? (s.config.poses[Number(index)]?.[property as keyof Pose] ??
        s.config[property as keyof Config] ??
        0)
      : (harmonics[k] ?? s.config[k as keyof Config]);
    const defaultVal =
      typeof raw === "number"
        ? raw
        : k === "temperature"
          ? (s.config.sc.temperature ?? 4.2)
          : 1;
    const categorical =
      k.includes("grade") || ["connection", "family"].includes(k);
    let min = defaultVal * 0.75,
      max = defaultVal * 1.25;
    if (k in harmonics) {
      const delta = k.startsWith("contour.alpha") ? 0.1 : s.config.radius / 8;
      min = Math.max(-20, defaultVal - delta);
      max = Math.min(20, defaultVal + delta);
    }
    if (min > max) [min, max] = [max, min];
    if (
      defaultVal === 0 &&
      k.startsWith("pose.") &&
      ["x", "y", "z"].includes(property)
    ) {
      min = -s.config.height / 2;
      max = s.config.height / 2;
    }
    if (categorical) {
      min = 0;
      max =
        k === "sc_grade"
          ? db.superconductors.length - 1
          : k.includes("grade")
            ? db.structures.length - 1
            : k === "family"
              ? 9
              : 3;
    }
    if (
      k === "count" ||
      k === "pitch_number" ||
      k === "turns" ||
      k.endsWith(".turns")
    ) {
      min = Math.max(1, Math.floor(min));
      max = Math.ceil(max);
    }
    if (k === "count") max = Math.min(16, max);
    if (k === "pitch_number") max = Math.min(24, max);
    if (k === "fill") max = Math.min(0.95, max);
    if (k.endsWith(".reverse")) {
      min = 0;
      max = 1;
    }
    if (k === "outer_radius") {
      min = s.config.radius + 0.001;
      max = s.config.radius + s.config.build * 1.3;
    }
    set({
      ...s,
      bounds: [
        ...s.bounds,
        {
          key: k,
          min: +min.toPrecision(5),
          max: +max.toPrecision(5),
          steps: 5,
        },
      ],
    });
  };
  return (
    <Modal title="Optimization settings" close={close} wide>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (s.bounds.some((b) => b.max < b.min)) {
            setError("Each maximum must be at least its minimum.");
            return;
          }
          if (
            s.bounds.some((b) => b.key === "outer_radius") &&
            s.bounds.some((b) => b.key === "build")
          ) {
            setError("Choose outer radius or winding build as a variable.");
            return;
          }
          if (s.population !== 0 && s.population < 4) {
            setError(
              "Choose an automatic population of 0 or a population of at least 4.",
            );
            return;
          }
          const t = s.topology;
          if (
            ["ga", "nsga2", "map_elites", "cmaes", "tournament"].includes(s.algorithm) &&
            (t.min_coils > t.max_coils ||
              s.bounds.some(
                (b) =>
                  b.key === "count" &&
                  (b.min < t.min_coils || b.max > t.max_coils),
              ))
          ) {
            setError(
              "Coil-count bounds must fit within the architecture limits.",
            );
            return;
          }
          change(s);
          close();
        }}
      >
        <div className="preset-buttons" aria-label="Discovery presets">
          {Object.entries(presetLabels).map(([id, title]) => (
            <button key={id} type="button" className="btn secondary" onClick={() => preset(id)}>
              {title}
            </button>
          ))}
        </div>
        <div className="form-grid three">
          <Select
            label="Search method"
            value={s.algorithm}
            options={{
              cmaes: "CMA-ES",
              tournament: "Cross-family tournament",
              ga: "Genetic algorithm",
              nsga2: "NSGA-II",
              map_elites: "MAP-Elites",
              de: "Differential evolution",
              grid: "Bounded grid search",
            }}
            onChange={(v) => set({ ...s, algorithm: v })}
          />
          <NumberField
            label="Evaluation budget"
            value={s.budget}
            min={1}
            max={cap}
            step={1}
            onChange={(v) => set({ ...s, budget: v })}
          />
          <NumberField
            label="Random seed"
            value={s.seed}
            min={0}
            max={4294967295}
            step={1}
            onChange={(v) => set({ ...s, seed: v })}
          />
        </div>
        <div className="form-grid three separated">
          <Select
            label="Optimization goal"
            value={s.goal}
            options={{
              wh_kg: "Energy density",
              force_balanced: "Force balance",
              low_stray: "Low stray field",
              diversity: "Diversity (MAP-Elites)",
            }}
            onChange={(v) =>
              set({
                ...s,
                goal: v,
                algorithm: v === "diversity" ? "map_elites" : s.algorithm,
              })
            }
          />
          <NumberField
            label="Population (0 = automatic)"
            min={0}
            max={128}
            step={1}
            value={s.population}
            onChange={(v) => set({ ...s, population: v })}
          />
        </div>
        {["ga", "nsga2", "map_elites", "cmaes", "tournament"].includes(s.algorithm) && (
          <>
            <h3 className="form-heading ruled">Architecture limits</h3>
            <div className="form-grid three">
              {(
                [
                  ["min_coils", "Minimum coils"],
                  ["max_coils", "Maximum coils"],
                  ["radial_limit", "Maximum radius (m)"],
                  ["axial_limit", "Maximum |z| (m)"],
                ] as const
              ).map(([k, label]) => (
                <NumberField
                  key={k}
                  label={label}
                  value={s.topology[k]}
                  min={k.endsWith("coils") ? 1 : 0.001}
                  max={k.endsWith("coils") ? 16 : 200}
                  onChange={(v) =>
                    set({ ...s, topology: { ...s.topology, [k]: v } })
                  }
                />
              ))}
            </div>
            <label>
              <input
                type="checkbox"
                checked={s.auto_size ?? s.topology.auto_size}
                onChange={(e) =>
                  set({
                    ...s,
                    auto_size: e.target.checked,
                    topology: { ...s.topology, auto_size: e.target.checked },
                  })
                }
              />{" "}
              Auto-size structural dimensions
            </label>
            <label>
              <input
                type="checkbox"
                checked={s.lock_uniform ?? false}
                onChange={(e) => set({ ...s, lock_uniform: e.target.checked })}
              />{" "}
              Lock bounded coil dimensions to shared values
            </label>
          </>
        )}
        <h3 className="form-heading ruled">Optimization bounds</h3>
        <p className="muted">
          Listed bounds constrain trial coordinates. Genetic methods also vary
          coil topology and unbounded coil dimensions. Lengths are in meters.
        </p>
        <div className="bounds-list">
          {s.bounds.map((b, i) => (
            <div className="bound-row" key={b.key}>
              <span>
                {keys[b.key] ?? b.key}
                <small>{variableUnit(b.key)}</small>
              </span>
              <NumberField
                label="Minimum"
                value={b.min}
                onChange={(v) => update(i, "min", v)}
              />
              <NumberField
                label="Maximum"
                value={b.max}
                onChange={(v) => update(i, "max", v)}
              />
              {s.algorithm === "grid" && (
                <NumberField
                  label="Steps"
                  value={b.steps}
                  min={2}
                  max={200}
                  step={1}
                  onChange={(v) => update(i, "steps", v)}
                />
              )}
              <button
                aria-label={"Fix " + (keys[b.key] ?? b.key)}
                title="Remove from search"
                className="icon-btn"
                type="button"
                onClick={() =>
                  set({ ...s, bounds: s.bounds.filter((_, j) => j !== i) })
                }
              >
                <Minus size={16} />
              </button>
            </div>
          ))}
        </div>
        <div className="add-variable">
          <Select
            label="Add variable"
            value={
              available[addKey] ? addKey : (Object.keys(available)[0] ?? "")
            }
            options={available}
            onChange={pick}
          />
          <button className="btn secondary" type="button" onClick={add}>
            <Plus size={15} />
            Add
          </button>
        </div>
        {s.bounds.some(
          (b) =>
            b.key.includes("grade") || ["family", "connection"].includes(b.key),
        ) && (
          <div className="note">
            Catalog indices start at 0 in library order. Geometry order is
            single, coaxial, pancake, concentric, opposing, toroidal, freeform
            and helical. Connection order is series, opposing, parallel,
            independent.
          </div>
        )}
        {error && <p className="error-message">{error}</p>}
        <div className="dialog-actions">
          <button className="btn secondary" type="button" onClick={close}>
            Cancel
          </button>
          <button className="btn primary" type="submit">
            Save settings
          </button>
        </div>
      </form>
    </Modal>
  );
}

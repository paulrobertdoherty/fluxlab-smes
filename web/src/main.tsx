import "@fontsource-variable/inter/wght.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
import {
  BookOpen,
  ChevronDown,
  CircleCheck,
  Database as Db,
  Download,
  FileJson,
  Gauge,
  Info,
  LayoutDashboard,
  LoaderCircle,
  Magnet,
  Play,
  ShieldCheck,
  Square,
  Table2,
  Weight,
  X,
  Zap,
} from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import dbSource from "../../data/materials.json";
import { Advanced, Controls, SearchSettings } from "./Controls";
import Documentation from "./Documentation";
import { calculate, download, importDesign, optimize, ready } from "./engine";
import Library from "./Library";
import {
  Comparison,
  History,
  Margins,
  MetricDetails,
  Validation,
} from "./Reports";
import "./styles.css";
import type {
  Candidate,
  Config,
  Database,
  Material,
  Metrics,
  Progress,
  Report,
  Search,
  Study,
} from "./types";
import { familyNames, num, sci } from "./types";
import { Status } from "./ui";
import Viewer from "./Viewer";

const catalog = dbSource as unknown as Database;
const load = <T,>(k: string, fallback: T): T => {
  try {
    const v = localStorage.getItem("fluxlab-v1-" + k);
    return v ? JSON.parse(v) : fallback;
  } catch {
    return fallback;
  }
};
const persist = (k: string, v: unknown) => {
  try {
    localStorage.setItem("fluxlab-v1-" + k, JSON.stringify(v));
  } catch {
    /* The session remains usable with storage disabled. */
  }
};
function Brand() {
  return (
    <span className="brand">
      <svg width="31" height="31" viewBox="0 0 36 36" fill="none" aria-hidden>
        <g strokeWidth="3" strokeLinejoin="round" strokeLinecap="round">
          <path d="m3 12 14.8-7.2L33 12l-15.2 7.2Z" stroke="#80a3ff" />
          <path d="m3.2 17.7 14.6 7.1 15-7.1" stroke="#608dff" />
          <path d="m3.2 23.5 14.6 7.1 15-7.1" stroke="#4175ff" />
        </g>
      </svg>
      <strong>Fluxlab</strong>
    </span>
  );
}
const navs = [
  { id: "Workspace", icon: LayoutDashboard },
  { id: "Material library", icon: Db },
  { id: "Validation", icon: ShieldCheck },
];
function Stat({
  icon,
  title,
  value,
  unit,
  note,
  color,
  click,
}: {
  icon: ReactNode;
  title: string;
  value: string;
  unit: string;
  note: string;
  color: string;
  click: () => void;
}) {
  return (
    <button
      className={"card stat " + color}
      onClick={click}
      title={"Inspect " + title.toLowerCase()}
    >
      <div className="stat-top">
        <span className="stat-icon">{icon}</span>
        <span>{title}</span>
      </div>
      <div className="stat-number">
        {value}
        <span>{unit}</span>
      </div>
      <div className="stat-note">{note}</div>
    </button>
  );
}
function App({ initial }: { initial: Study }) {
  const [tab, setTab] = useState("Workspace"),
    [db, setDb] = useState<Database>(() => load("catalog", catalog));
  const [settings, setSettings] = useState<Search>(() => ({
      ...initial.report.search,
      ...load("settings", initial.report.search),
    })),
    [c, setConfig] = useState<Config>(() => ({
      ...initial.report.search.config,
      ...load("settings", initial.report.search).config,
    }));
  const [report, setReport] = useState<Report>(initial.report),
    [initialRun, example] = useState(true);
  const [calculated, setCalculated] = useState({
    c: initial.report.search.config,
    r: initial.baseline,
    map: initial.map,
  });
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [editing, setEditing] = useState(""),
    [menu, setMenu] = useState(false),
    [doc, setDoc] = useState(false),
    [detail, setDetail] = useState<{ c: Config; r: Metrics } | null>(null);
  const [progress, setProgress] = useState<Progress[] | null>(null),
    [stopping, stop] = useState(false),
    [engine, setEngine] = useState("Starting Rust engine"),
    [readyState, setReady] = useState<"starting" | "online" | "offline">(
      "starting",
    ),
    [toast, setToast] = useState(""),
    [studyLabel, setLabel] = useState("Reference configuration");
  const abort = useRef<AbortController | null>(null),
    exportBox = useRef<HTMLDivElement>(null),
    last = useRef(JSON.stringify(initial.report.search.config)),
    currentConfig = useRef(c);
  currentConfig.current = c;
  const fileInput=useRef<HTMLInputElement>(null);
  const [hosted,setHosted]=useState(false);
  const r = calculated.r;
  const search: Search = { ...settings, config: c };
  const running = progress !== null;
  useEffect(() => {
    ready
      .then((is) => {
        setHosted(is);
        setEngine(is ? "Rust · Axum / Rayon" : "Rust · WebAssembly");
        setReady("online");
      })
      .catch(() => {
        setEngine("Rust engine unavailable");
        setReady("offline");
      });
  }, []);
  useEffect(() => {
    persist("settings", { ...settings, config: c });
  }, [settings, c]);
  useEffect(() => {
    const encoded = JSON.stringify(c);
    if (last.current === encoded) {
      setBusy(false);
      setError("");
      return;
    }
    let live = true;
    setBusy(true);
    setError("");
    const timer = setTimeout(() => {
      calculate(c)
        .then(({ result, map }) => {
          if (live) {
            setCalculated({ c, r: result, map });
            last.current = encoded;
            setBusy(false);
          }
        })
        .catch((e) => {
          if (live) {
            setError(e.message);
            setBusy(false);
          }
        });
    }, 170);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [c]);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 3800);
    return () => clearTimeout(t);
  }, [toast]);
  useEffect(() => {
    if (!menu) return;
    const close = (e: PointerEvent) => {
      if (!exportBox.current?.contains(e.target as Node)) setMenu(false);
    };
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenu(false);
    };
    window.addEventListener("pointerdown", close);
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("pointerdown", close);
      window.removeEventListener("keydown", key);
    };
  }, [menu]);
  function change(v: Config) {
    setConfig(v);
    setLabel("Edited configuration");
  }
  function apply(v: Pick<Candidate, "config" | "id">) {
    setConfig(v.config);
    setLabel("Candidate C–" + String(v.id + 1).padStart(3, "0"));
    setToast("Candidate loaded into the workspace");
  }
  async function importJson(source:File | "workspace") {
    try {
      const data=source==="workspace"
        ? await fetch("/api/workspace").then(r=>{if(!r.ok)throw Error("No exported MCP design in this workspace");return r.json();})
        : JSON.parse(await source.text());
      const {config,study}=await importDesign(data);
      if(study) {
        setSettings(study);
        if(study.materials?.length) {
          const merged=(current:Material[],incoming:Material[])=>Array.from(new Map([...current,...incoming].map(m=>[m.id,m])).values());
          const next={...db,superconductors:merged(db.superconductors,study.materials.filter(m=>Number(m.tc)>0)),
            structures:merged(db.structures,study.materials.filter(m=>!m.tc))};
          setDb(next);persist("catalog",next);
        }
      }
      setConfig(config);setLabel(source==="workspace"?"MCP workspace":source.name);setTab("Workspace");
      setToast("Design imported");
    } catch(e) {setToast(e instanceof Error ? e.message : String(e));}
  }
  async function run() {
    if (abort.current) return;
    setMenu(false);
    setError("");
    stop(false);
    const controller = new AbortController();
    abort.current = controller;
    const input: Search = {
      ...search,
      materials: [...db.superconductors, ...db.structures],
    };
    setProgress([
      { evaluated: 0, total: input.budget, feasible: 0, best: null },
    ]);
    try {
      const result = await optimize(
        input,
        (p) => setProgress((a) => (a ? [...a, p] : [p])),
        controller.signal,
      );
      setReport(result);
      example(false);
      if (result.candidates.length && currentConfig.current === input.config) {
        const win = result.candidates[0];
        setConfig(win.config);
        setLabel("Candidate C–" + String(win.id + 1).padStart(3, "0"));
      }
      setToast(
        result.cancelled
          ? "Study cancelled. Completed evaluations retained."
          : result.candidates.length
            ? "Optimization complete · " +
              result.feasible +
              " feasible evaluations"
            : "Search finished with no feasible candidates",
      );
    } catch (e) {
      setToast(e instanceof Error ? e.message : String(e));
    } finally {
      abort.current = null;
      setProgress(null);
      stop(false);
    }
  }
  function output(kind: string) {
    setMenu(false);
    if (kind === "current") {
      const metrics = Object.entries(r).filter(
        ([, v]) =>
          typeof v === "number" || typeof v === "boolean" || v === null,
      );
      const components = Object.entries(r.mass).map(([k, v]) => [
        "mass_" + k + "_kg",
        v,
      ]);
      const columns = [...metrics, ...components];
      download(
        "fluxlab-current-configuration.csv",
        [
          columns.map(([k]) => k).join(","),
          columns.map(([, v]) => v ?? "").join(","),
        ].join("\r\n"),
        "text/csv",
      );
    } else if (kind === "csv") {
      const keys = [
        "id",
        "wh_kg",
        "energy_j",
        "energy_kwh",
        "mass_kg",
        "kwh_m3",
        "structural_wh_kg",
        "peak_t",
        "stray_mt",
        "tensile_pa",
        "compressive_pa",
        "strain",
        "current_margin",
        "virial_residual",
        "field_residual",
      ];
      const csv = report.candidates.map((item) =>
        [
          item.id + 1,
          ...keys.slice(1).map((k) => item.result[k as keyof Metrics] ?? ""),
        ].join(","),
      );
      download(
        "fluxlab-ranked-candidates.csv",
        [keys.join(","), ...csv].join("\r\n"),
        "text/csv",
      );
    } else if (kind === "pareto") {
      download(
        "fluxlab-pareto.csv",
        [
          [
            "id",
            "wh_kg",
            "energy_kwh",
            "mass_kg",
            "stray_mt",
            ...report.search.bounds.map((b) => b.key),
          ].join(","),
          ...report.frontier.map((p) =>
            [
              p.id + 1,
              p.wh_kg,
              p.energy_kwh,
              p.mass_kg,
              p.stray_mt,
              ...p.values,
            ].join(","),
          ),
        ].join("\r\n"),
        "text/csv",
      );
    } else if (kind === "inputs") {
      download(
        "fluxlab-study.json",
        JSON.stringify(
          { ...search, materials: [...db.superconductors, ...db.structures] },
          null,
          2,
        ),
        "application/json",
      );
    } else {
      download(
        "fluxlab-results.json",
        JSON.stringify(
          {
            schema_version: 2,
            model: "fluxlab-" + report.model_version,
            scope:
              "Modeled magnet assembly; cryogenic and power systems excluded",
            current: { configuration: calculated.c, results: r },
            run: report,
            sources: db.sources,
          },
          null,
          2,
        ),
        "application/json",
      );
    }
    setToast("Export prepared");
  }
  function saveMat(m: Material, group: "superconductors" | "structures") {
    const updated = {
      ...db,
      superconductors: db.superconductors.map((a) => (a.id === m.id ? m : a)),
      structures: db.structures.map((a) => (a.id === m.id ? m : a)),
    };
    if (!updated[group].some((a) => a.id === m.id))
      updated[group] = [...updated[group], m];
    setDb(updated);
    persist("catalog", updated);
    const next = { ...c };
    for (const k of ["sc", "reinforcement", "support"] as const)
      if (next[k].id === m.id) next[k] = structuredClone(m);
    next.poses = next.poses.map((p) => ({
      ...p,
      ...(p.support?.id === m.id ? { support: m } : {}),
      ...(p.reinforcement?.id === m.id ? { reinforcement: m } : {}),
    }));
    change(next);
    setToast("Material saved to this browser");
  }
  function resetCatalog() {
    setDb(catalog);
    persist("catalog", catalog);
    const grade = (m: Material, group: "superconductors" | "structures") =>
      catalog[group].find((a) => a.id === m.id);
    change({
      ...c,
      sc: grade(c.sc, "superconductors") ?? catalog.superconductors[0],
      support: grade(c.support, "structures") ?? catalog.structures[0],
      reinforcement:
        grade(c.reinforcement, "structures") ?? catalog.structures[0],
      poses: c.poses.map((p) => ({
        ...p,
        support: p.support ? grade(p.support, "structures") : null,
        reinforcement: p.reinforcement
          ? grade(p.reinforcement, "structures")
          : null,
      })),
    });
    setToast("Factory catalog restored");
  }
  const openDetails = () => setDetail({ c: calculated.c, r });
  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <button
            className="brand-btn"
            aria-label="Fluxlab workspace"
            onClick={() => setTab("Workspace")}
          >
            <Brand />
          </button>
          <span className="brand-divider" />
          <nav aria-label="Main navigation">
            {navs.map(({ id, icon: Icon }) => (
              <button
                key={id}
                className={tab === id ? "active" : ""}
                aria-current={tab === id ? "page" : undefined}
                onClick={() => setTab(id)}
              >
                <Icon size={16} />
                <span>{id}</span>
              </button>
            ))}
          </nav>
          <div className="header-right">
            <span className={"solver-status " + readyState}>
              <i />
              {readyState === "starting"
                ? "Initializing"
                : readyState === "offline"
                  ? "Solver offline"
                  : running
                    ? "Solver running"
                    : "Solver ready"}
            </span>
            <span className="header-divider" />
            <button onClick={() => setDoc(true)}>
              <BookOpen size={16} />
              <span>Docs</span>
            </button>
          </div>
        </div>
      </header>
      <main onDragOver={e=>{if(e.dataTransfer.types.includes("Files"))e.preventDefault();}} onDrop={e=>{
        if(e.dataTransfer.files.length){e.preventDefault();void importJson(e.dataTransfer.files[0]);}
      }}>
        {tab === "Workspace" ? (
          <>
            <div className="page-heading">
              <div>
                <div className="title-line">
                  <h1>Configuration optimizer</h1>
                </div>
                <p>Superconducting magnetic energy storage workbench</p>
              </div>
              <div className="page-actions">
                <input hidden type="file" accept=".json,application/json" ref={fileInput} onChange={e=>{
                  const file=e.currentTarget.files?.[0]; e.currentTarget.value="";if(file)void importJson(file);
                }}/>
                <button className="btn secondary" onClick={()=>fileInput.current?.click()}><FileJson size={15}/>Import Config / Study JSON</button>
                {hosted && <button className="btn secondary" onClick={()=>void importJson("workspace")}>Load MCP design</button>}
                <div className="popover-anchor" ref={exportBox}>
                  <button
                    className="btn secondary"
                    aria-expanded={menu}
                    onClick={() => setMenu(!menu)}
                  >
                    <Download size={16} />
                    Export
                    <ChevronDown size={13} />
                  </button>
                  {menu && (
                    <div className="popover export-menu">
                      <h4>Export study</h4>
                      {[
                        ["inputs", "Study inputs · JSON"],
                        ["json", "Full results · JSON"],
                        ["current", "Current quantities · CSV"],
                        ["csv", "Ranked candidates · CSV"],
                        ["pareto", "Pareto frontier · CSV"],
                      ].map(([k, n]) => (
                        <button key={k} onClick={() => output(k)}>
                          {k === "inputs" || k === "json" ? (
                            <FileJson size={15} />
                          ) : (
                            <Table2 size={15} />
                          )}{" "}
                          {n}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
                <div className="run-group">
                  {running ? (
                    <button
                      className="btn primary"
                      disabled={stopping}
                      onClick={() => {
                        stop(true);
                        abort.current?.abort();
                      }}
                    >
                      <Square size={14} />
                      {stopping ? "Stopping…" : "Cancel search"}
                    </button>
                  ) : (
                    <button
                      className="btn primary"
                      disabled={
                        busy ||
                        (!!error &&
                          !(
                            c.family === "freeform" &&
                            ["ga", "map_elites", "nsga2", "tournament","cmaes"].includes(
                              search.algorithm,
                            ) &&
                            error.includes("intersect")
                          )) ||
                        readyState !== "online"
                      }
                      onClick={run}
                    >
                      <Play size={14} fill="currentColor" />
                      Run optimization
                    </button>
                  )}
                  <button
                    className="run-settings"
                    aria-label="Configure optimization"
                    title="Configure optimization"
                    onClick={() => setEditing("search")}
                    disabled={running}
                  >
                    <ChevronDown size={15} />
                  </button>
                </div>
              </div>
            </div>
            {error && (
              <div className="alert">
                <Info size={16} />
                <span>
                  <b>Input error.</b> {error}. The viewport shows the last
                  successful evaluation.
                </span>
                <button
                  onClick={() => {
                    setConfig(initial.report.search.config);
                    setLabel("Reference configuration");
                  }}
                >
                  Restore reference
                </button>
              </div>
            )}
            {running && (
              <div className="run-progress">
                <LoaderCircle className="spin" size={15} />
                <span>Searching configurations</span>
                <progress
                  value={progress.at(-1)?.evaluated ?? 0}
                  max={progress.at(-1)?.total ?? 1}
                />
                <strong>
                  {progress.at(-1)?.evaluated ?? 0} / {progress.at(-1)?.total}
                </strong>
              </div>
            )}
            {readyState === "offline" && (
              <div className="alert">
                <Info size={16} />
                The numerical engine could not start. Reload the application to
                retry.
              </div>
            )}
            <div className="stats">
              <Stat
                title="Stored energy"
                value={error ? "—" : num(r.energy_kwh, 3)}
                unit="kWh"
                note={sci(r.energy_j / 1000) + " kJ magnetic energy"}
                color="blue"
                icon={<Zap />}
                click={openDetails}
              />
              <Stat
                title="Gravimetric density"
                value={error ? "—" : num(r.wh_kg, 3)}
                unit="Wh/kg"
                note="Magnet-only objective"
                color="purple"
                icon={<Gauge />}
                click={openDetails}
              />
              <Stat
                title="Peak magnetic field"
                value={error ? "—" : num(r.peak_t, 2)}
                unit="T"
                note="Maximum sampled winding field"
                color="teal"
                icon={<Magnet />}
                click={openDetails}
              />
              <Stat
                title="Total magnet mass"
                value={error ? "—" : num(r.mass_kg, 1)}
                unit="kg"
                note="Conductor, structure & insulation"
                color="orange"
                icon={<Weight />}
                click={openDetails}
              />
            </div>
            <div className="workspace-grid">
              <Viewer
                config={calculated.c}
                result={r}
                map={calculated.map}
                busy={busy}
              />
              <fieldset className="panel-fieldset" disabled={running}>
                <Controls
                  c={c}
                  db={db}
                  result={
                    !error && calculated.c === c
                      ? r
                      : !error &&
                          JSON.stringify(calculated.c) === JSON.stringify(c)
                        ? r
                        : null
                  }
                  change={change}
                  openLibrary={() => setTab("Material library")}
                  advanced={() => setEditing("advanced")}
                />
              </fieldset>
            </div>
            <div className="context-strip">
              <span className="model-label">
                <span className="model-dot" />
                {studyLabel}
              </span>
              <span className="context-sep">/</span>
              <span>{familyNames[calculated.c.family]}</span>
              <span className="context-sep">/</span>
              <span>
                {r.packs.length} {r.packs.length === 1 ? "coil" : "coils"}
              </span>
              <div className="context-right">
                <span className="model-tag">Magnet-only</span>
                <Status
                  kind={
                    busy ? "neutral" : !error && r.feasible ? "good" : "warn"
                  }
                >
                  {busy
                    ? "Evaluating"
                    : error
                      ? "Input error"
                      : r.feasible
                        ? "Feasible"
                        : "Infeasible"}
                </Status>
              </div>
            </div>
            {!error && !r.feasible && (
              <div className="alert">
                <Info size={16} />
                <span>{r.violations.join(" · ")}</span>
              </div>
            )}
            <div className="workspace-grid analytics">
              <History
                report={report}
                live={progress}
                example={initialRun}
                settings={() => setEditing("search")}
              />
              <Margins r={r} c={calculated.c} details={openDetails} />
            </div>
            <Comparison
              r={report}
              example={initialRun}
              inspect={(v) => setDetail({ c: v.config, r: v.result })}
              apply={apply}
            />
          </>
        ) : tab === "Material library" ? (
          <Library db={db} save={saveMat} reset={resetCatalog} />
        ) : (
          <Validation />
        )}
      </main>
      <footer>
        <div>
          <span className="footer-brand">Fluxlab</span>
          <span className="footer-dot">·</span>SMES workbench
        </div>
        <span>
          {engine}
          <i />
          Theoretical model
        </span>
      </footer>
      {editing === "advanced" && (
        <Advanced c={c} change={change} close={() => setEditing("")} />
      )}
      {editing === "search" && (
        <SearchSettings
          search={search}
          db={db}
          change={(v) => {
            setSettings(v);setConfig(v.config);
            setToast("Search settings saved");
          }}
          close={() => setEditing("")}
        />
      )}
      {detail && (
        <MetricDetails
          c={detail.c}
          r={detail.r}
          close={() => setDetail(null)}
        />
      )}
      {doc && <Documentation db={db} close={() => setDoc(false)} />}
      {toast && (
        <div className="toast" role="status">
          <CircleCheck size={16} />
          {toast}
          <button
            aria-label="Dismiss notification"
            onClick={() => setToast("")}
          >
            <X size={13} />
          </button>
        </div>
      )}
    </>
  );
}
const container = document.getElementById("root")!;
const root = createRoot(container);
root.render(
  <div className="boot">
    <Brand />
    <p>Loading scientific workbench…</p>
  </div>,
);
fetch("/example.json")
  .then((r) => {
    if (!r.ok) throw Error("Reference study unavailable");
    return r.json();
  })
  .then((initial) => root.render(<App initial={initial} />))
  .catch((e) =>
    root.render(
      <div className="boot">
        <Brand />
        <p>{e.message}</p>
        <button onClick={() => location.reload()}>Reload workbench</button>
      </div>,
    ),
  );

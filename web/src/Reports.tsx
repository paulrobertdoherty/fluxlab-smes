import {
  Activity,
  ChartNoAxesCombined,
  ChevronDown,
  ChevronRight,
  Download,
  FlaskConical,
  GitCompareArrows,
  Info,
  Settings2,
  ShieldCheck,
} from "lucide-react";
import { useEffect, useState } from "react";
import {
  num,
  sci,
  type Candidate,
  type Config,
  type Metrics,
  type Progress,
  type Report,
} from "./types";
import { evaluateConfig } from "./engine";
import { Explorer } from "./Explorer";
import { Modal, Row, Segments, Status } from "./ui";
function Bottlenecks({r,compact=false}:{r:Metrics;compact?:boolean}) {
  const d=r.diagnostics;
  if(!d)return null;
  const label=(s:string)=>s.replaceAll("_"," ");
  return <div className="discovery-details">
    <h3>Virial loss waterfall</h3>
    {!compact && <p>{label(r.model??"")} · {r.coupling} reinforcement</p>}
    {d.waterfall.map(s=><Row key={s.name} label={label(s.name)}>{num(s.wh_kg,3)} Wh/kg</Row>)}
    <h3>Active bottlenecks</h3>
    {d.active_constraints.slice(0,compact?2:undefined).map(s=><Row key={s.name} label={label(s.name)}>{num(100*s.headroom,2)}% headroom</Row>)}
  </div>
}
export function MetricDetails({
  r,
  c,
  close,
}: {
  r: Metrics;
  c: Config;
  close: () => void;
}) {
  return (
    <Modal title="Calculated quantities" close={close} wide>
      <div className="details-intro">
        <Status kind={r.feasible ? "good" : "warn"}>
          {r.feasible ? "Feasible under model" : "Constraints exceeded"}
        </Status>
        <span>Winding mesh · {r.mesh_cells} cells</span>
      </div>
      {r.violations.map((x) => (
        <p className="error-message" key={x}>
          {x}
        </p>
      ))}
      <Bottlenecks r={r}/>
      <div className="detail-columns">
        <div>
          <h3>Magnetic energy</h3>
          {[
            ["Stored energy", sci(r.energy_j) + " J"],
            ["Storage capacity", num(r.energy_kwh, 6) + " kWh"],
            ["Magnet energy density", num(r.wh_kg, 5) + " Wh/kg"],
            ["Envelope energy density", num(r.kwh_m3, 4) + " kWh/m³"],
            [
              "Energy per structural mass",
              num(r.structural_wh_kg, 4) + " Wh/kg",
            ],
            ["Sampled peak winding field", num(r.peak_t, 3) + " T"],
            [
              "Stray field at " + c.limits.probe_radius + " m",
              num(r.stray_mt, 4) + " mT",
            ],
          ].map(([l, v]) => (
            <Row label={l} key={l}>
              {v}
            </Row>
          ))}
        </div>
        <div>
          <h3>Modeled mass</h3>
          {Object.entries({
            conductor: "Conductor composite",
            winding_matrix: "Insulation and impregnation",
            reinforcement: "Tension reinforcement",
            supports: "Former and axial support",
            auxiliary: "Additional modeled mass",
          }).map(([k, l]) => (
            <Row key={k} label={l}>
              {num(r.mass[k], 3)} kg
            </Row>
          ))}
          <Row label="Total modeled mass">{num(r.mass_kg, 3)} kg</Row>
          <Row label="Envelope Ø × height">
            {num(r.diameter, 3)} × {num(r.height, 3)} m
          </Row>
        </div>
        <div>
          <h3>Operating limits</h3>
          <Row label="Peak tensile stress">
            {r.mechanical_supported
              ? num(r.tensile_pa / 1e6, 3) + " MPa"
              : "Unverified"}
          </Row>
          <Row label="Peak compressive stress">
            {r.mechanical_supported
              ? num(r.compressive_pa / 1e6, 3) + " MPa"
              : "Unverified"}
          </Row>
          <Row label="Peak conductor strain">
            {r.mechanical_supported
              ? num(r.strain * 100, 5) + "%"
              : "Unverified"}
          </Row>
          <Row label="Critical-current margin">
            {!r.mechanical_supported
              ? "Unverified"
              : r.violations.includes(
                    "Operating point outside the critical surface",
                  )
                ? "Outside critical surface"
                : num(r.current_margin * 100, 2) + "%"}
          </Row>
        </div>
        <div>
          <h3>Consistency checks</h3>
          <Row label="Field-integrated energy">
            {r.field_energy_j === null
              ? "Unavailable for this pose"
              : sci(r.field_energy_j) + " J"}
          </Row>
          <Row label="Field-energy residual">
            {r.field_residual === null
              ? "—"
              : num(r.field_residual * 100, 2) + "%"}
          </Row>
          <Row label="Equilibrium stress integral">
            {r.mechanical_supported ? sci(r.virial_j) + " J" : "Unverified"}
          </Row>
          <Row label="Virial residual">
            {r.mechanical_supported
              ? num(r.virial_residual * 100, 2) + "%"
              : "Unverified"}
          </Row>
          <Row label="Homogeneous K">
            {r.k === null ? "Mixed or anisotropic" : num(r.k, 5)}
          </Row>
          <Row label="Tensile virial">{sci(r.tension_virial_j)} J</Row>
          <Row label="Compressive virial">{sci(r.compression_virial_j)} J</Row>
          <Row label="Crushing ratio">{sci(r.crushing_ratio)}</Row>
          <Row label="Force imbalance index">{sci(r.force_balance_index)}</Row>
          {c.family === "helical" && (
            <Row label="Integrated major-radius force">
              {sci(r.major_radial_force_n)} N
            </Row>
          )}
          <Row label="Weighted structural index">{num(r.virial_index, 5)}</Row>
        </div>
      </div>
      <h3 className="form-heading">Inductance matrix (H)</h3>
      <div className="table-scroll">
        <table className="data-table numeric">
          <thead>
            <tr>
              <th>Coil</th>
              {r.packs.map((_, i) => (
                <th key={i}>{i + 1}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {r.matrix.map((row, i) => (
              <tr key={i}>
                <th>{i + 1}</th>
                {row.map((v, j) => (
                  <td key={j}>{sci(v)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3 className="form-heading">Integrated coil loads (kN)</h3>
      <div className="table-scroll">
        <table className="data-table numeric">
          <thead>
            <tr>
              {[
                "Coil",
                "Outward",
                "Inward",
                "Net axial",
                "Azimuthal",
                "Section tension",
                "Section compression",
                "Imbalance",
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {r.loads.map((l, i) => (
              <tr key={i}>
                <td>{i + 1}</td>
                {[
                  l.outward_n,
                  l.inward_n,
                  l.axial_n,
                  l.circumferential_n,
                  l.axial_tension_n,
                  l.axial_compression_n,
                ].map((v, j) => (
                  <td key={j}>{num(v / 1000, 3)}</td>
                ))}
                <td>{num(l.force_balance_index, 3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="note">
        The complete-system energy density requires refrigeration, shielding,
        power electronics and quench-protection mass. Engineering stresses and
        strains are section estimates. This tool supports theoretical studies.
      </div>
    </Modal>
  );
}
export function History({
  report,
  live,
  example,
  settings,
}: {
  report: Report;
  live: Progress[] | null;
  example: boolean;
  settings: () => void;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const h = live ?? report.history;
  const values = h.filter((x) => x.best !== null);
  const best = values.at(-1)?.best ?? 0,
    top = Math.max(best * 1.14, 0.0001),
    total = h.at(-1)?.total ?? report.search.budget;
  const graph = { x: 52, y: 10, w: 615, h: 103 },
    X = (i: number) => graph.x + ((i - 1) / Math.max(1, total - 1)) * graph.w,
    Y = (v: number) => graph.y + graph.h * (1 - v / top);
  let path = "";
  values.forEach((v, i) => {
    path +=
      (i === 0 ? "M" : "H") +
      X(v.evaluated) +
      (i === 0 ? " " : "V") +
      Y(v.best!);
  });
  const last = values.at(-1);
  const nearby =
    hover === null
      ? null
      : h.reduce(
          (a, v) =>
            !a || Math.abs(v.evaluated - hover) < Math.abs(a.evaluated - hover)
              ? v
              : a,
          null as Progress | null,
        );
  return (
    <section className="card history-card">
      <div className="panel-head">
        <h2>
          <ChartNoAxesCombined />
          Optimization history
        </h2>
        <button
          className="icon-btn"
          title="Optimization settings"
          aria-label="Optimization settings"
          onClick={settings}
        >
          <Settings2 size={16} />
        </button>
      </div>
      <div className="chart-meta">
        <span>
          <i className="line-swatch" />
          Best energy density <small>(Wh/kg)</small>
        </span>
        <span className="chart-run">
          {live ? "Active run" : example ? "Example run" : "Current run"} · Seed{" "}
          {report.search.seed}
        </span>
      </div>
      <svg
        className="history-plot"
        viewBox="0 0 696 147"
        role="img"
        aria-label={
          "Best discovered energy density by evaluation. " +
          (last ? num(best, 4) + " Wh/kg." : "No feasible candidates yet.")
        }
        onMouseLeave={() => setHover(null)}
        onMouseMove={(e) => {
          const b = e.currentTarget.getBoundingClientRect();
          setHover(
            Math.round(
              1 +
                ((((e.clientX - b.left) / b.width) * 696 - graph.x) / graph.w) *
                  (total - 1),
            ),
          );
        }}
      >
        <defs>
          <linearGradient id="chartFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#7399ff" stopOpacity=".18" />
            <stop offset="100%" stopColor="#7399ff" stopOpacity=".015" />
          </linearGradient>
        </defs>
        {[0, 0.3333, 0.6667, 1].map((f, i) => (
          <g key={i}>
            <line
              x1={graph.x}
              x2={graph.x + graph.w}
              y1={Y(top * f)}
              y2={Y(top * f)}
              stroke="#e5e9ef"
              strokeDasharray="3 4"
            />
            <text x="42" y={Y(top * f) + 3} textAnchor="end">
              {num(top * f, 2)}
            </text>
          </g>
        ))}
        {[0, 0.25, 0.5, 0.75, 1].map((f, i) => (
          <text key={i} x={graph.x + graph.w * f} y="132" textAnchor="middle">
            {Math.round(1 + (total - 1) * f)}
          </text>
        ))}
        {last && (
          <>
            <path
              d={path + "V" + Y(0) + "H" + X(values[0].evaluated) + "Z"}
              fill="url(#chartFill)"
            />
            <path
              d={path}
              stroke="#4674e7"
              strokeWidth="2.6"
              fill="none"
              strokeLinejoin="round"
            />
            <circle
              cx={X(last.evaluated)}
              cy={Y(last.best!)}
              r={4}
              fill="#4275ee"
              stroke="#fff"
              strokeWidth={2}
            />
          </>
        )}
        {nearby && nearby.best !== null && (
          <g>
            <line
              x1={X(nearby.evaluated)}
              x2={X(nearby.evaluated)}
              y1="8"
              y2={Y(0)}
              stroke="#828f9f"
              strokeDasharray="3 3"
            />
            <rect
              x={Math.min(595, Math.max(50, X(nearby.evaluated) - 38))}
              y="0"
              rx="4"
              width="90"
              height="19"
              fill="#26354b"
            />
            <text
              x={Math.min(640, Math.max(95, X(nearby.evaluated) + 7))}
              y="13"
              style={{ fill: "white" }}
              textAnchor="middle"
            >
              {num(nearby.best, 4)} Wh/kg
            </text>
          </g>
        )}
      </svg>
      <div className="chart-footer">
        <span>
          Candidate evaluations · {h.at(-1)?.feasible ?? 0} feasible ·{" "}
          {h.at(-1)?.coverage ?? 0}/64 niches
          {h.at(-1)?.best_fitness != null
            ? " · Fitness " + sci(h.at(-1)!.best_fitness!)
            : ""}
        </span>
        <span className="mono">
          {h.at(-1)?.evaluated ?? 0} / {total}
        </span>
      </div>
    </section>
  );
}
export function Margins({
  r,
  c,
  details,
}: {
  r: Metrics;
  c: Config;
  details: () => void;
}) {
  const ratios = [
    ["Critical current", 1 - r.current_margin],
    ["Allowable stress", Math.max(...r.loads.map((l) => l.utilization))],
    ["Compression", Math.max(...r.loads.map((l) => l.compression_utilization))],
    ["Buckling", Math.max(...r.loads.map((l) => l.buckling_utilization))],
    ["Conductor strain", r.strain / c.sc.strainLimit],
  ] as const;
  return (
    <section className="card margins-card">
      <div className="panel-head">
        <h2>
          <ShieldCheck />
          Operating limits
        </h2>
        <button
          className="icon-btn"
          aria-label="Inspect all calculated quantities"
          title="Inspect calculated quantities"
          onClick={details}
        >
          <Info size={15} />
        </button>
      </div>
      <div className="margin-body">
        {!r.mechanical_supported ? (
          <p className="muted">
            Three-dimensional mechanical verification is required for operating
            margins.
          </p>
        ) : (
          ratios.map(([label, value]) => (
            <div className="margin-row" key={label}>
              <div>
                <span>{label}</span>
                <strong>
                  {num(value * 100, 1)}% <small>used</small>
                </strong>
              </div>
              <div className="track">
                <i
                  style={{
                    width: Math.min(100, Math.max(0, value * 100)) + "%",
                    background: value > 1 ? "#ce794c" : undefined,
                  }}
                />
              </div>
            </div>
          ))
        )}
      </div>
      <details className="margin-body"><summary>Virial losses and active bottlenecks</summary><Bottlenecks r={r} compact/></details>
      <p className="margin-caption">
        Crushing ratio {num(r.crushing_ratio, 3)} · Force imbalance{" "}
        {num(r.force_balance_index, 3)}
      </p>
      <button className="card-footer-btn" onClick={details}>
        <Activity size={15} />
        Calculated quantities
        <ChevronRight size={14} />
      </button>
    </section>
  );
}
export function Comparison({
  r,
  example,
  inspect,
  apply,
}: {
  r: Report;
  example: boolean;
  inspect: (c: Candidate) => void;
  apply: (c: Pick<Candidate, "config" | "id">) => void;
}) {
  const [tab, setTab] = useState<"ranked" | "pareto" | "rejected" | "archive">(
    "ranked",
  );
  const [limit, setLimit] = useState(8);
  const [error, setError] = useState("");
  const rows =
    tab === "ranked"
      ? r.candidates.map((c) => ({ id: c.id, ...c.result }))
      : r.frontier;
  return (
    <section className="card results-card">
      <div className="panel-head">
        <h2>
          <GitCompareArrows />
          Candidate comparison
        </h2>
        <Segments
          value={tab}
          label="Candidate collection"
          change={setTab}
          items={[
            { id: "ranked", label: "Ranked" },
            { id: "pareto", label: "Pareto frontier" },
            { id: "archive", label: "Architecture grid" },
            { id: "rejected", label: "Rejections" },
          ]}
        />
      </div>
      <div className="run-summary">
        <Status kind={r.cancelled ? "warn" : "good"}>
          {r.cancelled ? "Cancelled" : "Completed"}
        </Status>
        <span>
          {example ? "Reference example" : "Search result"} · {r.feasible}{" "}
          feasible of {r.evaluated} evaluated ·{" "}
          {
            {
              de: "Differential evolution",
              grid: "Grid search",
              cmaes: "CMA-ES",
              tournament: "Cross-family tournament",
              ga: "Genetic algorithm",
              nsga2: "NSGA-II",
              map_elites: "MAP-Elites",
            }[r.search.algorithm]
          }
        </span>
      </div>
      {error && <p role="alert">{error}</p>}
      {(tab === "pareto" || tab === "archive") && (
        <Explorer report={r} grid={tab === "archive"} apply={apply} />
      )}
      {tab === "archive" ? null : tab === "rejected" ? (
        <div className="card-inset">
          {Object.keys(r.rejections).length ? (
            Object.entries(r.rejections).map(([message, count]) => (
              <Row label={message} key={message}>
                {count}
              </Row>
            ))
          ) : (
            <p>All evaluated designs satisfied the modeled constraints.</p>
          )}
        </div>
      ) : (
        <>
          <div className="table-scroll">
            <table className="data-table candidate-table">
              <thead>
                <tr>
                  {[
                    "Candidate",
                    "Energy density",
                    "Capacity",
                    "Mass",
                    "Stray field",
                    "Configuration",
                  ].map((x) => (
                    <th key={x}>{x}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.slice(0, limit).map((v, i) => (
                  <tr key={v.id}>
                    <td>
                      <span className="candidate-id">
                        C–{String(v.id + 1).padStart(3, "0")}
                      </span>
                      {tab === "ranked" && i === 0 && (
                        <span className="best-tag">Best found</span>
                      )}
                    </td>
                    <td className="mono">
                      {num(v.wh_kg, 4)} <small>Wh/kg</small>
                    </td>
                    <td className="mono">
                      {num(v.energy_kwh, 4)} <small>kWh</small>
                    </td>
                    <td className="mono">
                      {num(v.mass_kg, 1)} <small>kg</small>
                    </td>
                    <td className="mono">
                      {num(v.stray_mt, 3)} <small>mT</small>
                    </td>
                    <td>
                      {tab === "ranked" ? (
                        <div className="table-actions">
                          <button onClick={() => inspect(r.candidates[i])}>
                            Inspect
                          </button>
                          <button onClick={() => apply(r.candidates[i])}>
                            Load
                          </button>
                        </div>
                      ) : (
                        <div className="table-actions">
                          <button
                            onClick={async () => {
                              const p = r.frontier[i];
                              try {
                                setError("");
                                inspect({
                                  ...p,
                                  result: await evaluateConfig(p.config),
                                });
                              } catch (e) {
                                setError(String(e));
                              }
                            }}
                          >
                            Inspect
                          </button>
                          <button onClick={() => apply(r.frontier[i])}>
                            Load
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!rows.length && (
            <p className="empty">
              No feasible configurations were discovered. Review the rejected
              constraints or adjust the search bounds.
            </p>
          )}
          {rows.length > limit && (
            <button
              className="card-footer-btn"
              onClick={() => setLimit(limit + 12)}
            >
              Show more candidates
              <ChevronDown size={14} />
            </button>
          )}
        </>
      )}
    </section>
  );
}
type Benchmark = {
  title: string;
  group: string;
  unit: string;
  measured: number;
  expected: number;
  tolerance: number;
  passed: boolean;
  detail: string;
};
export function Validation() {
  const [rows, setRows] = useState<Benchmark[]>([]),
    [detail, setDetail] = useState<Benchmark | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    fetch("/validation.json")
      .then((r) => {
        if (!r.ok) throw Error("Could not load fixtures");
        return r.json();
      })
      .then(setRows)
      .catch((e) => setError(String(e)));
  }, []);
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>Numerical validation</h1>
          <p>
            Analytical solutions, whole-space energy checks and published coil
            benchmarks.
          </p>
        </div>
        {rows.length > 0 && (
          <Status kind={rows.every((r) => r.passed) ? "good" : "warn"}>
            {rows.filter((r) => r.passed).length} of {rows.length} checks passed
          </Status>
        )}
      </div>
      <section className="card">
        <div className="panel-head">
          <h2>
            <FlaskConical />
            Reference suite
          </h2>
          <a className="btn secondary compact" download href="/validation.json">
            <Download size={14} />
            Export fixtures
          </a>
        </div>
        <div className="table-scroll">
          <table className="data-table validation">
            <thead>
              <tr>
                {[
                  "Benchmark",
                  "Numerical result",
                  "Reference",
                  "Tolerance (absolute)",
                  "Status",
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((v) => (
                <tr key={v.title}>
                  <td>
                    <button
                      className="benchmark-name"
                      onClick={() => setDetail(v)}
                    >
                      {v.title}
                      <ChevronRight size={14} />
                    </button>
                    <small className="block-text">{v.group}</small>
                  </td>
                  <td className="mono">
                    {sci(v.measured)} {v.unit}
                  </td>
                  <td className="mono">
                    {sci(v.expected)} {v.unit}
                  </td>
                  <td className="mono">± {sci(v.tolerance)}</td>
                  <td>
                    <Status kind={v.passed ? "good" : "warn"}>
                      {v.passed ? "Passed" : "Failed"}
                    </Status>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {error && <p className="error-message">{error}</p>}
      </section>
      <div className="note">
        <Info size={16} />
        These fixtures were evaluated by the release Rust build. Numerical
        agreement checks the stated model. Device-level qualification and
        complete-system performance require independent measurements.
      </div>
      {detail && (
        <Modal title={detail.title} close={() => setDetail(null)}>
          <p>{detail.detail}</p>
          <Row label="Calculated">
            {sci(detail.measured)} {detail.unit}
          </Row>
          <Row label="Reference">
            {sci(detail.expected)} {detail.unit}
          </Row>
          <Row label="Absolute tolerance">
            {sci(detail.tolerance)} {detail.unit}
          </Row>
        </Modal>
      )}
    </>
  );
}

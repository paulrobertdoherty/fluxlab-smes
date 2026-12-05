import {
  ChevronRight,
  Database as Db,
  ExternalLink,
  Layers,
  Magnet,
  Save,
  Search,
} from "lucide-react";
import { useState } from "react";
import type { Database, Material } from "./types";
import { Modal, NumberField, Segments } from "./ui";
const props: Record<string, [string, string, number]> = {
  density: ["Density", "kg/m³", 1],
  tensile: ["Tensile strength", "MPa", 1e-6],
  compressive: ["Compressive strength", "MPa", 1e-6],
  young: ["Young’s modulus", "GPa", 1e-9],
  transverseYoung: ["Transverse modulus", "GPa", 1e-9],
  transverseTensile: ["Transverse tensile strength", "MPa", 1e-6],
  transverseCompressive: ["Transverse compressive strength", "MPa", 1e-6],
  shear: ["Shear strength", "MPa", 1e-6],
  poisson: ["Poisson ratio", "", 1],
  strainLimit: ["Allowable strain", "%", 100],
  alpha: ["Thermal expansion", "µm/m·K", 1e6],
  temperature: ["Operating temperature", "K", 1],
  referenceTemperature: ["Reference temperature", "K", 1],
  tc: ["Critical temperature", "K", 1],
  bc2: ["Upper critical field at 0 K", "T", 1],
  je0: ["Reference engineering Jc", "A/mm²", 1e-6],
  b0: ["Field scale", "T", 1],
  anisotropy: ["Field anisotropy", "", 1],
};
export default function Library({
  db,
  save,
  reset,
}: {
  db: Database;
  save: (m: Material, group: "superconductors" | "structures") => void;
  reset: () => void;
}) {
  const [group, setGroup] = useState<"superconductors" | "structures">(
      "superconductors",
    ),
    [query, setQuery] = useState(""),
    [selected, setSelected] = useState("nbti"),
    [edit, setEdit] = useState<Material | null>(null),
    [curve, setCurve] = useState(""),
    [error, setError] = useState("");
  const [creating, setCreating] = useState(false),
    [confirmReset, showReset] = useState(false);
  const candidates = db[group].filter((m) =>
      m.name.toLowerCase().includes(query.toLowerCase()),
    ),
    mat = db[group].find((m) => m.id === selected) ?? db[group][0];
  const visible = Object.keys(props).filter(
    (k) =>
      k in mat &&
      mat[k] !== null &&
      typeof mat[k] === "number" &&
      (group === "superconductors" ||
        ![
          "temperature",
          "referenceTemperature",
          "tc",
          "bc2",
          "je0",
          "b0",
          "anisotropy",
        ].includes(k)),
  );
  const sourceIds = Array.from(
    new Set(
      visible.map((k) => mat.provenance[k]).filter((id) => db.sources[id]),
    ),
  );
  const changeGroup = (g: typeof group) => {
    setGroup(g);
    setSelected(db[g][0].id);
    setQuery("");
  };
  function commit() {
    if (!edit) return;
    try {
      const draft = { ...edit };
      if (curve.trim()) {
        const data = JSON.parse(curve);
        const grids = [data.temperatures, data.fields, data.angles];
        if (
          !grids.every(
            (a) =>
              Array.isArray(a) &&
              a.length >= 2 &&
              a.length <= 128 &&
              a.every(
                (v: number, i: number) =>
                  Number.isFinite(v) && (i === 0 || a[i - 1] < v),
              ),
          ) ||
          !Array.isArray(data.factors) ||
          data.factors.length !== grids.reduce((n, ar) => n * ar.length, 1) ||
          !data.factors.every((v: number) => Number.isFinite(v) && v >= 0)
        )
          throw new Error("Curve dimensions or samples are invalid.");
        draft.curve = data;
      } else draft.curve = null;
      if (
        draft.temperature !== undefined &&
        group === "superconductors" &&
        (Number(draft.tc) <= Number(draft.referenceTemperature) ||
          Number(draft.temperature) <= 0)
      )
        throw new Error(
          "Reference temperature must be below Tc and operating temperature must be positive.",
        );
      if (
        creating &&
        (!/^[a-z0-9][a-z0-9_-]{0,63}$/.test(draft.id) ||
          [...db.structures, ...db.superconductors].some(
            (m) => m.id === draft.id,
          ))
      )
        throw new Error(
          "Choose a unique lowercase ID using letters, digits, underscores or hyphens.",
        );
      save(draft, group);
      setSelected(draft.id);
      setQuery("");
      setEdit(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>Material library</h1>
          <p>
            Editable conductor and structural properties with measurement
            provenance.
          </p>
        </div>
      </div>
      <div className="library-layout">
        <aside className="card library-rail">
          <div className="panel-head">
            <h2>
              <Db />
              Material catalog
            </h2>
          </div>
          <div className="rail-body">
            <Segments
              value={group}
              label="Material group"
              items={[
                { id: "superconductors", label: "Conductors" },
                { id: "structures", label: "Structures" },
              ]}
              change={changeGroup}
            />
            <div className="search-box">
              <Search size={15} />
              <input
                aria-label="Search materials"
                placeholder="Search materials"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>
            <div className="material-links">
              {candidates.map((m) => (
                <button
                  key={m.id}
                  className={m.id === selected ? "selected" : ""}
                  onClick={() => setSelected(m.id)}
                >
                  <span
                    className={
                      "material-swatch " +
                      (group === "structures" ? "structure" : "")
                    }
                  />
                  {m.name}
                  <ChevronRight size={14} />
                </button>
              ))}
              {!candidates.length && (
                <p className="muted">No matching materials.</p>
              )}
            </div>
          </div>
        </aside>
        <section className="card material-detail">
          <div className="panel-head">
            <h2>
              {group === "superconductors" ? <Magnet /> : <Layers />}
              {mat.name}
            </h2>
            <div className="builder-tools">
              <button
                className="btn secondary compact"
                onClick={() => {
                  let n = 1;
                  while (
                    [...db.structures, ...db.superconductors].some(
                      (m) => m.id === "custom-" + n,
                    )
                  )
                    n++;
                  setEdit({
                    ...structuredClone(mat),
                    id: "custom-" + n,
                    name: mat.name + " (custom)",
                    source: "hypothetical",
                    note: "Hypothetical grade derived from " + mat.name,
                    provenance: Object.fromEntries(
                      Object.keys(mat.provenance).map((k) => [
                        k,
                        "hypothetical",
                      ]),
                    ),
                  });
                  setCreating(true);
                  setCurve(mat.curve ? JSON.stringify(mat.curve) : "");
                  setError("");
                }}
              >
                Create custom material
              </button>
              <button
                className="btn secondary compact"
                onClick={() => showReset(true)}
              >
                Reset catalog
              </button>
              <button
                className="btn secondary compact"
                onClick={() => {
                  setCreating(false);
                  setEdit(structuredClone(mat));
                  setCurve(mat.curve ? JSON.stringify(mat.curve, null, 2) : "");
                  setError("");
                }}
              >
                Edit properties
              </button>
            </div>
          </div>
          <div className="material-intro">
            <span className="eyebrow">
              {group === "superconductors"
                ? "SUPERCONDUCTOR"
                : "STRUCTURAL MATERIAL"}
            </span>
            <p>{mat.note}</p>
          </div>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Property</th>
                  <th>Value</th>
                  <th>Basis</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((k) => {
                  const [label, u, m] = props[k],
                    id = mat.provenance[k];
                  return (
                    <tr key={k}>
                      <td>{label}</td>
                      <td className="mono">
                        {Number(
                          (Number(mat[k]) * m).toPrecision(6),
                        ).toLocaleString("en-US", {
                          maximumFractionDigits: 8,
                        })}{" "}
                        <span className="subtle">{u}</span>
                      </td>
                      <td>
                        <span
                          className={
                            "provenance " + (db.sources[id] ? "sourced" : id)
                          }
                        >
                          {db.sources[id]
                            ? "Sourced"
                            : id === "hypothetical"
                              ? "Hypothetical"
                              : id === "edited"
                                ? "User edited"
                                : "Assumption"}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {mat.curve && (
            <div className="card-inset">
              <h3>Angular critical-current surface</h3>
              <p>
                {mat.curve.factors.length}{" "}
                {db.sources[mat.provenance.curve]
                  ? "measured nodes"
                  : "tabulated nodes"}{" "}
                · {mat.curve.temperatures[0]}–{mat.curve.temperatures.at(-1)} K
                · {mat.curve.fields[0]}–{mat.curve.fields.at(-1)} T
              </p>
            </div>
          )}
          <div className="card-inset">
            <h3>Property references</h3>
            {sourceIds.length ? (
              sourceIds.map((id) => (
                <p key={id}>
                  <a href={db.sources[id].url} target="_blank" rel="noreferrer">
                    {db.sources[id].title} <ExternalLink size={12} />
                  </a>
                </p>
              ))
            ) : (
              <p>
                Custom values and engineering assumptions. See the reference
                notes for the model basis.
              </p>
            )}
          </div>
        </section>
      </div>
      {confirmReset && (
        <Modal title="Reset material catalog" close={() => showReset(false)}>
          <p>
            Restore the supplied grades and discard material edits in this
            browser? Active custom grades will use the first supplied grade in
            their category.
          </p>
          <div className="dialog-actions">
            <button className="btn secondary" onClick={() => showReset(false)}>
              Cancel
            </button>
            <button
              className="btn primary"
              onClick={() => {
                reset();
                showReset(false);
                setSelected("");
                setQuery("");
              }}
            >
              Restore catalog
            </button>
          </div>
        </Modal>
      )}
      {edit && (
        <Modal
          title={creating ? "Create custom material" : "Edit " + mat.name}
          close={() => setEdit(null)}
          wide
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              commit();
            }}
          >
            {creating && (
              <label className="field">
                Material ID
                <input
                  required
                  value={edit.id}
                  onChange={(e) => setEdit({ ...edit, id: e.target.value })}
                />
              </label>
            )}
            <label className="field">
              <span>Material name</span>
              <input
                required
                value={edit.name}
                onChange={(e) => setEdit({ ...edit, name: e.target.value })}
              />
            </label>
            <div className="form-grid three separated">
              {visible.map((k) => {
                const [label, unit, m] = props[k];
                return (
                  <NumberField
                    key={k}
                    label={label}
                    unit={unit}
                    min={
                      k === "poisson"
                        ? -0.9
                        : k === "alpha"
                          ? -1000
                          : k === "referenceTemperature"
                            ? 0
                            : 0.00000001
                    }
                    max={k === "poisson" ? 0.4999 : undefined}
                    value={Number(edit[k]) * m}
                    onChange={(v) => {
                      if (v !== Number(edit[k]) * m)
                        setEdit((prev) => ({
                          ...prev!,
                          [k]: v / m,
                          provenance: { ...prev!.provenance, [k]: "edited" },
                        }));
                    }}
                  />
                );
              })}
            </div>
            {group === "superconductors" && (
              <details className="curve-edit">
                <summary>Field, temperature and orientation curve</summary>
                <p className="muted">
                  Use temperatures (K), fields (T), angles (degrees) and a
                  flattened array of normalized factors. A blank curve selects
                  the analytical critical surface.
                </p>
                <textarea
                  aria-label="Critical current curve JSON"
                  value={curve}
                  onChange={(e) => {
                    setCurve(e.target.value);
                    setEdit({
                      ...edit,
                      provenance: { ...edit.provenance, curve: "edited" },
                    });
                  }}
                />
              </details>
            )}
            {error && <p className="error-message">{error}</p>}
            <div className="dialog-actions">
              <button
                type="button"
                className="btn secondary"
                onClick={() => setEdit(null)}
              >
                Cancel
              </button>
              <button className="btn primary" type="submit">
                <Save size={15} />
                Save material
              </button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}

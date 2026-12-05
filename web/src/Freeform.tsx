import { useState } from "react";
import {
  type Config,
  type Database,
  type Metrics,
  type Pose,
  connectionNames,
  emptyPose,
  num,
} from "./types";
import { Modal, NumberField, Select } from "./ui";

const dimensions = [
  ["radius", "Inner radius"],
  ["z", "Axial position"],
  ["build", "Winding build"],
  ["height", "Coil height"],
  ["turns", "Turns"],
  ["current", "Coil current"],
  ["band", "Band thickness"],
  ["former", "Former thickness"],
  ["prestress_mpa", "Band prestress"],
] as const;

export default function Freeform({
  c,
  db,
  result,
  change,
  close,
}: {
  c: Config;
  db: Database;
  result: Metrics | null;
  change: (c: Config) => void;
  close: () => void;
}) {
  const [selected, select] = useState(0);
  const index = Math.min(selected, c.poses.length - 1);
  const p = c.poses[index],
    update = (poses: Pose[], next = index) => {
      select(Math.max(0, Math.min(next, poses.length - 1)));
      change({ ...c, poses, count: poses.length });
    };
  const edit = (patch: Partial<Pose>) =>
    update(c.poses.map((v, i) => (i === index ? { ...v, ...patch } : v)));
  const count = (poses: Pose[], mirror = c.mirror_z) =>
    poses.length + (mirror ? poses.filter((q) => q.z > 1e-12).length : 0);
  const add = (copy: boolean, mirror = false) => {
    const q = copy ? structuredClone(p) : emptyPose();
    q.z = mirror
      ? -p.z
      : Math.max(...c.poses.map((v) => v.z + (v.height ?? c.height) / 2)) +
        (q.height ?? c.height) / 2 +
        Math.max(c.gap, 0.001);
    const poses = [...c.poses, q];
    if (count(poses) <= 16) update(poses, poses.length - 1);
  };
  const swap = (dir: number) => {
    const poses = c.poses.slice();
    [poses[index], poses[index + dir]] = [poses[index + dir], poses[index]];
    update(poses, index + dir);
  };
  const physical =
    index +
    (c.mirror_z
      ? c.poses.slice(0, index).filter((q) => q.z > 1e-12).length
      : 0);
  const load = result?.loads[physical],
    options = {
      "": "Use assembly grade",
      ...Object.fromEntries(db.structures.map((m) => [m.id, m.name])),
    };
  return (
    <Modal title="Freeform architecture" close={close} wide>
      <div className="form-grid">
        <Select
          label="Electrical connection"
          value={c.connection}
          options={connectionNames}
          onChange={(v) => change({ ...c, connection: v })}
        />
        <Select
          label="Editable coil"
          value={String(index)}
          options={Object.fromEntries(
            c.poses.map((_, i) => [i, "Coil " + (i + 1)]),
          )}
          onChange={(v) => select(+v)}
        />
      </div>
      <div className="builder-tools">
        {(
          [
            [
              "Add coil",
              () => add(false),
              count([...c.poses, { ...emptyPose(), z: 1 }]) > 16,
            ],
            [
              "Duplicate",
              () => add(true),
              count([...c.poses, { ...p, z: 1 }]) > 16,
            ],
            [
              "Mirror coil",
              () => add(true, true),
              Math.abs(p.z) < 1e-12 || c.mirror_z || count(c.poses) >= 16,
            ],
            ["Move up", () => swap(-1), index === 0],
            ["Move down", () => swap(1), index === c.poses.length - 1],
            [
              "Delete coil",
              () => update(c.poses.filter((_, i) => i !== index)),
              c.count === 1,
            ],
          ] as const
        ).map(([s, act, disabled]) => (
          <button
            className="btn secondary compact"
            disabled={disabled}
            key={s}
            onClick={act}
          >
            {s}
          </button>
        ))}
      </div>
      <div className="form-grid three">
        {dimensions
          .filter(([k]) => k !== "current" || c.connection === "independent")
          .map(([k, label]) => {
            const length = !["turns", "current", "prestress_mpa"].includes(k),
              scale = length ? 1000 : 1;
            return (
              <NumberField
                key={k}
                label={label}
                value={(p[k] ?? (k === "z" ? 0 : c[k])) * scale}
                unit={
                  length
                    ? "mm"
                    : k === "current"
                      ? "A"
                      : k === "prestress_mpa"
                        ? "MPa"
                        : ""
                }
                step={k === "turns" ? 1 : undefined}
                onChange={(v) => edit({ [k]: v / scale })}
              />
            );
          })}
        <Select
          label="Polarity"
          value={p.reverse ? "reverse" : "forward"}
          options={{ forward: "Forward", reverse: "Reverse" }}
          onChange={(v) => edit({ reverse: v === "reverse" })}
        />
        {(["reinforcement", "support"] as const).map((k) => (
          <Select
            key={k}
            label={k === "support" ? "Former grade" : "Band grade"}
            options={options}
            value={p[k]?.id ?? ""}
            onChange={(id) =>
              edit({ [k]: db.structures.find((m) => m.id === id) ?? null })
            }
          />
        ))}
      </div>
      <div className="builder-tools">
        <label>
          <input
            type="checkbox"
            checked={c.mirror_z}
            disabled={!c.mirror_z && count(c.poses, true) > 16}
            onChange={(e) => change({ ...c, mirror_z: e.target.checked })}
          />{" "}
          Mirror positive-z coils
        </label>
        <label>
          <input
            type="checkbox"
            checked={c.mirror_reverse}
            disabled={!c.mirror_z}
            onChange={(e) => change({ ...c, mirror_reverse: e.target.checked })}
          />{" "}
          Reverse mirrored current
        </label>
      </div>
      <h3 className="form-heading">Coil {index + 1} loads</h3>
      {load ? (
        <div className="load-bars">
          {[
            ["Outward", load.outward_n],
            ["Inward", load.inward_n],
            ["Axial compression", load.axial_compression_n],
          ].map(([l, v]) => (
            <label key={l}>
              {l}
              <meter
                min={0}
                max={Math.max(
                  load.outward_n,
                  load.inward_n,
                  load.axial_compression_n,
                  1,
                )}
                value={Number(v)}
              />
              {num(Number(v), 1)} N
            </label>
          ))}
        </div>
      ) : (
        <p className="muted">Waiting for a valid evaluation of these inputs.</p>
      )}
      <div className="dialog-actions">
        <button className="btn primary" onClick={close}>
          Done
        </button>
      </div>
    </Modal>
  );
}

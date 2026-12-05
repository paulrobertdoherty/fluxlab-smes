import { Download, ExternalLink } from "lucide-react";
import { useEffect, useState } from "react";
import type { Database } from "./types";
import { Modal, Segments } from "./ui";
export default function Documentation({
  db,
  close,
}: {
  db: Database;
  close: () => void;
}) {
  const [tab, setTab] = useState<"model" | "search" | "sources">("model");
  const [hasRelease, setRelease] = useState(
    location.hostname.endsWith(".chatgpt.site"),
  );
  useEffect(() => {
    if (location.hostname.endsWith(".chatgpt.site")) return;
    let active = true;
    fetch("/downloads/fluxlab-smes.zip", { method: "HEAD" })
      .then((r) => {
        if (active)
          setRelease(
            r.ok && !r.headers.get("content-type")?.includes("text/html"),
          );
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);
  return (
    <Modal title="Workbench documentation" close={close} wide>
      <div className="doc-toolbar">
        <Segments
          value={tab}
          label="Documentation section"
          change={setTab}
          items={[
            { id: "model", label: "Physical model" },
            { id: "search", label: "Search & scope" },
            { id: "sources", label: "References" },
          ]}
        />
        {hasRelease && (
          <a
            className="btn secondary compact"
            href="/downloads/fluxlab-smes.zip"
            download="fluxlab-smes.zip"
          >
            <Download size={14} />
            Download Fluxlab ZIP
          </a>
        )}
      </div>
      {tab === "model" ? (
        <div className="prose">
          <h3>Energy and mass accounting</h3>
          <div className="equation">
            E = ½ Iᵀ L I <span>·</span> eₘ = E / m
          </div>
          <p>
            Each winding pack is subdivided into finite cells. The Rust solver
            evaluates the circular-loop Biot–Savart field and assembles self and
            mutual inductance, preserving current direction. A separate
            quadrature integrates field energy over the bore, windings and
            exterior to infinity. Helical bundles use closed finite-core segment
            paths at integral poloidal pitch.
          </p>
          <p>
            The mass denominator includes the stabilized conductor,
            impregnation, reinforcement, continuous former and any user-entered
            auxiliary mass. Volumetric density uses the enclosing cylinder.
            Refrigeration, shielding, quench protection and power electronics
            require additional mass estimates.
          </p>
          <h3>Loads and operating limits</h3>
          <p>
            Cellwise J × B drives the membrane band and former model. Axial
            section forces are reconstructed from the signed loads above each
            cross-section. Checks include directional strength, interface shear,
            shell buckling and strain. An optional band preload adds initial
            compression to the bonded winding and former. A common annular plate
            transfers reactions between different bores. The solver includes its
            mass, bending, shear and bearing.
          </p>
          <p>
            Critical current depends on field, temperature, angle and strain.
            REBCO uses measured angular data where available. The other records
            use a documented screening curve. The current margin is 1 − J/Jc.
          </p>
          <h3>Virial consistency</h3>
          <p>
            The integrated stress trace reconstructed from load resultants is
            compared with inductive energy. Homogeneous isotropic structures
            report K = Eρ/(mₛσallow). Mixed structures report a separate
            capacity-weighted index. The crushing ratio divides the magnitude of
            the negative force-moment contributions by stored energy. Inspect
            member stresses and buckling separately.
          </p>
        </div>
      ) : tab === "search" ? (
        <div className="prose">
          <h3>Reproduce a study</h3>
          <p>
            Open optimization settings using the chevron beside Run
            optimization. Select variables, bounds, budget and seed. Grid and
            differential evolution vary the listed parameters. Genetic methods
            can also change topology and individual coils inside the
            architecture envelope. The JSON study export can be passed directly
            to the native Rust command line.
          </p>
          <pre>cargo run --release -- search examples/study.json</pre>
          <h3>Candidate verification</h3>
          <p>
            Differential evolution uses deterministic SplitMix64 draws and
            ordered generation updates. A grid search enumerates the selected
            per-variable steps. A coarse electromagnetic screen precedes the
            fine winding mesh, critical-surface, load-path, energy-integral and
            virial checks. The archive keeps the highest feasible energy
            densities and the nondominated frontier. GA, NSGA-II and MAP-Elites
            support topology mutation, bounded repair and local refinement. The
            architecture grid loads the highest-density feasible design
            discovered in each occupied niche.
          </p>
          <h3>Supported geometry</h3>
          <p>
            Single, coaxial, pancake, concentric and opposing-current solenoids
            can seed a freeform assembly with up to 16 physical coils. Toroidal
            arrays use a bucking cylinder and inter-coil panels. Closed helical
            bundles use a tributary shell model. Unsupported poses fail
            structural screening. Local 3D stresses require independent
            validation.
          </p>
          <h3>Model limitations</h3>
          <p>
            Frequency-dependent losses, cooldown stress, joint resistance, local
            contact, vibration, quench transients, interlaminar fracture and
            cryostat design remain outside this model. Coil positions and field
            samples have finite resolution. No global-optimality claim is made.
          </p>
          <h3>Viewport interpretation</h3>
          <p>
            The geometry view shows a sleeve cutaway and representative turns.
            Field lines follow the sampled Rust field around each pack. Force
            arrows show unit directions. The x–z view projects these 3D overlays
            onto the physical section. Stress colors are section maxima per
            coil. Use the field map to probe the sampled values.
          </p>
        </div>
      ) : (
        <div className="prose">
          <h3>Materials and benchmark sources</h3>
          {Object.values(db.sources).map((v) => (
            <p key={v.url}>
              <a href={v.url} target="_blank" rel="noreferrer">
                {v.title} <ExternalLink size={12} />
              </a>
              <small className="block-text">{v.basis}</small>
            </p>
          ))}
          <p>
            <a
              href="https://doi.org/10.1088/1742-6596/234/3/032034"
              target="_blank"
              rel="noreferrer"
            >
              Kozak et al. · Test results of HTS magnet for SMES application
            </a>
          </p>
          <p>
            <a
              href="https://doi.org/10.1541/ieejias.118.402"
              target="_blank"
              rel="noreferrer"
            >
              Sato et al. · Experiment of force-balanced coil for magnetic
              energy storage
            </a>
          </p>
        </div>
      )}
      <div className="doc-downloads">
        <a className="btn secondary compact" href="/docs/MODEL.md" download>
          <Download size={14} />
          Model derivation
        </a>
        <a
          className="btn secondary compact"
          href="/docs/REFERENCES.md"
          download
        >
          <Download size={14} />
          Reference notes
        </a>
        <a className="btn secondary compact" href="/docs/ROADMAP.md" download>
          <Download size={14} />
          Roadmap
        </a>
      </div>
    </Modal>
  );
}

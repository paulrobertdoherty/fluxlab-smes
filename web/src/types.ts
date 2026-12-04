export type Vec = [number, number, number];
export type Curve = {
  temperatures: number[];
  fields: number[];
  angles: number[];
  factors: number[];
};
export type Material = {
  id: string;
  name: string;
  source: string;
  note: string;
  density: number;
  tensile: number;
  compressive: number;
  young: number;
  transverseYoung: number;
  transverseTensile: number;
  transverseCompressive: number;
  shear: number;
  poisson: number;
  strainLimit: number;
  alpha: number;
  temperature?: number;
  tc?: number;
  bc2?: number;
  je0?: number;
  b0?: number;
  anisotropy?: number;
  referenceTemperature?: number;
  curve?: Curve | null;
  provenance: Record<string, string>;
  [key: string]: unknown;
};
export type Pose = {
  x: number;
  y: number;
  z: number;
  tilt: number;
  azimuth: number;
  reverse: boolean;
  current?: number | null;
  radius?: number | null;
  build?: number | null;
  turns?: number | null;
};
export type Limits = {
  mass: number | null;
  diameter: number | null;
  height: number | null;
  min_kwh: number | null;
  stray_mt: number | null;
  probe_radius: number;
};
export type Config = {
  family: string;
  count: number;
  radius: number;
  build: number;
  height: number;
  gap: number;
  turns: number;
  current: number;
  connection: string;
  band: number;
  former: number;
  fill: number;
  prestress_mpa: number;
  auxiliary_mass: number;
  major_radius: number;
  safety: number;
  concentration: number;
  sc: Material;
  reinforcement: Material;
  support: Material;
  limits: Limits;
  poses: Pose[];
};
export type Pack = {
  center: Vec;
  axis: Vec;
  radius: number;
  build: number;
  height: number;
  turns: number;
  current: number;
};
export type Load = {
  outward_n: number;
  inward_n: number;
  axial_n: number;
  axial_section_n: number;
  circumferential_n: number;
  tensile_pa: number;
  compressive_pa: number;
  strain: number;
  peak_t: number;
  utilization: number;
  net_force_n: Vec;
  torque_nm: Vec;
};
export type Metrics = {
  energy_j: number;
  energy_kwh: number;
  wh_kg: number;
  kwh_m3: number;
  structural_wh_kg: number;
  mass_kg: number;
  mass: Record<string, number>;
  peak_t: number;
  stray_mt: number;
  tensile_pa: number;
  compressive_pa: number;
  strain: number;
  current_margin: number;
  k: number | null;
  virial_index: number;
  virial_j: number;
  virial_residual: number;
  field_energy_j: number | null;
  field_residual: number | null;
  diameter: number;
  height: number;
  matrix: number[][];
  packs: Pack[];
  loads: Load[];
  mesh_cells: number;
  feasible: boolean;
  mechanical_supported: boolean;
  violations: string[];
  level: number;
};
export type FieldMap = {
  extent: number;
  n: number;
  vectors: [number, number][];
  magnitude: number[];
  max_t: number;
};
export type Bound = { key: string; min: number; max: number; steps: number };
export type Search = {
  config: Config;
  bounds: Bound[];
  budget: number;
  seed: number;
  algorithm: string;
  materials?: Material[];
};
export type Progress = {
  evaluated: number;
  total: number;
  feasible: number;
  best: number | null;
};
export type Candidate = {
  id: number;
  config: Config;
  result: Metrics;
  values: number[];
};
export type Frontier = {
  id: number;
  wh_kg: number;
  energy_kwh: number;
  mass_kg: number;
  stray_mt: number;
  values: number[];
};
export type Report = {
  evaluated: number;
  feasible: number;
  cancelled: boolean;
  candidates: Candidate[];
  frontier: Frontier[];
  history: Progress[];
  rejections: Record<string, number>;
  search: Search;
};
export type Study = { baseline: Metrics; map: FieldMap; report: Report };
export type Database = {
  superconductors: Material[];
  structures: Material[];
  sources: Record<string, { title: string; url: string; basis: string }>;
  units: Record<string, string>;
};
export const familyNames: Record<string, string> = {
  single: "Single solenoid",
  coaxial: "Coaxial solenoids",
  pancake: "Stacked pancakes",
  concentric: "Concentric solenoids",
  opposing: "Opposing-current coils",
  toroidal: "Toroidal coil array",
};
export const connectionNames: Record<string, string> = {
  series: "Series",
  parallel: "Parallel · equal split",
  opposing: "Series · alternating",
  independent: "Independent circuits",
};
export const num = (n: number, places = 2) =>
  n.toLocaleString("en-US", {
    minimumFractionDigits: places,
    maximumFractionDigits: places,
  });
export const sci = (n: number) =>
  n === 0
    ? "0"
    : Math.abs(n) < 0.001 || Math.abs(n) >= 1e7
      ? n.toExponential(3)
      : Number(n.toPrecision(6)).toLocaleString("en-US", {
          maximumFractionDigits: 7,
        });
export const emptyPose = (): Pose => ({
  x: 0,
  y: 0,
  z: 0,
  tilt: 0,
  azimuth: 0,
  reverse: false,
});

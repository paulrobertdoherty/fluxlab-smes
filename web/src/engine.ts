import type {
  Config,
  FieldMap,
  Metrics,
  Progress,
  Report,
  Search,
} from "./types";
class SolverWorker {
  private worker = new Worker(new URL("./solver.worker.ts", import.meta.url), {
    type: "module",
  });
  private id = 0;
  private calls = new Map<
    number,
    { ok: (v: unknown) => void; fail: (e: Error) => void }
  >();
  constructor() {
    this.worker.onmessage = (e) => {
      const call = this.calls.get(e.data.id);
      if (!call) return;
      this.calls.delete(e.data.id);
      if (e.data.error) call.fail(new Error(e.data.error));
      else call.ok(e.data.value);
    };
    this.worker.onerror = (e) =>
      this.failAll(new Error(e.message || "Solver worker failed"));
  }
  private failAll(e: Error) {
    this.calls.forEach((c) => c.fail(e));
    this.calls.clear();
  }
  request<T>(op: string, args: unknown): Promise<T> {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      this.calls.set(id, { ok: (v) => resolve(v as T), fail: reject });
      this.worker.postMessage({ id, op, args });
    });
  }
  close() {
    this.failAll(new Error("Study stopped"));
    this.worker.terminate();
  }
}
let evaluator: SolverWorker | undefined;
const getEvaluator = () => (evaluator ??= new SolverWorker());
export const native = fetch("/api/health")
  .then((r) =>
    r.headers.get("content-type")?.includes("application/json")
      ? r.json()
      : null,
  )
  .then((v) => v?.engine === "fluxlab")
  .catch(() => false);
export const ready = native.then(async (isNative) => {
  if (!isNative) await getEvaluator().request("defaults", null);
  return isNative;
});
async function post<T>(url: string, data: unknown): Promise<T> {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  const v = await r.json();
  if (!r.ok) throw new Error(v.error || "The server rejected this input");
  return v as T;
}
export async function calculate(
  config: Config,
): Promise<{ result: Metrics; map: FieldMap }> {
  const hosted = await native;
  const [result, map] = await Promise.all([
    hosted
      ? post<Metrics>("/api/evaluate", config)
      : getEvaluator().request<Metrics>("evaluate", config),
    hosted
      ? post<FieldMap>("/api/map", config)
      : getEvaluator().request<FieldMap>("map", config),
  ]);
  return { result, map };
}
export async function optimize(
  search: Search,
  onProgress: (v: Progress) => void,
  signal: AbortSignal,
): Promise<Report> {
  if (await native) {
    const { id } = await post<{ id: number }>("/api/jobs", search);
    return new Promise<Report>((resolve, reject) => {
      const channel = new EventSource("/api/jobs/" + id + "/events");
      const abort = () => {
        void post("/api/jobs/" + id + "/cancel", {}).catch(fail);
      };
      const cleanup = () => {
        channel.close();
        signal.removeEventListener("abort", abort);
      };
      const fail = (e: unknown) => {
        cleanup();
        reject(e);
      };
      channel.onmessage = (e) => {
        try {
          const v = JSON.parse(e.data);
          if (v.type === "progress") onProgress(v.data);
          else if (v.type === "done") {
            cleanup();
            resolve(v.data);
          } else fail(new Error(v.error));
        } catch (err) {
          fail(err);
        }
      };
      channel.onerror = () => {
        if (channel.readyState === EventSource.CLOSED)
          fail(new Error("Optimization stream closed"));
      };
      signal.addEventListener("abort", abort, { once: true });
      if (signal.aborted) abort();
    });
  }
  const controller = new SolverWorker(),
    pool = Array.from(
      {
        length: Math.max(
          1,
          Math.min(4, (navigator.hardwareConcurrency || 2) - 1),
        ),
      },
      () => new SolverWorker(),
    );
  try {
    let progress = await controller.request<Progress>("start", search);
    await Promise.all(pool.map((w) => w.request("settings", search)));
    onProgress(progress);
    while (progress.evaluated < progress.total && !signal.aborted) {
      const trials = await controller.request<unknown[]>("next", null),
        scores: unknown[] = new Array(trials.length);
      let cursor = 0;
      await Promise.all(
        pool.map(async (w) => {
          while (cursor < trials.length) {
            const at = cursor++;
            scores[at] = await w.request("score", trials[at]);
          }
        }),
      );
      progress = await controller.request<Progress>("accept", scores);
      onProgress(progress);
    }
    return await controller.request<Report>(
      "finish",
      progress.evaluated < progress.total,
    );
  } finally {
    controller.close();
    pool.forEach((w) => w.close());
  }
}
export function download(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 500);
}

export async function convert(c: Config) {
  return (await native)
    ? post<Config>("/api/freeform", c)
    : getEvaluator().request<Config>("freeform", c);
}
export async function evaluateConfig(c: Config) {
  return (await native)
    ? post<Metrics>("/api/evaluate", c)
    : getEvaluator().request<Metrics>("evaluate", c);
}

export async function importDesign(data:unknown) {
  type Imported = {config:Config; study:Search|null};
  return (await native) ? post<Imported>("/api/import",data) : getEvaluator().request<Imported>("import",data);
}

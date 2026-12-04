type Exports = {
  memory: WebAssembly.Memory;
  allocate: (n: number) => number;
  release: (p: number, n: number) => void;
  compute: (p: number, n: number) => number;
};
const ready = fetch("/solver.wasm").then(async (response) => {
  if (!response.ok) throw new Error("Rust engine download failed");
  return (await WebAssembly.instantiate(await response.arrayBuffer(), {}))
    .instance.exports as unknown as Exports;
});
const encoder = new TextEncoder(),
  decoder = new TextDecoder();
self.onmessage = async (
  event: MessageEvent<{ id: number; op: string; args: unknown }>,
) => {
  const { id, op, args } = event.data;
  try {
    const wasm = await ready,
      input = encoder.encode(JSON.stringify({ op, args })),
      ptr = wasm.allocate(input.length);
    let output = 0;
    try {
      new Uint8Array(wasm.memory.buffer, ptr, input.length).set(input);
      output = wasm.compute(ptr, input.length);
    } finally {
      wasm.release(ptr, input.length);
    }
    const n = new DataView(wasm.memory.buffer).getUint32(output, true);
    try {
      const payload = JSON.parse(
        decoder.decode(new Uint8Array(wasm.memory.buffer, output + 4, n)),
      );
      self.postMessage({ id, ...payload });
    } finally {
      wasm.release(output, n + 4);
    }
  } catch (e) {
    self.postMessage({ id, error: String(e) });
  }
};

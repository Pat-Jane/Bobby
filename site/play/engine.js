/* Bobby in a worker. Messages in: { load: true } or { id, lines }. Out: { got, total }, { ready }, { id, line }, { id, done }, { failed } */
"use strict";
const HOME = "engine/", NET = "nn-f12a5c2e781c.nnue", PACKED = 98209567, SIZE = 138360528, STORE = "bobby-network-1";
let engine, current = 0;

async function network(write) {
  const url = new URL(HOME + NET + ".gz", self.location).href;
  let store = null, res = null;
  try { store = await caches.open(STORE); res = await store.match(url); } catch (e) { store = null; }
  const kept = !!res;
  if (!res) res = await fetch(url);
  if (!res.ok || !res.body) throw new Error("network");
  let got = 0, told = 0, stream = res.body.pipeThrough(new TransformStream({
    transform(part, out) {
      got += part.length; out.enqueue(part);
      if (got - told > 5e5) { told = got; postMessage({ got, total: Math.max(got, PACKED), kept }); }
    }
  }));
  if (store && !kept) {
    const two = stream.tee();
    stream = two[0];
    store.put(url, new Response(two[1])).catch(() => {}); // no room is no problem
  }
  const reader = stream.pipeThrough(new DecompressionStream("gzip")).getReader();
  let size = 0;
  for (let part; !(part = await reader.read()).done; size += part.value.length) write(part.value, size);
  if (size !== SIZE) { if (store) store.delete(url); throw new Error("network"); }
}

async function load() {
  if (typeof DecompressionStream === "undefined" || typeof WebAssembly === "undefined") throw new Error("old");
  importScripts(HOME + "bobby.js");
  // the smallest module that uses SIMD, which the engine needs
  if (!WebAssembly.validate(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0, 65, 0, 253, 15, 253, 98, 11]))) throw new Error("old");
  engine = await createBobby({ locateFile: (file) => HOME + file, print: (line) => postMessage({ id: current, line }), printErr: () => {} });
  const file = engine.FS.open(NET, "w+");
  engine.FS.ftruncate(file.fd, SIZE);
  await network((part, where) => engine.FS.write(file, part, 0, part.length, where));
  engine.FS.close(file);
  engine.ccall("bobby_start");
  engine.FS.unlink(NET); // the engine has its own copy now
  postMessage({ ready: true });
}

onmessage = (e) => {
  if (e.data.load) { load().catch((why) => { console.error(why); postMessage({ failed: why.message === "old" ? "old" : why.message === "network" || why instanceof TypeError ? "network" : "memory" }); }); return; }
  current = e.data.id;
  try { engine.ccall("bobby_command", null, ["string"], [e.data.lines]); postMessage({ id: current, done: true }); }
  catch (why) { postMessage({ failed: "stopped" }); }
};

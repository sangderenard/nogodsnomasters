// Runs a built bench page's network in Node (no browser): every compiled
// stage loads, the instruments run as processes over their cables, and the
// result does not depend on how the processes are spread over threads.
// The network runs twice for `frames` frames: all its processes on one
// host, then spread over three hosts joined by MessageChannels, as the page
// spreads them over workers. What reaches the screen and the speakers must
// be the same, sample for sample.
// usage: node bench_check.mjs <page folder> [frames]
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const dir = process.argv[2], frames = Number(process.argv[3] || 24);
const { loadKinds, network, selections } = await import(pathToFileURL(join(dir, "bench_core.js")).href);
const { Host } = await import(pathToFileURL(join(dir, "bench_host.js")).href);
const { loadStages, Scope } = await import(pathToFileURL(join(dir, "scope_core.js")).href);
const bytes = f => readFile(join(dir, f)).then(b => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
const pkg = JSON.parse(await readFile(join(dir, "bench.json"), "utf8"));
const model = JSON.parse((await readFile(join(dir, "index.html"), "utf8")).match(/<script[^>]*id="abstract-ui-model"[^>]*>([\s\S]*?)<\/script>/)[1]);
const fail = m => { console.error("FAIL", m); process.exit(1); };
const rate = 48000, S = pkg.frame, sc = pkg.screens[0];
const kinds = await loadKinds(pkg, bytes);
const edges = network(pkg, model.cables);
const card = { kind: "image", width: 4, height: 4, lum: new Float32Array(16).fill(1) };
console.log(`${Object.keys(pkg.compiled).length} stages; ${Object.keys(pkg.instances).length} processes; ${edges.length} edges`,
  `(${edges.filter(e => e.primed).length} primed)`);

async function run(groups) {
  const seen = { hits: [], audio: {}, ms: 0 };
  const hosts = groups.map(placements => new Host(pkg, kinds, placements, rate, {
    paced: false, limit: frames,
    observe(p, out) {
      if (out.hit) seen.hits.push(Float64Array.from(out.hit));
      for (const a of out.audio) (seen.audio[a.channel] ||= []).push(Float32Array.from(a.samples));
    },
  }));
  const hostOf = new Map(hosts.flatMap(h => [...h.processes.keys()].map(p => [p, h])));
  for (const h of hosts) for (const [n, v] of Object.entries(model.settings)) {
    const [p, c] = n.split("/"); h.processes.get(p)?.set(c, v);
  }
  hostOf.get("raster").processes.get("raster").load("raster/frame_store", card);
  const plan = new Map(hosts.map(h => [h, { edges: [], ports: {} }]));
  for (const e of edges) {
    const a = hostOf.get(e.from.placement), b = hostOf.get(e.to.placement);
    plan.get(a).edges.push(e);
    if (a === b) continue;
    plan.get(b).edges.push(e);
    const ch = new MessageChannel();
    plan.get(a).ports[e.id] = ch.port1; plan.get(b).ports[e.id] = ch.port2;
  }
  const t0 = performance.now();
  for (const [h, w] of plan) h.wire(w.edges, w.ports);
  // until every process has run its frames
  await new Promise(done => {
    const look = () => hosts.every(h => [...h.total.values()].every(n => n >= frames)) ? done() : setTimeout(look, 5);
    look();
  });
  seen.ms = performance.now() - t0;
  for (const h of hosts) for (const e of h.edges.values()) e.port?.close();
  for (const h of hosts) h.close();
  return seen;
}

const all = Object.keys(pkg.instances);
const one = await run([all]);
const three = await run([[sc.placement], all.filter(p => p.startsWith("tone") || p === "ab" || p === "sampler"),
  all.filter(p => p !== sc.placement && !(p.startsWith("tone") || p === "ab" || p === "sampler"))]);
console.log(`one host: ${frames} frames in ${one.ms.toFixed(0)} ms, ${((frames * S / rate) * 1000 / one.ms * 100).toFixed(0)}% of real time on one thread`);

// the same on one thread and on three
const same = (a, b) => a.length === b.length && a.every((x, i) => x.length === b[i].length && x.every((v, k) => Object.is(v, b[i][k])));
if (!same(one.hits, three.hits)) fail("the screen differs between one host and three");
for (const ch of Object.keys(one.audio)) if (!same(one.audio[ch], three.audio[ch])) fail(`speaker ${ch} differs between one host and three`);
console.log("one host and three: identical landings and audio");

// what it does: the beam lands and moves; the speakers sound
const scope = new Scope(await loadStages(sc.manifest, bytes), sc.manifest, sc.panel, rate);
scope.persist = true;
for (const [n, v] of Object.entries(model.settings)) { const [p, c] = n.split("/"); if (p === sc.placement && typeof v === "number") scope.knobs[c] = v; }
const e = sc.landing.indexOf("deposited_energy"), x = sc.landing.indexOf("screen_x");
let lit = 0, lo = Infinity, hi = -Infinity;
for (const hit of one.hits) {
  for (let k = 0; k < S; k++) if (hit[e * S + k] > 0) { lit++; lo = Math.min(lo, hit[x * S + k]); hi = Math.max(hi, hit[x * S + k]); }
  scope.deposit([hit]);
}
const peak = Object.fromEntries(Object.entries(one.audio).map(([c, fs]) => [c, Math.max(...fs.map(f => Math.max(...f.map(Math.abs))))]));
console.log(`lit landings ${lit} of ${one.hits.length * S}, x span ${((hi - lo) * 1000).toFixed(1)} mm, painted ${scope.dirty.length} texels;`,
  "audio peak", JSON.stringify(Object.fromEntries(Object.entries(peak).map(([c, v]) => [c, +v.toFixed(4)]))));
if (!(lit > 0)) fail("no landing deposited energy");
if (!(hi - lo > 0.005)) fail("the beam does not move across the screen");
if (!(Object.values(peak).length === 2 && Object.values(peak).every(v => v > 0))) fail("the speakers are silent");
// a drive's selections: a decode that finishes after a later choice of the
// same drive is dropped (choose A, then B; B decodes first, then A)
{
  const chosen = selections(), loaded = [];
  const later = () => { let done; const p = new Promise(r => (done = r)); return [p, done]; };
  const load = async (name, file, decoded) => { const current = chosen.begin(name); const f = await decoded; if (current()) loaded.push(`${name}:${f}`); };
  const [a, doneA] = later(), [b, doneB] = later(), [c, doneC] = later();
  const runs = [load("raster", "A", a), load("raster", "B", b), load("sampler", "S", c)];
  doneB("B"); doneC("S"); await Promise.resolve(); doneA("A");
  await Promise.all(runs);
  if (loaded.join() !== "raster:B,sampler:S") fail(`selections published ${loaded.join()}, not raster:B,sampler:S`);
  console.log("drive selections: a late earlier decode is dropped");
}
console.log("bench check: ok");

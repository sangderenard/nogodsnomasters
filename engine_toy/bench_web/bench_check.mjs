// Runs a built bench page's laws in Node (no browser): every compiled stage
// loads, frames run, and the instruments do what the bench wires them to.
// usage: node bench_check.mjs <page folder> [frames]
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const dir = process.argv[2], frames = Number(process.argv[3] || 24);
const { Bench, loadKinds } = await import(pathToFileURL(join(dir, "bench_core.js")).href);
const { loadStages, Scope } = await import(pathToFileURL(join(dir, "scope_core.js")).href);
const bytes = f => readFile(join(dir, f)).then(b => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
const pkg = JSON.parse(await readFile(join(dir, "bench.json"), "utf8"));
const model = JSON.parse((await readFile(join(dir, "index.html"), "utf8")).match(/<script[^>]*id="abstract-ui-model"[^>]*>([\s\S]*?)<\/script>/)[1]);
const fail = m => { console.error("FAIL", m); process.exit(1); };

const rate = 48000;
let t = performance.now();
const bench = new Bench(pkg, await loadKinds(pkg, bytes), rate);
for (const [n, v] of Object.entries(model.settings)) bench.set(n, v);
bench.rebind(model.cables);
console.log(`loaded ${Object.keys(pkg.compiled).length} stages in ${(performance.now() - t).toFixed(0)} ms;`,
  `${bench.sample.length} sample steps, ${bench.frameSteps.length} frame steps, unmodelled cables ${bench.unmodelled.length}`);

// a test card in the frame store (bright everywhere): the beam lands
bench.load("raster/frame_store", { kind: "image", width: 4, height: 4, lum: new Float32Array(16).fill(1) });
const sc = pkg.screens[0];
const scope = new Scope(await loadStages(sc.manifest, bytes), sc.manifest, sc.panel, rate);
scope.persist = true;
for (const [n, v] of Object.entries(model.settings)) { const [p, c] = n.split("/"); if (p === sc.placement && typeof v === "number") scope.knobs[c] = v; }

t = performance.now();
let last, peak = { l: 0, r: 0 }, xs = [], lit = 0;
for (let f = 0; f < frames; f++) {
  last = bench.frame();
  for (let k = 0; k < bench.S; k++) { peak.l = Math.max(peak.l, Math.abs(last.audio[0][k])); peak.r = Math.max(peak.r, Math.abs(last.audio[1][k])); }
  const hit = last.screens[sc.placement], S = bench.S, W = sc.landing.length;
  const e = sc.landing.indexOf("deposited_energy"), x = sc.landing.indexOf("screen_x");
  for (let k = 0; k < S; k++) if (hit[e * S + k] > 0) { lit++; xs.push(hit[x * S + k]); }
  scope.deposit([hit]);
}
const ms = (performance.now() - t) / frames;
console.log(`frame ${ms.toFixed(1)} ms (sim + draw), real time ${((bench.S / rate) * 1000 / ms * 100).toFixed(0)}%`);
const v = n => bench.store[bench.index.get(n)];
console.log("tone_ch1 output", v("tone_ch1__output").toFixed(4), "ab out_1", v("ab__out_1").toFixed(4),
  "raster x", v("raster__raster_x").toFixed(4), "scope x_preamp_out", v("scope__x_preamp_out").toFixed(5));
console.log("audio peak L/R", peak.l.toFixed(5), peak.r.toFixed(5), "displays", JSON.stringify(last.displays));
const span = xs.length ? Math.max(...xs) - Math.min(...xs) : 0;
console.log(`lit landings ${lit} of ${frames * bench.S}, x span ${(span * 1000).toFixed(1)} mm, painted ${scope.dirty.length} texels`);
if (!(lit > 0)) fail("no landing deposited energy");
if (!(span > 0.005)) fail("the beam does not move across the screen");
if (!(peak.l > 0 && peak.r > 0)) fail("the speakers are silent");
console.log("bench check: ok");

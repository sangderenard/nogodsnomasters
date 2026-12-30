// The creature itself: skin, tissues, weight, pose and stance. No page here; the same quotas as anybody.py's Composition.
const TISSUES = ["Bone", "Muscle", "Fat", "Skin", "Air"];
const MADE = { bone_thickness: .3, skin_m: .0015, fat: .18, air: .04, bone_kg_m3: 1600, muscle_kg_m3: 1060, fat_kg_m3: 920, skin_kg_m3: 1100, air_kg_m3: 150, surrounded_kg_m3: 0 };
const CELLS = 110, CROWD = 170000, AROUND = .06;

const V = { add: (a, b) => [a[0]+b[0], a[1]+b[1], a[2]+b[2]], sub: (a, b) => [a[0]-b[0], a[1]-b[1], a[2]-b[2]], mul: (a, k) => [a[0]*k, a[1]*k, a[2]*k], dot: (a, b) => a[0]*b[0]+a[1]*b[1]+a[2]*b[2],
  cross: (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]], len: a => Math.hypot(a[0], a[1], a[2]) };
V.unit = a => V.mul(a, 1/(V.len(a) || 1));
const Q = { one: [0, 0, 0, 1], mul: (a, b) => [a[3]*b[0]+a[0]*b[3]+a[1]*b[2]-a[2]*b[1], a[3]*b[1]-a[0]*b[2]+a[1]*b[3]+a[2]*b[0], a[3]*b[2]+a[0]*b[1]-a[1]*b[0]+a[2]*b[3], a[3]*b[3]-a[0]*b[0]-a[1]*b[1]-a[2]*b[2]],
  turn: (axis, angle) => { const s = Math.sin(angle/2), u = V.unit(axis); return [u[0]*s, u[1]*s, u[2]*s, Math.cos(angle/2)]; }, back: q => [-q[0], -q[1], -q[2], q[3]],
  on: (q, v) => { const t = V.mul(V.cross(q, v), 2); return V.add(V.add(v, V.mul(t, q[3])), V.cross(q, t)); }, unit: q => { const k = 1/Math.hypot(...q); return q.map(x => x*k); },
  between: (a, b) => { const u = V.unit(a), v = V.unit(b), w = 1+V.dot(u, v); return w < 1e-6 ? Q.turn(Math.abs(u[0]) < .9 ? V.cross(u, [1, 0, 0]) : V.cross(u, [0, 1, 0]), Math.PI) : Q.unit([...V.cross(u, v), w]); },
  degrees: ([x, y, z]) => { const r = Math.PI/180; return Q.mul(Q.mul(Q.turn([1, 0, 0], x*r), Q.turn([0, 1, 0], y*r)), Q.turn([0, 0, 1], z*r)); }, mirror: q => [q[0], -q[1], -q[2], q[3]] };

/** Every bone of a plan, both sides written out, with the shape changes laid on: {size, bones: {name: {long, thick}}}. */
function layOut(plan, shape) {
  const rows = [];
  for (const [name, parent, ...n] of plan.bones) {
    const paired = n[8], up = parent && plan.bones.find(b => b[0] === parent)[10];
    for (const side of paired ? ["L", "R"] : [""]) {
      const m = side === "R" ? -1 : 1;
      rows.push({ name: name+(side && "."+side), stem: name, side, parent: parent && parent+(up ? "."+side : ""), head: [n[0]*m, n[1], n[2]], tail: [n[3]*m, n[4], n[5]], r0: n[6], r1: n[7] });
    }
  }
  const at = Object.fromEntries(rows.map((b, i) => [b.name, i])), size = shape.size || 1, first = rows.map(b => ({ head: b.head, tail: b.tail }));
  for (const [i, b] of rows.entries()) {
    b.parent = b.parent ? at[b.parent] : -1;
    const own = shape.bones?.[b.stem] || {}, long = own.long || 1, thick = own.thick || 1, span = V.sub(first[i].tail, first[i].head);
    if (b.parent < 0) b.head = V.mul(first[i].head, size);
    else {                                             // a child keeps its place along its parent, however long that has grown
      const p = rows[b.parent], was = first[b.parent], line = V.sub(was.tail, was.head), from = V.sub(first[i].head, was.head), k = V.dot(from, line)/Math.max(V.dot(line, line), 1e-12);
      const wide = (shape.bones?.[p.stem]?.thick) || 1, aside = V.sub(from, V.mul(line, k));
      b.head = V.add(p.head, V.mul(V.add(V.mul(line, k*((shape.bones?.[p.stem]?.long) || 1)), V.mul(aside, wide)), size));
    }
    b.tail = V.add(b.head, V.mul(span, long*size));
    b.r0 *= thick*size; b.r1 *= thick*size;
  }
  return rows;
}

/** Skin over the bones, and the volume within it, in the plan's own stance. */
function build(bones) {
  const low = [1e9, 1e9, 1e9], high = [-1e9, -1e9, -1e9];
  for (const b of bones) for (const [p, r] of [[b.head, b.r0], [b.tail, b.r1]]) for (let a = 0; a < 3; a++) { low[a] = Math.min(low[a], p[a]-r); high[a] = Math.max(high[a], p[a]+r); }
  const span = Math.max(...high.map((h, a) => h-low[a])), cell = Math.max(span/CELLS, Math.cbrt(high.reduce((v, h, a) => v*(h-low[a]), 1)/CROWD)), n = [0, 1, 2].map(a => Math.ceil((high[a]-low[a])/cell)+8);
  const o = low.map((l, a) => .5*(l+high[a])-.5*(n[a]-1)*cell);              // even about the middle, so left and right come out alike
  const N = n[0]*n[1]*n[2], sum = new Float32Array(N), id = (x, y, z) => (x*n[1]+y)*n[2]+z;
  // how softly one bone's flesh runs into the next: with the flesh, and never finer than the grid can draw
  const soft = bones.map(b => Math.max(.16*Math.min(b.r0, b.r1), .45*cell));
  const far = (b, x, y, z) => {
    const dx = b.tail[0]-b.head[0], dy = b.tail[1]-b.head[1], dz = b.tail[2]-b.head[2], px = x-b.head[0], py = y-b.head[1], pz = z-b.head[2];
    const t = Math.min(1, Math.max(0, (px*dx+py*dy+pz*dz)/Math.max(dx*dx+dy*dy+dz*dz, 1e-12))), line = Math.hypot(px-t*dx, py-t*dy, pz-t*dz);
    return [line-Math.max(b.r0+(b.r1-b.r0)*t, .75*cell), line];
  };
  bones.forEach((b, i) => {
    const reach = Math.max(b.r0, b.r1, cell)+6*soft[i], from = [], to = [];
    for (let a = 0; a < 3; a++) { from[a] = Math.max(0, Math.floor((Math.min(b.head[a], b.tail[a])-reach-o[a])/cell)); to[a] = Math.min(n[a]-1, Math.ceil((Math.max(b.head[a], b.tail[a])+reach-o[a])/cell)); }
    for (let x = from[0]; x <= to[0]; x++) for (let y = from[1]; y <= to[1]; y++) for (let z = from[2]; z <= to[2]; z++) {
      const d = far(b, o[0]+x*cell, o[1]+y*cell, o[2]+z*cell)[0]/soft[i];
      if (d < 6) sum[id(x, y, z)] += Math.exp(Math.min(-d, 60));
    }
  });
  const inside = new Uint8Array(N);
  for (let i = 0; i < N; i++) inside[i] = sum[i] > 1 ? 1 : 0;
  const level = i => sum[i] > 1e-6 ? Math.log(sum[i]) : -14;
  // which bones move a point: by how near each one's flesh is
  const movers = p => {
    const w = bones.map((b, i) => [Math.exp(-Math.max(far(b, ...p)[0], -8*soft[i])/(2.2*soft[i])), i]).sort((a, b) => b[0]-a[0]).slice(0, 4), t = w.reduce((s, x) => s+x[0], 0);
    return t > 1e-30 ? w.map(([k, i]) => [i, k/t]) : [[0, 1], [0, 0], [0, 0], [0, 0]];
  };
  // surface nets: one vertex in every cell the skin passes through, one square across every edge it cuts
  const vert = new Int32Array(N).fill(-1), P = [], F = [], corners = [];
  for (let c = 0; c < 8; c++) corners.push([c & 1, c >> 1 & 1, c >> 2 & 1]);
  for (let x = 0; x < n[0]-1; x++) for (let y = 0; y < n[1]-1; y++) for (let z = 0; z < n[2]-1; z++) {
    let mask = 0;
    for (let c = 0; c < 8; c++) mask |= inside[id(x+corners[c][0], y+corners[c][1], z+corners[c][2])] << c;
    if (mask === 0 || mask === 255) continue;
    const s = [0, 0, 0]; let k = 0;
    for (let c = 0; c < 8; c++) for (let a = 0; a < 3; a++) if (!(c >> a & 1)) {
      const e = c | 1 << a;
      if ((mask >> c & 1) === (mask >> e & 1)) continue;
      const u = level(id(x+corners[c][0], y+corners[c][1], z+corners[c][2])), v = level(id(x+corners[e][0], y+corners[e][1], z+corners[e][2])), t = Math.min(.95, Math.max(.05, u/(u-v)));
      for (let q = 0; q < 3; q++) s[q] += corners[c][q]+(q === a ? t : 0);
      k++;
    }
    vert[id(x, y, z)] = P.length/3;
    P.push(o[0]+(x+s[0]/k)*cell, o[1]+(y+s[1]/k)*cell, o[2]+(z+s[2]/k)*cell);
  }
  // the averages sit a little inside the curve: put them on it
  const height = (x, y, z) => { let s = 0; for (let i = 0; i < bones.length; i++) { const d = far(bones[i], x, y, z)[0]/soft[i]; if (d < 6) s += Math.exp(Math.min(-d, 60)); } return Math.log(s+1e-9); }, e = .25*cell;
  for (let i = 0; i < P.length; i += 3) {
    const [x, y, z] = [P[i], P[i+1], P[i+2]], h = height(x, y, z), g = [height(x+e, y, z)-h, height(x, y+e, z)-h, height(x, y, z+e)-h].map(d => d/e), k = h/Math.max(V.dot(g, g), 1e-9);
    const go = Math.min(1, .6*cell/(Math.abs(k)*V.len(g)+1e-12));
    for (let a = 0; a < 3; a++) P[i+a] += go*k*g[a];
  }
  const step = [n[1]*n[2], n[2], 1];
  for (let x = 1; x < n[0]-1; x++) for (let y = 1; y < n[1]-1; y++) for (let z = 1; z < n[2]-1; z++) {
    const i = id(x, y, z);
    for (let a = 0; a < 3; a++) if (inside[i] !== inside[i+step[a]]) {
      const u = step[(a+1) % 3], v = step[(a+2) % 3], q = [vert[i], vert[i-u], vert[i-u-v], vert[i-v]];
      if (!inside[i]) q.reverse();
      F.push(q[0], q[1], q[2], q[0], q[2], q[3]);
    }
  }
  const count = P.length/3, joints = new Uint8Array(count*4), weights = new Float32Array(count*4), normals = new Float32Array(count*3);
  for (let i = 0; i < count; i++) movers([P[3*i], P[3*i+1], P[3*i+2]]).forEach(([j, w], k) => { joints[4*i+k] = w > 0 ? j : 0; weights[4*i+k] = w; });
  for (let f = 0; f < F.length; f += 3) {
    const [a, b, c] = [F[f], F[f+1], F[f+2]].map(i => [P[3*i], P[3*i+1], P[3*i+2]]), m = V.cross(V.sub(b, a), V.sub(c, a));
    for (let k = 0; k < 3; k++) for (let a = 0; a < 3; a++) normals[3*F[f+k]+a] += m[a];
  }
  for (let i = 0; i < count; i++) { const k = 1/(Math.hypot(normals[3*i], normals[3*i+1], normals[3*i+2]) || 1); for (let a = 0; a < 3; a++) normals[3*i+a] *= k; }
  let enclosed = 0;                                                    // by the skin itself, exactly
  for (let f = 0; f < F.length; f += 3) { const [a, b, c] = [F[f], F[f+1], F[f+2]].map(i => [P[3*i], P[3*i+1], P[3*i+2]]); enclosed += V.dot(a, V.cross(b, c))/6; }
  // the volume, as points that know how deep and how surrounded they are
  const total = new Int32Array((n[0]+1)*(n[1]+1)*(n[2]+1)), at = (x, y, z) => (x*(n[1]+1)+y)*(n[2]+1)+z;
  for (let x = 0; x < n[0]; x++) for (let y = 0; y < n[1]; y++) { let row = 0; for (let z = 0; z < n[2]; z++) { row += inside[id(x, y, z)]; total[at(x+1, y+1, z+1)] = row+total[at(x, y+1, z+1)]+total[at(x+1, y, z+1)]-total[at(x, y, z+1)]; } }
  const r = Math.max(1, Math.round(AROUND*span/cell)), clamp = (v, a) => Math.min(n[a], Math.max(0, v)), all = [], rind = [];
  for (let x = 1; x < n[0]-1; x++) for (let y = 1; y < n[1]-1; y++) for (let z = 1; z < n[2]-1; z++) { const i = id(x, y, z); if (inside[i]) { all.push([x, y, z]); if (step.some(s => !inside[i-s] || !inside[i+s])) rind.push([x, y, z]); } }
  const every = Math.max(1, Math.ceil(all.length/9000)), points = [];
  for (let k = every >> 1; k < all.length; k += every) {
    const [x, y, z] = all[k], a = [clamp(x-r, 0), clamp(y-r, 1), clamp(z-r, 2)], b = [clamp(x+r+1, 0), clamp(y+r+1, 1), clamp(z+r+1, 2)], g = (i, j, k) => total[at(i, j, k)];
    const held = g(b[0], b[1], b[2])-g(a[0], b[1], b[2])-g(b[0], a[1], b[2])-g(b[0], b[1], a[2])+g(a[0], a[1], b[2])+g(a[0], b[1], a[2])+g(b[0], a[1], a[2])-g(a[0], a[1], a[2]);
    let deep = 1e9;
    for (let m = 0; m < rind.length; m++) { const q = rind[m], d = (q[0]-x)*(q[0]-x)+(q[1]-y)*(q[1]-y)+(q[2]-z)*(q[2]-z); if (d < deep) deep = d; }
    const p = [o[0]+x*cell, o[1]+y*cell, o[2]+z*cell], w = movers(p), depth = (Math.sqrt(deep)+.5)*cell, line = far(bones[w[0][0]], ...p)[1];
    points.push({ p, w, depth, surrounded: held/(2*r+1)**3, off: line/(line+depth) });
  }
  return { positions: new Float32Array(P), normals, faces: new Uint32Array(F), joints, weights, points, each: enclosed/points.length, cell, span };
}

/** Each point's tissue and density, and each bone's mass and middle. */
function weigh(body, bones, made) {
  const p = body.points, n = p.length, kind = new Uint8Array(n).fill(1), order = [...p.keys()], least = p.reduce((m, q) => Math.min(m, q.depth), 1e9), most = p.reduce((m, q) => Math.max(m, q.depth), 0);
  const shallow = [...order].sort((a, b) => p[a].depth-p[b].depth), held = [...order].sort((a, b) => p[b].surrounded-p[a].surrounded+1e-3*(p[a].depth-p[b].depth)/most*-1);
  for (const i of order) if (p[i].off < made.bone_thickness) kind[i] = 0;
  const rind = Math.max(2*least, made.skin_m), skin = Math.round(order.filter(i => p[i].depth < rind).length*made.skin_m/rind);
  shallow.slice(0, skin).forEach(i => { kind[i] = 3; });
  const give = (row, k, share) => { let left = Math.round(share*n); for (const i of row) { if (left <= 0) break; if (kind[i] === 1) { kind[i] = k; left--; } } };
  give(held, 4, made.air); give(shallow, 2, made.fat);
  const table = [made.bone_kg_m3, made.muscle_kg_m3, made.fat_kg_m3, made.skin_kg_m3, made.air_kg_m3], mass = new Float64Array(bones.length), first = bones.map(() => [0, 0, 0]), shares = [0, 0, 0, 0, 0], density = new Float32Array(n);
  for (const i of order) {
    density[i] = Math.max(table[kind[i]]+made.surrounded_kg_m3*(p[i].surrounded-.5), 1);
    const m = density[i]*body.each;
    shares[kind[i]] += m;
    for (const [b, w] of p[i].w) { mass[b] += m*w; for (let a = 0; a < 3; a++) first[b][a] += m*w*p[i].p[a]; }
  }
  const total = mass.reduce((s, m) => s+m, 0);
  return { kind, density, mass, total, middles: first.map((f, b) => mass[b] > 0 ? V.mul(f, 1/mass[b]) : bones[b].head), shares: shares.map(s => s/total) };
}

/** World turn and place of every bone. `pose`: {root: [x, y, z], turns: [quaternion per bone]}, each from the plan's stance. */
function forward(bones, pose) {
  const turns = [], places = [];
  bones.forEach((b, i) => {
    if (b.parent < 0) { turns.push(pose.turns[i]); places.push(pose.root); return; }
    turns.push(Q.mul(turns[b.parent], pose.turns[i]));
    places.push(V.add(places[b.parent], Q.on(turns[b.parent], V.sub(b.head, bones[b.parent].head))));
  });
  return { turns, places };
}
const carried = (world, bones, i, p) => V.add(world.places[i], Q.on(world.turns[i], V.sub(p, bones[i].head)));

function skinned(body, bones, world, positions, normals) {
  const m = bones.map((b, i) => { const x = Q.on(world.turns[i], [1, 0, 0]), y = Q.on(world.turns[i], [0, 1, 0]), z = Q.on(world.turns[i], [0, 0, 1]), t = V.sub(world.places[i], Q.on(world.turns[i], b.head)); return [...x, ...y, ...z, ...t]; });
  const P = body.positions, N = body.normals, J = body.joints, W = body.weights;
  for (let i = 0, k = 0; k < P.length; i += 4, k += 3) {
    let px = 0, py = 0, pz = 0, nx = 0, ny = 0, nz = 0; const x = P[k], y = P[k+1], z = P[k+2], a = N[k], b = N[k+1], c = N[k+2];
    for (let q = 0; q < 4; q++) { const w = W[i+q]; if (w < 1e-4) continue; const g = m[J[i+q]];
      px += w*(g[0]*x+g[3]*y+g[6]*z+g[9]); py += w*(g[1]*x+g[4]*y+g[7]*z+g[10]); pz += w*(g[2]*x+g[5]*y+g[8]*z+g[11]);
      nx += w*(g[0]*a+g[3]*b+g[6]*c); ny += w*(g[1]*a+g[4]*b+g[7]*c); nz += w*(g[2]*a+g[5]*b+g[8]*c); }
    positions[k] = px; positions[k+1] = py; positions[k+2] = pz; normals[k] = nx; normals[k+1] = ny; normals[k+2] = nz;
  }
}

function outline(points) {
  const p = [...points].sort((a, b) => a[0]-b[0] || a[1]-b[1]), cross = (o, a, b) => (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0]), halves = [];
  for (const row of [p, [...p].reverse()]) { const h = []; for (const q of row) { while (h.length > 1 && cross(h[h.length-2], h[h.length-1], q) <= 0) h.pop(); h.push(q); } halves.push(...h.slice(0, -1)); }
  return halves.length ? halves : p.slice(0, 1);
}
/** How far inside an outline a point is, and the edge it is nearest to going over. */
function margin(edge, q) {
  let least = 1e9, over = 0;
  edge.forEach((a, i) => { const b = edge[(i+1) % edge.length], dx = b[0]-a[0], dz = b[1]-a[1], d = (dx*(q[1]-a[1])-dz*(q[0]-a[0]))/(Math.hypot(dx, dz) || 1); if (d < least) { least = d; over = i; } });
  return edge.length < 3 ? [-Math.min(...edge.map(a => Math.hypot(a[0]-q[0], a[1]-q[1]))), 0] : [least, over];
}
/** What the posed skin stands on. */
function stance(positions, centre, tall) {
  let floor = 1e9, wide = [1e9, -1e9, 1e9, -1e9];
  for (let k = 0; k < positions.length; k += 3) wide = [Math.min(wide[0], positions[k]), Math.max(wide[1], positions[k]), Math.min(wide[2], positions[k+2]), Math.max(wide[3], positions[k+2])];
  for (let k = 1; k < positions.length; k += 3) floor = Math.min(floor, positions[k]);
  const low = [];
  for (let k = 0; k < positions.length; k += 3) if (positions[k+1] < floor+Math.max(.02*tall, .006*Math.max(tall, wide[1]-wide[0], wide[3]-wide[2]))) low.push([positions[k], positions[k+2]]);
  const edge = outline(low), [inside] = margin(edge, [centre[0], centre[2]]);
  return { floor, edge, margin: inside };
}

/** The file: a skinned glTF whose bones are turned to the resting pose, so whatever opens it finds it at rest. */
/** Every joint of a plan by its bone's name, both sides: its axes in the body's frame as it stands, and how far each may turn (degrees). */
const jointed = plan => Object.fromEntries(Object.entries(plan.joints || {}).flatMap(([n, j]) => !plan.bones.find(b => b[0] === n)?.[10] ? [[n, j]]
  : [[n+".L", j], [n+".R", { axes: j.axes.map(a => [a[0], -a[1], -a[2]]), stops: j.stops }]]));

function toGLB(name, bones, body, pose, made, colour, joints, light) {
  const bytes = [], views = [], accessors = []; let size = 0;
  const add = (array, type, kind, target, bounds) => {
    const raw = new Uint8Array(array.buffer, array.byteOffset, array.byteLength), pad = (4-raw.length % 4) % 4, wide = { SCALAR: 1, VEC3: 3, VEC4: 4, MAT4: 16 }[type];
    views.push({ buffer: 0, byteOffset: size, byteLength: raw.length, ...(target && { target }) });
    bytes.push(raw, new Uint8Array(pad)); size += raw.length+pad;
    const a = { bufferView: views.length-1, componentType: kind, count: array.length/wide, type };
    if (bounds) { a.min = Array(wide).fill(Infinity); a.max = Array(wide).fill(-Infinity); array.forEach((v, i) => { a.min[i % wide] = Math.min(a.min[i % wide], v); a.max[i % wide] = Math.max(a.max[i % wide], v); }); }
    accessors.push(a); return accessors.length-1;
  };
  const nodes = bones.map((b, i) => ({ name: b.name, translation: b.parent < 0 ? pose.root : V.sub(b.head, bones[b.parent].head), rotation: Q.unit(pose.turns[i]) })), count = bones.length;
  bones.forEach((b, i) => { if (b.parent >= 0) (nodes[b.parent].children ||= []).push(i); });
  nodes.push({ name, children: [0] }, { name: "Skin", mesh: 0, skin: 0 });
  const unbind = new Float32Array(16*count);
  bones.forEach((b, i) => unbind.set([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -b.head[0], -b.head[1], -b.head[2], 1], 16*i));
  const even = body.weights.slice();                                   // each vertex's weights sum to one, in 32 bits
  for (let i = 0; i < even.length; i += 4) { const t = even[i]+even[i+1]+even[i+2]+even[i+3]; for (let k = 0; k < 4; k++) even[i+k] /= t; }
  const document = { asset: { version: "2.0", generator: "Creature maker" }, scene: 0, scenes: [{ name, nodes: [count, count+1], extras: { creature: JSON.stringify({ schema: "creature-body-v1", made, ...(joints && { joints }), ...(light && { light: Object.fromEntries(bones.filter(b => light[b.stem]).map(b => [b.name, light[b.stem]])) }) }) } }], nodes,
    meshes: [{ name: "Skin", primitives: [{ attributes: { POSITION: add(body.positions, "VEC3", 5126, 34962, true), NORMAL: add(body.normals, "VEC3", 5126, 34962), JOINTS_0: add(body.joints, "VEC4", 5121, 34962), WEIGHTS_0: add(even, "VEC4", 5126, 34962) }, indices: add(body.faces, "SCALAR", 5125, 34963), material: 0 }] }],
    materials: [{ name: "Hide", pbrMetallicRoughness: { baseColorFactor: [...colour, 1], metallicFactor: 0, roughnessFactor: .75 } }], skins: [{ name, joints: bones.map((_, i) => i), skeleton: count, inverseBindMatrices: add(unbind, "MAT4", 5126) }], accessors, bufferViews: views, buffers: [{ byteLength: size }] };
  let head = new TextEncoder().encode(JSON.stringify(document));
  head = Uint8Array.from([...head, ...Array((4-head.length % 4) % 4).fill(32)]);
  const out = new Uint8Array(28+head.length+size), view = new DataView(out.buffer);
  [0x46546C67, 2, out.length, head.length, 0x4E4F534A].forEach((v, i) => view.setUint32(4*i, v, true));
  out.set(head, 20); view.setUint32(20+head.length, size, true); view.setUint32(24+head.length, 0x004E4942, true);
  let k = 28+head.length; for (const b of bytes) { out.set(b, k); k += b.length; }
  return out;
}

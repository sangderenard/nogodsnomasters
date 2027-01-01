"""Hold control.py to the creatures' own compiled kernels: a real animal, shoved, stepping and settling on live.py's own step; at every pair of ticks the law is
given the same numbers and must say the same.
    hold.py record <animal> <shove> <ticks> [dials]      what the kernels said, into hold_<animal>.pickle
    hold.py <animal>                                     the law beside it"""
from shared import *
import control as C, pickle
from creature import live, whole
RECORD = sys.argv[1] == "record"; name = sys.argv[2 if RECORD else 1]; body, d = kin.whole(name), kin.kin(name); n, m, p = len(d.pins), len(d.mass), len(d.contact_n)
if RECORD:
    push, ticks, dials = float(sys.argv[3]), int(sys.argv[4]), "dials" in sys.argv; herd = live.Herd([body]); one = herd[0]; s = one.spans; one.stepping.strength = 1.; whole.put(s, on=1., swing=1.); rows = []
    if dials: s["ease_set"][:4] = C.SLACK, 1., 1., 1.; s["adrift"][0] = C.LETS
    IN = "q", "hips", "turn", "v", "torque", "contact_n", "picked", "sense"; OUT = "effort", "tension", "target", "sense", "whole_set", "said", "known", "whole_pull", "whole_y", "whole_z", "stride", "shift", "leap", "ease_set", "ease_used", "ease_gave", "foot_brace", "stand", "picked", "tip", "calm_set"
    for t in range(ticks):
        if t == 60: one.shove(push*d.tall**.5*.6, push*d.tall**.5)
        if t % 2 == 0: rows.append([{a: s[a].copy() for a in IN}, None])
        for kernel in live.ORDER:
            if kernel in live.PAIRED and t % 2 or kernel == "lead": continue
            if kernel == "heed": one.calm.say()
            one.runs[kernel].run()
        if t % 2 == 0: rows[-1][1] = {a: s[a].copy() for a in OUT}
        one.ticks += 1
    pickle.dump((dials, herd.extents, rows), open(f"hold_{name}.pickle", "wb")); print(f"recorded {name}: {ticks} ticks, {int(s['stride'][4])} steps {int(s['shift'][4])} shifts {int(s['leap'][4])} leaps, upright {s['turn'][4]:.2f}", flush=True); os._exit(0)
dials, e, rows = pickle.load(open(f"hold_{name}.pickle", "rb")); N, P = e["N"], e["P"]; F = 6+N
own, start = C.facts(body, d); K = {a: np.asarray(v, float) for a, v in d.constants.items()}
c = {**K, **own, **C.wide(n, m, p, d, K["mass"], K["carries"], K["rotor"], K["peak"]), "beat": np.array([d.beat]), "heavy": np.array([d.heavy]), "tall": np.array([d.tall]), "as_it_stands": np.ones(1)}; c = {a: plain_(v) for a, v in c.items()}
asks = {**C.NONE, "cares": plain_(np.ones(5))}
if dials: asks.update(brace=1., yields=1., slack=1., let_go=1., crouch=1., crouched=1.)
if "room" in sys.argv:                                                            # resonance.settling weighs by how many joints there is room for: here as many as the kernels have
    plain, M = C.resonance.settling, e["M"]; roomy = C.wide(N, M, p, d, np.r_[K["mass"], np.zeros(M-m)], np.pad(K["carries"], ((0, M-m), (0, N-n))), np.r_[K["rotor"], np.ones(N-n)], np.r_[K["peak"], np.ones(N-n)]); roomy = {a[5:]: plain_(v) for a, v in roomy.items() if a.startswith("calm_") and a != "calm_still"}
    cols = np.concatenate([np.r_[np.arange(4*m)+4*M*i] for i in range(3)]+[12*M+N*i+np.arange(n) for i in range(3)])
    def settling(seen, axes, pins_at, nodes_at, spots, root, spot_carries, load, stiffness, damping, **k):
        h = np.zeros((C.HIST, 12*M+3*N)); h[:, cols] = seen; ax = np.zeros((N, 3)); ax[:, 0] = 1.; ax[:n] = axes; pa = np.zeros((N, 3)); pa[:n] = pins_at; no = np.zeros((4*M, 3)); no[:4*m] = nodes_at; z = np.zeros((1, N))
        return plain(*map(plain_, [h]), axes=plain_(ax), pins_at=plain_(pa), nodes_at=plain_(no), spots=spots, root=root, spot_carries=plain_(np.pad(spot_carries, ((0, 0), (0, N-n)))), load=load, stiffness=plain_(z), damping=plain_(z), **roomy)[:, :n]
    C.resonance.settling = settling
hist, felt = np.zeros((C.HIST-1, 12*m+3*n)), np.zeros((C.KEPT-1, C.FELT)); st = {**start, "fresh": np.ones(1)}; worst = {}; when = {}
def many(a, b, k, t):
    off = float(np.abs(np.asarray(a)-np.asarray(b)).max()/max(np.abs(np.asarray(b)).max(), 1e-3)); first_ = k not in when and off > 1e-6
    if first_: when[k] = t; print('   ', t, k, [(int(i), round(float(np.ravel(a)[i]), 9), round(float(np.ravel(b)[i]), 9)) for i in np.flatnonzero(np.abs(np.ravel(a)-np.ravel(b)) > 1e-7)[:6]]) if 'why' in sys.argv else None
    worst[k] = max(worst.get(k, 0.), off)
for t, (i, s) in enumerate(rows):
    points = np.zeros(p)
    for k, q in enumerate(i["picked"].astype(int)):
        if q < p: points[q] = i["contact_n"][k]
    slot = s["picked"].astype(int); seen = np.isin(np.arange(p), slot)*1.; c["is_point"], c["goal_share"] = plain_(seen), plain_(own["goal_share"]*seen)      # the kernels look at the lowest few
    g = {"q": i["q"][:n], "hips": i["hips"], "turn": i["turn"].reshape(3, 3), "v": i["v"][:6+n], "torque": i["torque"][:n], "contact_n": points*seen, **st}
    if t == 0: g["fresh"] = np.ones(1)
    if t:                                                                # the kernels keep the footholds' part of the last answer by place in their list, and sort that list anew at every look
        for k_, w in (("y", "whole_y"), ("z", "whole_z")):
            x = np.array(g[k_]); feet_ = np.zeros((p, 3)); was = rows[t-1][1][w][F+N:].reshape(P, 3); ok = slot < p; feet_[slot[ok]] = was[ok]; x[6+2*n:] = feet_.ravel(); g[k_] = x
    out, st, row, heard = C.control(body_law.NumPy, d.plan, c, {a: plain_(v) for a, v in g.items()}, asks, 0., d.sample/2, lambda a: np.linalg.inv(np.asarray(a)).view(Plain), plain_(hist), plain_(felt)); st["fresh"] = np.zeros(1); hist, felt = np.r_[hist[1:], np.asarray(row)[None]], np.r_[felt[1:], np.asarray(heard)[None]]
    real = np.flatnonzero(slot < p); keep = lambda x: np.r_[x[:6+2*n], np.asarray(x)[6+2*n:].reshape(p, 3)[slot[real]].ravel()]; lay = lambda y: np.r_[y[:6+n], y[F:F+n], y[F+N:].reshape(P, 3)[real].ravel()]
    for a, b in (("effort", s["effort"][:n]), ("tension", s["tension"][:n]), ("target", s["target"][:n])): many(out[a], b, a, t)
    for a, b in (("drift", s["sense"][[12, 13, 14]]), ("height", s["whole_set"][13:14]), ("said", s["said"][:n]), ("known", s["known"][:n]), ("pull", s["whole_pull"][:n]), ("y", lay(s["whole_y"])), ("z", lay(s["whole_z"])), ("stride", s["stride"]), ("shift", s["shift"]), ("leap", s["leap"]), ("calm", s["ease_set"][4:5]), ("low", s["ease_set"][5:6] if dials else np.asarray(st["low"])), ("used", s["ease_used"][:n]), ("gave", s["ease_gave"][:n]), ("foot_brace", s["foot_brace"]), ("stand", s["stand"][:n])):
        x = np.asarray(keep(st[a]) if a in "yz" else st[a]); b = np.array(b)
        if a in ("stride", "shift") and b[1] < .5: x = np.array(x); x[28:34] = b[28:34]          # no foot is on its way: where "no foot" is off its curve is read by nothing
        many(x, b, a, t)
        if a in "yz": back = np.array(st[a]); back[:6+2*n] = b[:6+2*n]; st[a] = back
        elif a != "low" or dials: st[a] = b.copy()                                                      # the next pair starts from the kernels' own numbers
print(f"{name}: {len(rows)} pairs; furthest off at any:", " ".join(f"{a} {v:.1e}" for a, v in sorted(worst.items(), key=lambda x: -x[1])), "| first past 1e-6 at pair:", dict(sorted(when.items(), key=lambda x: x[1])))

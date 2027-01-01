"""Everything the native loop is given: board.txt and board.bin. The chips, one set for every body; each body's numbers for them, its examples in forces, and its mesh."""
from shared import *
import json, pickle
blob, lines, room = [], [], 0
def put(a):
    global room
    a = np.ascontiguousarray(a, float).ravel(); at = room; blob.append(a); room += a.size; return at
named = {}
def places(folder, name, sizes, ins, outs):
    """Where on the bench a chip's own numbers go. A chip is its parts run one after the other, and every part says which numbers it touches: two that are never
    wanted in the same part, nor one while the other is still to be read, may have the same place. What is given keeps its own, and what is said is kept to the end."""
    import bisect, re
    order = [int(x) for x in re.findall(rf"call void @{name}__part_(\d+)\(", (folder/f"{name}.ll").read_text())]; texts = [(folder/f"{name}__part_{k}.ll").read_text() for k in order] or [(folder/f"{name}.ll").read_text()]
    first, last = {}, {}
    for t, text in enumerate(texts):
        for s in set(map(int, re.findall(r"getelementptr ptr, ptr %buffers, i64 (\d+)", text))): first.setdefault(s, t); last[s] = t
        assert len(re.findall(r"%buffers", text)) == len(re.findall(r"getelementptr ptr, ptr %buffers, i64 \d+", text))+1+(0 if order else 0), (name, t)
    for s in outs: first.setdefault(s, 0); last[s] = len(texts)
    wide = lambda s: (sizes[s]+7)//8*8; at = [0]*len(sizes); free, ends, top = [], {}, 0                 # free: (from, length), in order, no two touching
    for t in range(len(texts)+1):
        for s in ends.pop(t-1, ()):
            i = bisect.bisect(free, (at[s], 0)); free.insert(i, (at[s], wide(s)))
            if i+1 < len(free) and sum(free[i]) == free[i+1][0]: free[i:i+2] = [(free[i][0], free[i][1]+free[i+1][1])]
            if i and sum(free[i-1]) == free[i][0]: free[i-1:i+1] = [(free[i-1][0], free[i-1][1]+free[i][1])]
        for s in sorted((s for s, f in first.items() if f == t and s not in ins and sizes[s]), key=lambda s: -wide(s)):
            fits = [(l, a, i) for i, (a, l) in enumerate(free) if l >= wide(s)]
            if fits: l, a, i = min(fits); free[i:i+1] = [(a+wide(s), l-wide(s))] if l > wide(s) else []
            else:
                if free and sum(free[-1]) == top: a, _ = free.pop(); top = a+wide(s)
                else: a = top; top += wide(s)
            at[s] = a; ends.setdefault(last[s], []).append(s)
    return top, at
def chip(which):
    k = pickle.load(open(pathlib.Path("chips")/which/"chip.pickle", "rb")); a = k["artifact"]; place = {int(i): s for s, i in enumerate(a.buffer_order)}; sizes = [int(np.prod(s or (1,))) for s in a.buffer_shapes]
    assert all(t in ("double", "float64") for t in (a.buffer_dtypes or ())), a.buffer_dtypes
    named[which] = {n: place[int(i)] for n, i in {**k["ids"], **{"="+n: i for n, i in k["outs"].items()}}.items() if int(i) in place}
    lines.append(f"chip {which} {a.name} {pathlib.Path(k['library']).resolve().as_posix()} {len(sizes)} "+" ".join(map(str, sizes))); k_ins = {s for n, s in named[which].items() if n[0] != "="}; top, at = places(pathlib.Path("chips")/which, a.name, sizes, k_ins, {s for n, s in named[which].items() if n[0] == "="}-k_ins)
    print(f"  {which:10s} {8e-6*sum(s for i, s in enumerate(sizes) if i not in k_ins):6.0f} MB apart, {8e-6*top:6.1f} MB sharing"); lines.append(f"{top} "+" ".join(map(str, at))); lines.append(f"{len(named[which])} "+" ".join(f"{n} {s}" for n, s in named[which].items()))
def mesh(name):
    """What is needed to draw it, as creature/window.py has it: points, faces, and which joint carries each bone."""
    w = kin.whole(name); d = kin.kin(name); s = d.skeleton; rig = w.rig; prims = [p for m in rig.meshes for p in m.primitives]; slot = np.r_[0, slots(d, name)+1]
    ink = lambda p: np.array(rig.materials[p.material]["pbrMetallicRoughness"].get("baseColorFactor", (.7, .7, .7, 1.))[:3], float)**(1/2.2)
    v = np.concatenate([np.c_[p.positions, p.normals, np.tile(ink(p), (len(p.positions), 1)), p.joints, p.weights] for p in prims]); first = np.cumsum([0]+[len(p.positions) for p in prims]); f = np.concatenate([np.asarray(p.faces)+k for p, k in zip(prims, first)])
    last, carrier = [0]*len(s.bones), list(range(len(s.bones)))                                   # creature/live.py, laid
    for c, bone in enumerate(d.pin_bone): last[bone] = c+1
    for i, up in enumerate(s.parent):
        if not last[i] and up >= 0: last[i], carrier[i] = last[up], carrier[up]
    rest = np.array([b[2] for b in rig.bones], float); assert len(s.bones) <= 40; return v, f, slot[last], s.heads-s.heads[carrier]-rest, float(v[:, 1].max())
GOAL = {"fall": 0, "fall ahead": 0, "lie down": 1, "get up": 2, "walk": 3, "hop": 3}
def goal(m): return 3 if m.startswith("walk") else GOAL[m]
WORDS = {"fall": "roll back", "fall ahead": "roll ahead", "lie down": "lie down", "get up": "get up", "walk": "walk", "hop": "hop"}
KIND = {"Person": "person", "Cartoon-fox": "person", "Cartoon-hare": "person", "Theropod": "theropod", "Hen": "bird", "Frog": "frog", "Horse": "horse"}
def identity(name, motion):
    """The motion's own token: what was drawn, and the kind of body it was drawn for."""
    kind = KIND.get(name, "quadruped"); return IDENTITIES.index(("land" if kind == "frog" and motion == "fall" else WORDS.get(motion, motion))+f" ({kind})")
NAMES = [n for n in LAYOUT["slots"] if pathlib.Path(f"forces_{n}.npz").exists()]
def cards(laid):
    """The other network cards, each a file of its own beside the board (net_<name>.txt), and how each begins at the end of board.bin."""
    from nets import NETS
    done = []
    for net, card in NETS.items():
        whole = [f"mind_{net}", *([f"mind_{net}_back", f"adam_{net}"] if card.learns else [])]
        if net == "herd" or not all((pathlib.Path("chips")/k/"chip.pickle").exists() for k in whole): continue
        w = card.fresh(); lines.clear(); lines.append(f"net {net} {int(card.learns)}"); lines.append(f"weights {len(w)} "+" ".join(f"{n} {v.size}" for n, v in w.items())+f" {put(np.concatenate([v.ravel() for v in w.values()]))}")
        for which in whole: chip(which)
        for at in laid:
            for which in whole[:2]: own = [n for n in named[which] if n in at]; lines.append(f"{len(own)} "+" ".join(f"{named[which][n]} {at[n]}" for n in own))
        open(f"net_{net}.txt", "w").write("\n".join(lines)+"\n"); done.append(net)
    print("network cards:", "herd", *done)
if __name__ == "__main__" and sys.argv[1:] == ["cards"]:                         # only the cards, onto a board that is there: a card was baked and the bodies are as they were
    kept = json.load(open("board_laid.json")); blob.append(np.fromfile("board.bin")[:kept["room"]]); room = kept["room"]; assert blob[0].size == room; cards(kept["laid"]); np.concatenate(blob).tofile("board.bin")
elif __name__ == "__main__":
    w = fresh(); lines.append(f"weights {len(w)} "+" ".join(f"{n} {v.size}" for n, v in w.items())+f" {put(np.concatenate([v.ravel() for v in w.values()]))}"); lines.append(f"wants {len(WANTS)} "+" ".join(WANTS))
    lines.append(f"identities {len(IDENTITIES)} "+" ".join(i.replace(" ", "-") for i in IDENTITIES))
    CHIPS = "mind", "will", "move", "loss", "swing", "pose", "mind_back", "will_back", "move_back"; keeps = begins(NAMES[0], fitted(kin.kin(NAMES[0]), NAMES[0])[1]); lines.append(f"keeps {len(KEEPS)} "+" ".join(f"{k} {keeps[k].size}" for k in KEEPS))
    for which in ("adam", *CHIPS): chip(which)
    laid = []; lines.append(f"animals {len(NAMES)} {SLOTS} {POINTS}")
    for a in NAMES:
        d = kin.kin(a); c, s = fitted(d, a); at = {n: put(v) for n, v in c.items()}; z = np.load(f"forces_{a}.npz"); v, f, last, local, high = mesh(a)
        lines.append(f"{a} {d.sample/2!r} {float(d.tall)!r} {float(c['weight'][0])!r} {float(c['stands'][0])!r} {put(d.skeleton.heads[0])} {at['peak']} {put(v)} {len(v)} {v.shape[1]} {put(f)} {f.size} {len(last)} {put(last)} {put(local)} {high!r}")
        laid.append(at); k = begins(a, s); lines.append(str(put(np.concatenate([np.ravel(k[x]) for x in KEEPS]))))
        for which in CHIPS: own = [n for n in named[which] if n in at]; lines.append(f"{len(own)} "+" ".join(f"{named[which][n]} {at[n]}" for n in own))
        motions = sorted({k.split("/")[0] for k in z.files}, key=lambda m: (goal(m), m)); lines.append(f"examples {len(motions)}"); lay = {"q": "q", "torque": "torque", "contact_n": "contact_n", "v": "v"}
        for m in motions: lines.append(f"{m.replace(' ', '-')} {goal(m)} {identity(a, m)} {int(not m.startswith('walk'))} {len(z[m+'/q'])} {float(z[m+'/seconds'])!r} "+" ".join(str(put(np.array([spread(k, r, s) for r in z[f'{m}/{k}']]) if k in lay else z[f"{m}/{k}"])) for k in ("q", "hips", "turn", "v", "torque", "contact_n", "goes")))
    open("board.txt", "w").write("\n".join(lines)+"\n"); json.dump({"room": room, "laid": laid}, open("board_laid.json", "w")); cards(laid); np.concatenate(blob).tofile("board.bin"); print("board:", NAMES, "%.0f MB" % (room*8e-6))

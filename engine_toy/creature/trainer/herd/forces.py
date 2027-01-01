"""The pose library worked back into forces, for the mirror neurons: each motion's signals and the effort that goes with them, in the shared chip's places.

A pose says where a body is and when. What a drive must do for that is found by our own law (creature/law.py): M a + what gravity and the turning load, less
what the ground gives wherever the body touches it, as good as the friction cone lets it. What no push of the ground can pay for is how far the shape is from a
thing a body can do, and is told.   forces.py <animal>   writes forces_<animal>.npz"""
from cards import *
from creature.skeleton import rotation_vector
from motions import _euler
NEAR = .05                                                                   # a point this near the ground, of the height of its weight, can be pushed on
MOMENTS = 96; WAVES = {"walk": 7}; ONCE = 22                                 # how many waves a cycle is smoothed to; a motion done once is taken there and back as one cycle
def smooth(rows, many, seconds, keep):
    """A cycle's keys as a few harmonics: (value, rate, rate of that) at `many` even moments."""
    n = len(rows); f = np.fft.rfft(rows.reshape(n, -1), axis=0)/n; f[keep:] = 0; w = 2*np.pi*np.arange(len(f))/seconds; t = np.arange(many)*seconds/many
    wave = np.exp(1j*np.outer(t, w)); twice = np.r_[1., np.full(len(f)-1, 2.)][:, None]
    if n % 2 == 0: twice[-1] = 1.
    return [((wave*(1j*w)**k)@(f*twice)).real.reshape(many, *rows.shape[1:]) for k in range(3)]
def once(rows, seconds):
    """A motion that is done once, still at both ends."""
    return [a[:MOMENTS] for a in smooth(np.concatenate([rows, rows[-2:0:-1]]), 2*(MOMENTS-1), 2*seconds, ONCE)]
class Look(body_law.NumPy):
    """NumPy, remembering what it was asked to solve."""
    asked = []
    @staticmethod
    def solve(a, b): Look.asked.append((a, b)); return np.linalg.solve(a, b)
def moment(d, x, dt): Look.asked = []; call(Look, d, x, dt, powered=0.); return Look.asked[0][0], -Look.asked[0][1], Look.asked[-1][1].T
def ground(lack, J6, mu, rounds=4000):
    """The pushes inside the cone that come nearest to paying what the root lacks."""
    p = J6.shape[0]//3; A = J6.T; f = look = np.zeros(3*p); m = 1.
    if not p: return f
    much = np.linalg.norm(A, 2)**2; pace = .95/much                         # in the body's own measure: an elephant's newtons are not a frog's
    for k_ in range(rounds):
        g = (look-pace*(A.T@(A@look-lack)+1e-7*much*look)).reshape(p, 3); normal = np.maximum(g[:, 1], 0); slip = np.hypot(g[:, 0], g[:, 2])+1e-12; grip = np.minimum(1, mu*normal/slip)
        new = np.stack([g[:, 0]*grip, normal, g[:, 2]*grip], 1).ravel(); k = .5*(1+(1+4*m*m)**.5); far = np.abs(new-f).max(); look, f, m = new+(m-1)/k*(new-f), new, k
        if k_ > 50 and far < 1e-7*max(np.abs(f).max(), 1e-12): break
    return f
def spots(d, x):
    """Where each point of contact is."""
    frame, pivot, _ = places(body_law.NumPy, d.plan, d.constants, x["q"], x["hips"], x["turn"], x["v"]); b = d.plan["contact"]
    return pivot[b]+np.einsum("bij,bj->bi", frame[b], d.constants["touch"])-d.constants["touch_radius"][:, None]*d.constants["up"]
def worked(name):
    d = kin.kin(name); z = np.load(f"poses_{name}.npz"); k = d.constants; dt = d.sample/2; out = {}; weight = d.mass.sum()*9.81; size = np.r_[np.full(3, 1/weight), np.full(3, 1/(weight*d.tall))]
    bone = [d.skeleton.bones[d.skeleton.pins[d.pins[b-1]].bone].name if b else '' for b in d.plan['contact']]; stout = [i for i, b in enumerate(bone) if b.split(' ')[0].split('.')[0] not in ('Snout', 'Trunk', 'Tail', 'Ear', 'Nose')]; feet = sorted({i for f in d.feet for i in f[3]})      # nobody stands on a trunk, a tail or an ear
    for motion in sorted({a.split("/")[0] for a in z.files}):
        T = float(z[motion+"/seconds"]); cycle = motion in WAVES; goes = z[motion+"/goes"]/T if cycle else np.zeros(3); h = T/MOMENTS if cycle else T/(MOMENTS-1)
        q, root = z[motion+"/angles"][:, d.pins], z[motion+"/root"]; r = np.array([rotation_vector(t) for t in z[motion+"/turn"]]) if cycle else z[motion+"/nod"]
        (q, qd, qdd), (root, rd, rdd), (r, _, _) = (smooth(a, MOMENTS, T, WAVES[motion]) if cycle else once(a, T) for a in (q, root, r))
        turn = np.array([(lambda a: dynamics.axis_rotation(v/a if a > 1e-9 else np.array([1., 0, 0]), a))(np.linalg.norm(v)) if cycle else _euler(v) for v in r])
        at = lambda i: i % MOMENTS if cycle else min(max(i, 0), MOMENTS-1)
        spin = np.array([rotation_vector(turn[at(i+1)]@turn[at(i-1)].T)/(h*((at(i+1)-at(i-1)) % MOMENTS or 2)) for i in range(MOMENTS)]); spun = np.array([(spin[at(i+1)]-spin[at(i-1)])/(h*((at(i+1)-at(i-1)) % MOMENTS or 2)) for i in range(MOMENTS)])
        q = np.clip(q, k["lower"]+1e-6, k["upper"]-1e-6); rd = rd+goes; x = given(d); rows = {a: [] for a in ("hips", "torque", "want", "contact_n", "lack")}
        for i in range(MOMENTS):
            x.update(q=q[i], hips=root[i], turn=turn[i], v=np.r_[rd[i], spin[i], qd[i]]); M, load, J = moment(d, x, dt); high = spots(d, x)[:, 1]-d.skeleton.floor; low = high[feet if cycle else stout].min(); low = low if cycle or low < .04*d.tall else 0.; x["hips"] = root[i]-[0, low, 0]
            bears = np.flatnonzero(high-low < NEAR*d.tall); rows_ = np.ravel([[3*b, 3*b+1, 3*b+2] for b in bears]).astype(int); Jc = J[rows_]
            need = M@np.r_[rdd[i], spun[i], qdd[i]]+load; f = ground(need[:6]*size, Jc[:, :6]*size, k["friction"]); tau = need[6:]-Jc[:, 6:].T@f
            c = np.zeros(len(d.contact_n)); c[bears] = f.reshape(-1, 3)[:, 1]; held = np.clip(tau, -k["peak"], k["peak"])
            for a, v in zip(rows, (x["hips"], held, q[i]+(held+k["damping"]*qd[i])/k["stiffness"], c, np.r_[np.linalg.norm(need[:6]*size-Jc[:, :6].T@f*size), np.mean(np.abs(tau) > k["peak"])])): rows[a].append(v)
        rows = {a: np.array(v) for a, v in rows.items()}; lack = rows["lack"]
        out |= {f"{motion}/{a}": v for a, v in {**rows, "q": q, "turn": turn, "v": np.c_[rd, spin, qd], "seconds": np.array(T), "goes": z[motion+"/goes"]}.items()}
        print(f"{name:13s}{motion:11s} unpaid by the ground {np.median(lack[:,0]):.3f} of its weight (worst {lack[:,0].max():.2f}); effort {np.sqrt(np.mean((rows['torque']/k['peak'])**2)):.2f} of peak, over it {lack[:,1].mean():.1%}; carries {rows['contact_n'].sum(1).mean()/weight:.2f}", flush=True)
    return out
def call(xp, d, x, dt, powered=1.):
    k = {a[2:]: v for a, v in x.items() if a.startswith("k_")}; s = {a[2:]: v for a, v in x.items() if a.startswith("s_")}
    return body_law.tick(xp, d.plan, k, x["q"], x["hips"], x["turn"], x["v"], x["want"], powered, s, dt)
if __name__ == "__main__": np.savez("forces_"+sys.argv[1]+".npz", **worked(sys.argv[1]))

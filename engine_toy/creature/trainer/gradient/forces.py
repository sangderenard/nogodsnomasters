"""The motion examples (creature/motion_examples.py) worked back into forces, for the mirror neurons.

An example says where a body is and when. What a drive must do for that is found by our own law: M a + what gravity and the turning load,
less what the ground gives under the feet that hold, as good as the friction cone lets it. What no push of the ground can pay for is how far
the shape is from a thing a body can do, and is told. Out comes each tick's signals and the effort that goes with them: forces.npz."""
from body import *
from creature.skeleton import rotation_vector
EXAMPLES = pathlib.Path(os.environ["EXAMPLES"]); MOTIONS = "walk", "walk slowly", "walk backwards"; MOMENTS, SMOOTH = 96, 7

def smooth(rows, many, seconds):
    """A cycle's keys as a few harmonics: (value, rate, rate of that) at `many` even moments."""
    n = len(rows); f = np.fft.rfft(rows.reshape(n, -1), axis=0)/n; f[SMOOTH:] = 0; w = 2*np.pi*np.arange(len(f))/seconds; t = np.arange(many)*seconds/many
    wave = np.exp(1j*np.outer(t, w)); twice = np.r_[1., np.full(len(f)-1, 2.)][:, None]
    return [((wave*(1j*w)**k)@(f*twice)).real.reshape(many, *rows.shape[1:]) for k in range(3)]

class Look(law.NumPy):
    """NumPy, remembering what it was asked to solve."""
    asked = []
    @staticmethod
    def solve(a, b): Look.asked.append((a, b)); return np.linalg.solve(a, b)

def moment(d, x, dt):
    Look.asked = []; call(Look, d, x, dt, powered=0.); return Look.asked[0][0], -Look.asked[0][1], Look.asked[-1][1].T

def ground(lack, J6, mu, weight, rounds=4000):
    """The pushes inside the cone that come nearest to paying what the root lacks."""
    p = J6.shape[0]//3; A = J6.T; f = look = np.zeros(3*p); pace = 1/max(np.linalg.norm(A, 2)**2, 1e-12)*.95; m = 1.
    for _ in range(rounds):
        g = (look-pace*(A.T@(A@look-lack)+1e-9*look)).reshape(p, 3); normal = np.maximum(g[:, 1], 0); slip = np.hypot(g[:, 0], g[:, 2])+1e-12; grip = np.minimum(1, mu*normal/slip)
        new = np.stack([g[:, 0]*grip, normal, g[:, 2]*grip], 1).ravel(); k = .5*(1+(1+4*m*m)**.5); look, f, m = new+(m-1)/k*(new-f), new, k
    return f

def worked(name):
    d = animal(name); z = np.load(EXAMPLES/f"{name.lower()}.npz"); k = d.constants; n, dt = len(d.pins), d.sample/2; out = {}; weight = d.mass.sum()*9.81; size = np.r_[np.full(3, 1/weight), np.full(3, 1/(weight*d.tall))]
    feet = sorted({i for f in d.feet for i in f[3]})
    for motion in MOTIONS:
        T = float(z[motion+"/seconds"]); q, qd, qdd = smooth(z[motion+"/angles"][:, d.pins], MOMENTS, T); root, rd, rdd = smooth(z[motion+"/root"], MOMENTS, T); tv = np.array([rotation_vector(t) for t in z[motion+"/turn"]]); r, _, _ = smooth(tv, MOMENTS, T)
        angle = np.linalg.norm(r, axis=1); turn = np.array([dynamics.axis_rotation(v/a if a > 1e-9 else np.array([1., 0, 0]), a) for v, a in zip(r, angle)]); h = T/MOMENTS
        spin = np.array([rotation_vector(turn[(i+1) % MOMENTS]@turn[i-1].T) for i in range(MOMENTS)])/(2*h); spun = (np.roll(spin, -1, 0)-np.roll(spin, 1, 0))/(2*h)
        rd = rd+z[motion+"/goes"]/T; q = np.clip(q, k["lower"]+1e-6, k["upper"]-1e-6); x = given(d); rows = {a: [] for a in ("hips", "torque", "want", "contact_n", "lack")}
        for i in range(MOMENTS):
            x.update(q=q[i], hips=root[i], turn=turn[i], v=np.r_[rd[i], spin[i], qd[i]])
            frame_low = []; M, load, J = moment(d, x, dt)
            # where the soles are, from the law's own frames: the lowest stands on the floor
            at = spots(d, x); low = at[feet, 1].min()-d.skeleton.floor; x["hips"] = root[i]-[0, low, 0]
            bears = [f for f in feet if at[f, 1]-d.skeleton.floor-low < .012*d.tall]; rows_ = np.ravel([[3*b, 3*b+1, 3*b+2] for b in bears]); Jc = J[rows_]
            need = M@np.r_[rdd[i], spun[i], qdd[i]]+load; f = ground(need[:6]*size, Jc[:, :6]*size, k["friction"], weight); tau = need[6:]-Jc[:, 6:].T@f
            c = np.zeros(len(d.contact_n)); c[bears] = f.reshape(-1, 3)[:, 1]; held = np.clip(tau, -k["peak"], k["peak"])
            for a, v in zip(rows, (x["hips"], held, q[i]+(held+k["damping"]*qd[i])/k["stiffness"], c, np.r_[np.linalg.norm(need[:6]*size-Jc[:, :6].T@f*size), np.abs(tau/k["peak"]).max(), np.mean(np.abs(tau) > k["peak"])])): rows[a].append(v)
        rows = {a: np.array(v) for a, v in rows.items()}; lack = rows["lack"]
        out |= {f"{motion}/{a}": v for a, v in {**rows, "q": q, "turn": turn, "v": np.c_[rd, spin, qd], "seconds": np.array(T), "goes": z[motion+"/goes"]}.items()}
        print(f"{name:6s}{motion:16s} the ground cannot pay {np.median(lack[:,0]):.3f} of its weight (worst {lack[:,0].max():.3f}); effort {np.sqrt(np.mean((rows['torque']/k['peak'])**2)):.3f} of peak, over it {lack[:,2].mean():.1%} of the time; carries {rows['contact_n'].sum(1).mean()/weight:.2f} of its weight", flush=True)
    return out

def spots(d, x):
    """Where each point of contact is."""
    from cards import places
    frame, pivot, _ = places(law.NumPy, d.plan, d.constants, x["q"], x["hips"], x["turn"], x["v"]); b = d.plan["contact"]
    return pivot[b]+np.einsum("bij,bj->bi", frame[b], d.constants["touch"])-d.constants["touch_radius"][:, None]*d.constants["up"]

if __name__ == "__main__":
    name = sys.argv[1]; np.savez("forces_"+name+".npz", **worked(name))

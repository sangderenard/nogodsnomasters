"""The creatures' own control step as one tensor law, so that it has a reverse: what creature/live.py does on the first of every pair of ticks.

    feel     where the weight is and is going, what holds it up, which way it faces                       (live.FEEL, SHARE)
    settle   the shake's compensation, over a window of where every node was                                  (resonance.settling, its own text)
    ease     how calm the ears are, and from that every joint's tension and how far the knees bend           (instinct.EASES)
    step     how near the precipice it is, which foot goes, when, where and along what curve: two urges, and the leap   (aware.py)
    solve    one sum of forces for the whole body, within what motors, stops and friction allow              (whole.py)

Nothing here is a law of its own: every line is the kernel's of that name, its loops as sums and its ifs as masks, and hold.py holds it to those
kernels, compiled, on real animals. The one thing said another way is the solve's factor: the sum is a small matrix beside many footholds, so it is
taken apart by blocks (Woodbury), which is the same answer.

`asks` is what the network steers it by (cards.py): all of it at nothing is the control step as it was written.
"""
import numpy as np
from creature import aware, counterweight, crouch, dynamics, instinct, law as body_law, mindful, resonance, righting, tranquil, whole

G, FEET, AT, KEPT = body_law.GRAVITY, aware.FEET, whole.AT, instinct.KEPT
STRICT, RHO, EASY, ROUNDS, MANY = 40., .5, .02, whole.ROUNDS, 72.                  # whole.text; `MANY`: the pins live.ROOM has, which the torques' cost is shared over
#: a row of the shake's memory and of the ears', how many rows back each looks
HIST, FELT = instinct.ROWS, instinct.FELT
#: the dials the steering turns up from nothing, at what steer.py (live.DIALS) turns them on to
SLACK, LETS = .6, aware.LETS


def yes(xp, d): return xp.where(d > 0., 1.+0.*d, 0.*d)
def no(xp, d): return 1.-yes(xp, d)
def pick(m, a, b): return m*a+(1.-m)*b
def most(xp, a, b): return pick(yes(xp, a-b), a, b)
def least(xp, a, b): return pick(yes(xp, b-a), a, b)
def within(xp, x, lo, hi): return least(xp, most(xp, x, lo), hi)
def same(xp, a, b): return yes(xp, .25-(a-b)*(a-b))                                # two whole numbers
def first(xp, c, x, axis_rows):
    """For every row of x (r, k): a 1 at its greatest, the first of them if some are alike."""
    top = xp.max(x, axis=1).reshape(axis_rows, 1); at = 1.-yes(xp, top-x)
    return at*(1.-yes(xp, at@c["earlier_%d" % x.shape[1]]))
def size(x): return (x+1e-24).sqrt()


def motion(xp, plan, c, s):
    """law.tick's own first lines: frames, levers, the mass matrix and the load."""
    n = c["lower"].shape[0]; up, v, hips = c["up"], s["v"], s["hips"]; carry = body_law.carry
    frame, pivot, spin, bend, rush, axes = s["turn"].reshape(1, 3, 3), hips.reshape(1, 3), v[3:6].reshape(1, 3), c["zero"].reshape(1, 3), c["zero"].reshape(1, 3), []
    for rows, before in plan["levels"]:
        R = frame[before]; axis = carry(xp, R, c["axis"][rows]); arm = carry(xp, R, c["offset"][rows]); w, a = spin[before], bend[before]; turned = axis*v[6:][rows].reshape(-1, 1); axes.append(axis)
        pivot = xp.concatenate([pivot, pivot[before]+arm]); rush = xp.concatenate([rush, rush[before]+xp.cross(a, arm)+xp.cross(w, xp.cross(w, arm))]); bend = xp.concatenate([bend, a+xp.cross(w, turned)])
        spin = xp.concatenate([spin, w+turned]); frame = xp.concatenate([frame, xp.einsum("bij,bjk->bik", R, body_law.rotations(xp, c["axis"][rows], s["q"][rows]))])
    axes, pins_at, f = xp.concatenate(axes), pivot[1:], 6+n
    def moves(points, carries):
        m = points.shape[0]; d = points-hips.reshape(1, 3); about = xp.cross(c["eye"].reshape(1, 3, 3)+0.*d.reshape(m, 1, 3), d.reshape(m, 1, 3)+0.*c["eye"].reshape(1, 3, 3))
        arms = points.reshape(m, 1, 3)-pins_at.reshape(1, n, 3); pinned = xp.cross(axes.reshape(1, n, 3)+0.*arms, arms)*carries.reshape(m, n, 1)
        return xp.concatenate([c["eye"].reshape(1, 3, 3)+0.*about, about, pinned], 1).swapaxes(1, 2)                                     # (points, 3, freedoms)
    def thrown(r, at):
        """What the speeds alone do to a point `r` from its joint."""
        w = spin[at]; return rush[at]+xp.cross(bend[at], r)+xp.cross(w, xp.cross(w, r))
    body, touch = plan["body"], plan["contact"]; R = frame[body]; reach = carry(xp, R, c["com"]); com = pivot[body]+reach; m, p = com.shape[0], c["touch"].shape[0]
    inertia = xp.einsum("bij,bkj->bik", xp.einsum("bij,bjk->bik", R, c["tensor"]), R); jv = moves(com, c["carries"]); none = 0.*c["carries"][:, :3].reshape(m, 3, 1)+c["zero"].reshape(1, 1, 3)
    jw = xp.concatenate([none, c["eye"].reshape(1, 3, 3)+none, axes.reshape(1, n, 3)*c["carries"].reshape(m, n, 1)], 1).swapaxes(1, 2); weighted = jv*c["mass"].reshape(m, 1, 1); turned = xp.einsum("bij,bjk->bik", inertia, jw)
    matrix = weighted.reshape(3*m, f).swapaxes(0, 1)@jv.reshape(3*m, f)+turned.reshape(3*m, f).swapaxes(0, 1)@jw.reshape(3*m, f); w, sway = spin[body], thrown(reach, body)
    load = (sway+G*up).reshape(1, 3*m)@weighted.reshape(3*m, f)+(carry(xp, inertia, bend[body])+xp.cross(w, carry(xp, inertia, w))).reshape(1, 3*m)@jw.reshape(3*m, f)
    arm = carry(xp, frame[touch], c["touch"])-c["touch_radius"].reshape(p, 1)*up; spots = pivot[touch]+arm
    return dict(n=n, m=m, p=p, f=f, frame=frame, pivot=pivot, spin=spin, bend=bend, axes=axes, pins_at=pins_at, com=com, jv=jv, jw=jw, turned=turned, matrix=matrix, load=load.reshape(f), sway=sway, spots=spots,
                jt=moves(spots, c["touch_carries"]), slid=thrown(arm, touch), total=c["mass"].sum().reshape(1))


def feel(xp, c, o, s, dt):
    """`now`: the weight's place, which way it faces, what the feet stand on."""
    p, spots, n_ = o["p"], o["spots"], s["contact_n"]; w = ((c["mass"].reshape(1, o["m"])@o["com"])/o["total"]).reshape(3); turn = s["turn"]; yaw = (turn[0, 2:3]*turn[0, 2:3]+turn[2, 2:3]*turn[2, 2:3]+1e-12).sqrt(); sn, cs = turn[0, 2:3]/yaw, turn[2, 2:3]/yaw
    felt = o["total"]/60.; borne, footed = n_.sum().reshape(1), (n_*c["role"]).sum().reshape(1); stands = no(xp, felt-footed)*no(xp, .6*borne-footed); y = spots[:, 1]
    ground = -1.*xp.max(pick(yes(xp, n_-felt), -1.*y, -1e6+0.*y).reshape(1, p), axis=1).reshape(1); gone = c["goal_share"].reshape(1, p)@spots; st = c["stance_at"]
    goal = xp.concatenate([gone[0, 0:1]+cs*st[0:1]+sn*st[2:3], gone[0, 2:3]-sn*st[0:1]+cs*st[2:3]])
    return dict(w=w, sn=sn, cs=cs, borne=borne, stands=stands, ground=ground, goal=goal, near=c["is_point"]*yes(xp, ground+righting.NEAR*c["tall"]-y))


def settle(xp, plan, c, o, s, now, hist):
    """(what settles its shake, the newest row of the window): resonance.settling where it has seen enough and stands. `hist`: the rows before."""
    row = xp.concatenate([*(o["ghosts"][:, i] for i in range(3)), s["said"], s["known"], s["q"]]); on = yes(xp, s["seen"]+1.-(HIST+.5))*now["stands"]
    seen = on*xp.concatenate([hist, row.reshape(1, row.shape[0])])+(1.-on)*c["calm_still"]; load = most(xp, s["contact_n"], 0.); load = load/most(xp, load.sum().reshape(1), c["heavy"]); none = 0.*s["q"].reshape(1, o["n"])
    k = {a[5:]: v for a, v in c.items() if a.startswith("calm_") and a != "calm_still"}
    return on*resonance.settling(seen, axes=o["axes"], pins_at=o["pins_at"], nodes_at=o["ghosts"], spots=o["spots"], root=s["hips"].reshape(1, 3), spot_carries=c["touch_carries"], load=load.reshape(o["p"], 1), stiffness=none, damping=none, **k).reshape(o["n"]), row


def ease(xp, c, o, s, felt, asks, dt):
    """(tension, how far down, the ears' alarm, the memories after). `felt`: the ears' rows before this one."""
    pair, beat, peak = 2.*dt, c["beat"], c["peak"]; n = o["n"]; head = c["ears"]@o["frame"].reshape(n+1, 9); at = (c["ears"]@o["pivot"]).reshape(1, 3)+c["ear_at"]@head.reshape(3, 3).swapaxes(0, 1)
    row = xp.concatenate([head.reshape(9), at.reshape(6)]); rows = xp.concatenate([felt, row.reshape(1, FELT)]); heard = yes(xp, s["listened"]+1.-(KEPT-.5))
    bent = (c["bends"]@rows[:, 9:]).reshape(2, 3); shoved = (bent*bent).sum(1); push = most(xp, shoved[0:1], shoved[1:2])/(pair*pair*pair*pair*G*G)
    means = c["means"]@rows[:, :9]; off = means[0].reshape(3, 3)@means[1].reshape(3, 3).swapaxes(0, 1)-c["eye"]; turned = .5*(off*off).sum().reshape(1)*(beat*beat/(pair*pair))
    quiet = heard/(1.+push*(1./tranquil.PUSH**2)+turned*(1./tranquil.TURN**2)); alarm = heard*(1.-quiet); was = s["calm"]; quiet = pick(heard, quiet, was)
    calm = was+(quiet-was)*least(xp, pair/beat/pick(yes(xp, quiet-was), tranquil.SETTLES+0.*was, tranquil.WAKES+0.*was), 1.)
    pull = s["torque"]/peak; pushing = least(xp, size(pull*pull)/tranquil.HARD, 1.)*calm; used = s["used"]+pair/beat*(pushing*(1.-s["used"])/tranquil.BUILDS-s["used"]/tranquil.LEAKS)
    gave = most(xp, s["gave"]*(-1.*pair/beat/tranquil.MINDS).exp(), within(xp, -1.*pull*s["v"][6:]*beat/tranquil.GIVES, 0., 1.))
    goes, low = 1.-calm, s["low"]; low = low+(goes-low)*least(xp, pair/beat*pick(yes(xp, goes-low), 1./crouch.DOWN+0.*low, 1./crouch.UP+0.*low), 1.)
    gives = xp.max(c["ease_reach"]*gave.reshape(1, n), axis=1).reshape(n); braced = asks["brace"]*(1.-calm)*c["ease_out"]+asks["yields"]*gives
    return most(xp, 1.-asks["slack"]*SLACK*calm*(1.-used)+braced, .05), low, alarm, dict(listened=s["listened"]+1., calm=calm, low=low, used=used, gave=gave), row


def feet(xp, c, o, s, now, drift):
    """Where every foot is and what it bears (aware.FOOTING), and how near the precipice the weight is (aware.PAST)."""
    p, spots, tall, n_ = o["p"], o["spots"], c["tall"], s["contact_n"]; of = c["foot_points"]; touched = yes(xp, n_-.02*now["borne"]).reshape(p, 1)
    at = (of@spots)*c["foot_each"]; on = yes(xp, (of@touched).reshape(FEET)-.5)*c["is_foot"]; bears = (of@most(xp, n_, 0.).reshape(p, 1)).reshape(FEET); stood = on.sum().reshape(1)
    w = (G/tall).sqrt(); h = xp.concatenate([now["w"][0:1]+drift[0:1]/w, now["w"][2:3]+drift[2:3]/w]); round_, flat = c["around"], spots@c["floor_of"]
    counts = (c["is_foot"]*pick(yes(xp, stood-.5), on, 1.+0.*on)).reshape(1, FEET)@of; reach = xp.max((round_@flat.swapaxes(0, 1))*counts-1e6*(1.-counts), axis=1)
    over = (round_@h.reshape(2, 1)).reshape(24)-reach; past = xp.max(over.reshape(1, 24), axis=1).reshape(1); calm = xp.max(((round_@now["goal"].reshape(2, 1)).reshape(24)-reach).reshape(1, 24), axis=1).reshape(1)
    near = within(xp, 1.+past/most(xp, -1.*calm, .02*tall), 0., 4.)
    return dict(at=at, on=on, bears=bears, stood=stood, h=h, w=w, past=past, near=near, frames=c["foot_bone"]@o["frame"].reshape(o["n"]+1, 9), roots=c["leg_root"]@o["pivot"])


def one(c, xp, which): return same(xp, c["numbers"], which)                         # a foot's number as a 1 in its place


def goals(xp, c, o, now, F, drift, stride, other, rest, k):
    """Where each foot would go, and what that would cost (aware.GOALS): (where, x and z; cost)."""
    tall, beat, p = c["tall"], c["beat"], o["p"]; flat = spots = o["spots"]@c["floor_of"]; at = F["at"]@c["floor_of"]; h = F["h"].reshape(1, 2); flies = yes(xp, stride[1:2]-.5); col = lambda i: k[:, i]
    mine, lent = flies*one(c, xp, stride[1:2]), one(c, xp, other[1:2])*c["is_foot"]; left = most(xp, col(0)*beat-mine*stride[2:3], 0.); bears = most(xp, flies*rest+(1.-flies)*F["on"], lent)
    of = c["foot_points"].swapaxes(0, 1); moved = flat+(of@lent.reshape(FEET, 1))*(other[8:10].reshape(1, 2)-of@at); d = moved-h; gap = (d*d).sum(1).reshape(1, p); ok = yes(xp, (of@bears.reshape(FEET, 1)).reshape(1, p)-.5)*(1.-c["foot_points"])
    gap = ok*gap+1e9*(1.-ok); hold = first(xp, c, -1.*gap, FEET)*yes(xp, 1e9-1.-gap); has = hold.sum(1).reshape(FEET, 1); here = hold@moved+(1.-has)*h
    e = (h-here)*(F["w"]*left).exp().reshape(FEET, 1); long = most(xp, size((e*e).sum(1)), 1e-9); aim = here+e*(1.+col(2)*tall/long).reshape(FEET, 1)
    root = F["roots"]@c["floor_of"]+left.reshape(FEET, 1)*(drift.reshape(1, 3)@c["floor_of"]); away = aim-root; side = c["foot_side"]; cs, sn = now["cs"], now["sn"]; inward = side*most(xp, -1.*side*(away[:, 0]*cs-away[:, 1]*sn), 0.)
    away = away+inward.reshape(FEET, 1)*xp.concatenate([cs, -1.*sn]).reshape(1, 2); wide = most(xp, size((away*away).sum(1)), 1e-9); keep = least(xp, aware.REACH*tall/wide, 1.); end = root+keep.reshape(FEET, 1)*away; real = c["is_foot"].reshape(FEET, 1)
    goal = (at+col(12).reshape(FEET, 1)*(end-at))*real; far = lambda x: size((x*x).sum(1)); cost = col(3)*keep*wide+far(end-at)+col(8)*far(aim-end)+col(9)*far(h-at)-col(15)*tall*F["bears"]/(c["is_foot"]*F["bears"]+1e-12).sum()
    can = c["has_leg"]*has.reshape(FEET)*(1.-most(xp, one(c, xp, other[1:2]), yes(xp, stride[27:28]-.5)*one(c, xp, other[26:27]))); return goal, can*cost+1e6*(1.-can)


def decide(xp, c, o, F, stride, other, leap, rest, k, cost):
    """Whether a foot goes now, and which (aware.DECIDE)."""
    beat, pair = c["beat"], c["pair"]; asked = yes(xp, stride[0:1]); foot = stride[1:2]*asked; flies = yes(xp, foot-.5); wait = stride[3:4]-pair; chosen = first(xp, c, -1.*cost.reshape(1, FEET), 1).reshape(FEET)*yes(xp, 1e6-cost); best = -1.*xp.max((-1.*cost).reshape(1, FEET), axis=1).reshape(1)
    which = (chosen*c["numbers"]).sum().reshape(1); legs = c["has_leg"]; edge = -1.*xp.max((-1.*pick(legs, k[:, 4], 1e6+0.*legs)).reshape(1, FEET), axis=1).reshape(1); eases = yes(xp, stride[27:28]-.5)
    feels = most(xp, F["near"], leap[9:10]*(1.-eases)); free = no(xp, leap[1:2]-.5)*no(xp, leap[11:12]-.5)*most(xp, no(xp, leap[3:4]-.5), eases); busy = yes(xp, other[1:2]-.5); waits = (chosen*k[:, 13]).sum().reshape(1)
    goes = free*asked*(1.-same(xp, which, other[1:2]))*(1.-flies)*no(xp, wait)*yes(xp, 1e5-best)*yes(xp, 1e5-F["past"])*no(xp, edge-feels)*most(xp, 1.-busy, (1.-eases)*no(xp, waits-other[19:20]))
    foot = pick(goes, which, foot); it = one(c, xp, foot); borne = (c["is_foot"]*F["bears"]).sum().reshape(1)+1e-12; loaded = least(xp, 2.*(it*F["bears"]).sum().reshape(1)/borne, 1.); own = it.reshape(1, FEET)
    time = pick(goes, -1.*(it*k[:, 11]).sum().reshape(1)*beat*loaded, stride[2:3]); start = pick(goes, (own@F["at"]).reshape(3), stride[5:8]); frame = pick(goes, (own@F["frames"]).reshape(9), stride[10:19])
    return xp.concatenate([stride[0:1], foot, time, wait, stride[4:5]+goes, start, stride[8:10], frame, stride[19:26], which, stride[27:40]]), pick(goes, F["on"]*(1.-it), rest)


def plan(xp, c, o, now, F, drift, stride, k, goal, brace, q, stand):
    """The step's clock, its push off and its landing (aware.PLAN)."""
    beat, pair, tall = c["beat"], c["pair"], c["tall"]; ground = pick(yes(xp, 1e5-now["ground"]), now["ground"], 0.*now["ground"]); foot = stride[1:2]; flies = yes(xp, foot-.5); it = one(c, xp, foot).reshape(1, FEET); mine = (it@k).reshape(16); time = stride[2:3]+flies*pair
    lasts = mine[0:1]*beat; t = time/lasts; aims = flies*yes(xp, .75-t); to = (it@goal).reshape(2); aim = pick(aims, to, stride[8:10]); borne = (c["is_foot"]*F["bears"]).sum().reshape(1)+1e-12; kept = 1.-(it.reshape(FEET)*F["bears"]).sum().reshape(1)/borne
    left = most(xp, pair-time, .35*mine[11:12]*beat+pair); reach = lasts+(tall/G).sqrt(); weight = o["total"]*G; w = now["w"]; strong = mine[10:11]
    gox, goz, goy = (to[0:1]-w[0:1])/reach, (to[1:2]-w[2:3])/reach, .5*G*lasts*(1.-kept); pushes = flies*yes(xp, -1.*t)
    ax, ay, az = (within(xp, strong*(a-b)/left, lo*G, hi*G) for a, b, lo, hi in ((gox, drift[0:1], -.8, .8), (goy, drift[1:2], -.3, .35), (goz, drift[2:3], -.8, .8)))
    push = pick(pushes, xp.concatenate([-1.*within(xp, weight*ax/G, -.8*weight, .8*weight), -1.*within(xp, weight*(1.-kept+ay/G), 0.*weight, 1.35*weight), -1.*within(xp, weight*az/G, -.8*weight, .8*weight)]), stride[23:26])
    lands = flies*most(xp, yes(xp, t-.6)*yes(xp, (it.reshape(FEET)*F["on"]).sum().reshape(1)-.5), yes(xp, t-1.6)); legs = c["legs"]; down = most(xp, it.reshape(FEET), F["on"])*c["is_foot"]
    stays = lands*(down.reshape(1, FEET)@legs).reshape(o["n"]); stand = pick(stays, q, stand); braces = flies*it.reshape(FEET)*most(xp, yes(xp, t-.75), yes(xp, -1.*t)); brace = most(xp, braces, brace*most(xp, 1.-pair/(k[:, 7]*beat), 0.))
    return xp.concatenate([stride[0:1], foot*(1.-lands), time, pick(lands, mine[14:15]*beat, stride[3:4]), stride[4:8], aim, stride[10:19], t, lasts, ground, stride[22:23], push, stride[26:37], ax, ay, az]), brace, stand, stays


def curve(xp, c, F, drift, stride, k):
    """Where the foot is off the curve it was sent along, and how fast that runs (aware.LEG): (off and turned, rates)."""
    tall = c["tall"]; it = one(c, xp, stride[1:2]).reshape(1, FEET); raw, lasts = stride[19:20], most(xp, stride[20:21], 1e-9); t = within(xp, raw, 0., 1.); late, still = most(xp, raw-1., 0.), 1.-t
    share, rate, hump, climb = t*t*t*(10.-15.*t+6.*t*t), 30.*t*t*still*still/lasts, 16.*t*t*still*still, 32.*t*still*(1.-2.*t)/lasts; rise = (it@k).reshape(16)[1:2]*tall; at = (it@F["at"]).reshape(3)
    start = stride[5:8]; way = xp.concatenate([stride[8:9]-start[0:1], stride[21:22]-start[1:2], stride[9:10]-start[2:3]]); up = c["up"].reshape(3)
    off = start+share*way+(rise*hump-.2*tall*late)*up-at; rates = rate*way+rise*climb*up; twist = stride[10:19].reshape(3, 3)@(it@F["frames"]).reshape(3, 3).swapaxes(0, 1); soft = .15*tall
    return xp.concatenate([stride[0:28], off, soft*(twist[2, 1:2]-twist[1, 2:3]), soft*(twist[0, 2:3]-twist[2, 0:1]), soft*(twist[1, 0:1]-twist[0, 1:2]), rates, stride[37:40]])


def bout(xp, c, F, leap, stride, shift):
    """The leap's clock (aware.BOUT)."""
    beat, pair = c["beat"], c["pair"]; x = lambda i: leap[i:i+1]; near = F["near"]; held = most(xp, near, x(9)*(-1.*pair/(x(10)*beat)).exp()); landed = yes(xp, stride[4:5]-x(13))*no(xp, stride[1:2]-.5)
    due = pick(landed*yes(xp, x(0))*no(xp, most(xp, x(5), .85)-near), 1.+0.*near, x(3)); begins = yes(xp, due-.5)*no(xp, shift[1:2]-.5)*yes(xp, F["stood"]-.5)*no(xp, x(1)-.5)*no(xp, x(11)-.5)
    time = (1.-begins)*(x(2)+pair); pushing = most(xp, begins, x(1)); ends = yes(xp, pushing-.5)*no(xp, x(7)*beat-time); flying = most(xp, ends, x(11)); time = time*(1.-ends)
    down = yes(xp, flying-.5)*most(xp, yes(xp, time-.4*x(8)*beat)*yes(xp, F["stood"]-.5), yes(xp, time-1.5*x(8)*beat))
    return xp.concatenate([x(0), pushing*(1.-ends), time, due*(1.-begins), x(4)+begins, leap[5:9], pick(down, near, held), x(10), flying*(1.-down), x(12), pick(landed, stride[4:5], x(13)), x(14), within(xp, (x(14)*most(xp, near-x(5), 0.)).exp(), 1., 1.5)])


def solve(xp, c, o, s, now, F, drift, stride, shift, leap, tension, firm, soak, level, target, low, said, asks, inverse):
    """whole.py: the least of every miss, within every limit. (what the motors are to add, the torque asked in all, the height held, and the solve's memory)."""
    n, m, p, f, tall, beat, pair, total = o["n"], o["m"], o["p"], o["f"], c["tall"], c["beat"], c["pair"], o["total"]; cares = asks["cares"]; v, q, load, peak = s["v"], s["q"], o["load"], c["peak"]; fresh, spots, y = s["fresh"], o["spots"], o["spots"][:, 1]; knob = lambda a: whole.KNOBS[a]
    six = lambda a, b: xp.concatenate([a, b]); diag = o["matrix"].reshape(f*f)[np.arange(f)*(f+1)]; rotor = six(0.*v[0:6], c["rotor"]); unit = 1./(diag+rotor).sqrt(); row = unit.reshape(1, f); heavy = o["matrix"]+c["identity"]*rotor.reshape(f, 1)
    # ---- wants
    up = lambda x: yes(xp, x[1:2]-.5)*no(xp, -1.*x[19:20])*x[1:2]; ids = up(stride), up(shift); its = [one(c, xp, i)*c["is_foot"] for i in ids]; air = most(xp, its[0], its[1]); flying = yes(xp, (c["foot_bears"]@air.reshape(FEET, 1)).reshape(p)-.5)
    lowest = -1.*xp.max((-1.*y+(-1e6)*(1.-c["is_point"])).reshape(1, p), axis=1).reshape(1); grip = now["near"]*(1.-flying)*(1.-fresh*yes(xp, y-lowest-.03*tall)); count = grip.sum().reshape(1); some = yes(xp, count); many = most(xp, count, 1.)
    floor = pick(some, (grip*y).sum().reshape(1)/many, lowest); w = now["w"]; height = pick(fresh*c["as_it_stands"], w[1:2]-floor, s["height"]); rise = most(xp, w[1:2]-floor, .3*tall); pace = (G/rise).sqrt()
    goal = now["goal"]+tall*xp.concatenate([asks["ahead"]*now["sn"]+asks["aside"]*now["cs"], asks["ahead"]*now["cs"]-asks["aside"]*now["sn"]]); ex, ey, ez = w[0:1]-goal[0:1], rise-height*asks["high"], w[2:3]-goal[1:2]
    mass = (c["mass"]/total).reshape(1, m); d = (mass@o["sway"]).reshape(3); J = (mass@o["jv"].reshape(m, 3*f)).reshape(3, f); go = (J@v.reshape(f, 1)).reshape(3); side, tops = (knob("weight")*cares[0:1]).sqrt()/G, (knob("height")*cares[1:2]).sqrt()/G
    A = [side*J[0:1], side*J[2:3], tops*J[1:2]]; b = [side*(-2.*pace*go[0:1]-pace*pace*ex-d[0:1]), side*(-2.*pace*go[2:3]-pace*pace*ez-d[2:3]), tops*(-4.*pace*go[1:2]-4.*pace*pace*ey-d[1:2])]
    # ---- holds: chest and head upright, and a foot in the air on its curve
    sn, cs, none = now["sn"], now["cs"], 0.*now["sn"]; facing = xp.concatenate([cs, none, sn, none, none+1., none, -1.*sn, none, cs]).reshape(3, 3); stiff = 8./beat; uf, us, ub = c["uprights"]@o["frame"].reshape(n+1, 9), c["uprights"]@o["spin"], c["uprights"]@o["bend"]; uj = (c["own"]@o["jw"].reshape(m, 3*f))
    for i, name in enumerate(("chest", "head")):
        t = facing@c["bearing_"+name]@uf[i].reshape(3, 3).swapaxes(0, 1); miss = xp.concatenate([t[2, 1:2]-t[1, 2:3], t[0, 2:3]-t[2, 0:1], t[1, 0:1]-t[0, 1:2]]); much = (knob(name)*cares[2+i:3+i]).sqrt()*tall/G
        A.append(much*c["yaw_less"].reshape(3, 1)*uj[i].reshape(3, f)); b.append(much*c["yaw_less"]*(stiff*stiff*.5*miss-2.*stiff*us[i]-ub[i]))
    quick, soft, legs = 16./beat, .3*tall, c["legs"]; roots = xp.concatenate([0.*o["pivot"][0:1]+s["hips"].reshape(1, 3)]*3+[o["pins_at"]]); spun = xp.concatenate([c["eye"], o["axes"]])
    for it, step in zip(its, (stride, shift)):
        flies = knob("foot")**.5/G*yes(xp, it.sum().reshape(1)-.5); at = it.reshape(1, FEET)@F["at"]; part = it.reshape(1, FEET)@legs; lever = xp.cross(spun, at-roots); K = xp.concatenate([c["eye"], lever[0:3], lever[3:]*part.reshape(n, 1)]).swapaxes(0, 1); T = xp.concatenate([0.*c["eye"], c["eye"], o["axes"]*part.reshape(n, 1)]).swapaxes(0, 1)*soft
        A += [flies*K, flies*T]; b += [flies*(quick*quick*step[28:31]+2.*quick*(step[34:37]-(K@v.reshape(f, 1)).reshape(3))), flies*(quick*quick*step[31:34]-2.*quick*(T@v.reshape(f, 1)).reshape(3))]
    # ---- grips: the feet that stand stay put; what the body cannot do
    stays = (knob("plant")/many).sqrt()/G; on = xp.concatenate([grip.reshape(p, 1)]*3, 1).reshape(3*p); jt = o["jt"].reshape(3*p, f)*on.reshape(3*p, 1); A.append(stays*jt); b.append(stays*on*(-1.*(jt@v.reshape(f, 1)).reshape(3*p)/(4.*pair)-o["slid"].reshape(3*p))); push = .25*total*G
    Cu, Cf = heavy*row, -1.*push*jt.swapaxes(0, 1); scale = 1./((Cu*Cu).sum(1)+(Cf*Cf).sum(1)).sqrt(); Cu, Cf = Cu*scale.reshape(f, 1), Cf*scale.reshape(f, 1); its_size = six(total*G*c["six_sized"], peak)*scale; level_ = -1.*load*scale
    # ---- bounds
    speed = v[6:]; held = load[6:]+c["drag"]*speed+said; fade = most(xp, 1.-size(speed*speed)/c["top_speed"], 0.); top, bottom = peak*pick(yes(xp, speed), fade, 1.+0.*fade), -1.*peak*pick(yes(xp, -1.*speed), fade, 1.+0.*fade)
    builds = pick(fresh, 1e6+0.*beat, pair/(knob("rise")*beat)); before = within(xp, s["pull"], bottom, top); scale_n = scale[6:]; highest, least_ = least(xp, top, before+peak*builds), most(xp, bottom, before-peak*builds); lo, hi = six(level_[:6], (least_-held)*scale_n), six(level_[:6], (highest-held)*scale_n)
    fast, brake, un = knob("slew")*c["slew"], 20./beat, unit[6:]; hj = least(xp, (fast-speed)/(6.*pair), brake*brake*(c["upper"]-q)-2.*brake*speed); lj = most(xp, (-1.*fast-speed)/(6.*pair), -1.*brake*brake*(q-c["lower"])-2.*brake*speed); crossed, mid = yes(xp, lj-hj), .5*(hj+lj); lj, hj = pick(crossed, mid, lj)/un, pick(crossed, mid, hj)/un
    in_air = (air.reshape(1, FEET)@legs).reshape(n); idle = 1.-legs.sum(0); care = knob("pose")*cares[4:5]*(1.-.99*in_air)*(1.+20.*idle*(1.-knob("swing")))/(total*G*G); minds = 1.-within(xp, LETS*level*asks["let_go"], 0., 1.); tight = tension*firm
    aims = stiff*stiff*tight*minds*(target-q)-2.*stiff*tight.sqrt()*soak.sqrt()*speed
    # ---- launch: a hop's push is one more force in the sum
    x = lambda a, i: a[i:i+1]; weight = total*G; hops, leaps = yes(xp, stride[1:2]-.5)*yes(xp, -1.*stride[19:20]), yes(xp, x(leap, 1)-.5); left = most(xp, x(leap, 7)*beat-x(leap, 2), .35*x(leap, 7)*beat+pair); urge = within(xp, x(leap, 15), 1., 1.5); strong = x(leap, 6)*urge
    ask = [within(xp, pick(leaps, a, urge*stride[37+i:38+i]), lo_*G, hi_*G) for i, (a, lo_, hi_) in enumerate(((-1.*strong*drift[0:1]/left, -.8, .8), (strong*(.5*G*x(leap, 8)*beat-drift[1:2])/left, -.3, .55), (-1.*strong*drift[2:3]/left, -.8, .8)))]
    its_leg = (c["foot_bears"]@(one(c, xp, stride[1:2])*c["is_foot"]).reshape(FEET, 1)).reshape(p); gives = grip*pick(leaps, 1.+0.*its_leg, hops*its_leg); given = gives.sum().reshape(1)
    force = xp.concatenate([within(xp, pick(leaps, weight*ask[0]/G, -1.*urge*stride[23:24]), -.8*weight, .8*weight), within(xp, pick(leaps, weight*(1.+ask[1]/G), -1.*urge*stride[24:25]), 0.*weight, 1.55*weight), within(xp, pick(leaps, weight*ask[2]/G, -1.*urge*stride[25:26]), -.8*weight, .8*weight)])
    kicks = (gives.reshape(p, 1)*force.reshape(1, 3)/(most(xp, given, 1.)*push)).reshape(3*p); gives3 = xp.concatenate([gives.reshape(p, 1)]*3, 1).reshape(3*p); goes = yes(xp, given-.5)*most(xp, leaps, hops)
    b[0], b[1], b[2] = b[0]+goes*side*ask[0], b[1]+goes*side*ask[2], b[2]+goes*tops*ask[1]-4.*pace*pace*tops*crouch.DROP*tall*low*asks["crouched"]; firmly = pick(yes(xp, x(leap, 11)-.5), x(leap, 12), 1.+0.*beat); care = care*firmly; pulls = care*aims/un
    # ---- sums, and their factor by blocks: 1/D for the footholds, S for the limits with the footholds taken out, T for the motion
    A, b = xp.concatenate(A)*row, xp.concatenate(b); costs = six(0.*v[:6], knob("torque")/MANY/(its_size[6:]*its_size[6:])); weigh = costs+c["strictly"]; D = 1./(knob("force")+RHO+1e-7+knob("kick")*gives3)
    gu = A.swapaxes(0, 1)@b.reshape(b.shape[0], 1)-Cu.swapaxes(0, 1)@(costs*load*scale).reshape(f, 1); gf = knob("kick")*kicks.reshape(3*p, 1)-Cf.swapaxes(0, 1)@(costs*load*scale).reshape(f, 1); gu = gu.reshape(f)+six(0.*v[:6], pulls); gf = gf.reshape(3*p); CfD = Cf*D.reshape(1, 3*p)
    S = inverse(c["identity"]*(1./weigh).reshape(f, 1)+CfD@Cf.swapaxes(0, 1)); CuS = Cu.swapaxes(0, 1)@S; T = inverse(A.swapaxes(0, 1)@A+CuS@Cu+c["identity"]*(1e-7+six(0.*v[:6], care+RHO*EASY)).reshape(f, 1)); DfS = CfD.swapaxes(0, 1)@S
    # ---- solves
    hard, easy, grips = c["strictly"], RHO*EASY, .9*c["friction"]; yl, yj, yp, zl, zj, zp = (a*(1.-fresh) for a in (s["y"][0:f], s["y"][f:f+n], s["y"][f+n:], s["z"][0:f], s["z"][f:f+n], s["z"][f+n:])); lift, flat_ = c["lift"], 1.-c["lift"]; Ct, Cft = Cu.swapaxes(0, 1), Cf.swapaxes(0, 1)
    for _ in range(ROUNDS):
        r = (hard*zl-yl).reshape(f, 1); ru = gu.reshape(f, 1)+Ct@r+six(0.*v[:6], easy*zj-yj).reshape(f, 1); rf = (gf+RHO*zp-yp).reshape(3*p, 1)+Cft@r; a = CfD@rf
        u = T@(ru-CuS@a); cu = Cu@u; push_ = D*rf.reshape(3*p)-(DfS@(a+cu)).reshape(3*p); got = (cu+Cf@push_.reshape(3*p, 1)).reshape(f); u = u.reshape(f)
        mixed = 1.6*got-.6*zl; kept = within(xp, mixed+yl/hard, lo, hi); yl = yl+hard*(mixed-kept); zl = kept; mixed = 1.6*u[6:]-.6*zj; kept = within(xp, mixed+yj/easy, lj, hj); yj = yj+easy*(mixed-kept); zj = kept
        mixed = 1.6*push_-.6*zp; P = mixed+yp/RHO; Q = P.reshape(p, 3); rad, py = (Q[:, 0]*Q[:, 0]+Q[:, 2]*Q[:, 2]+1e-16).sqrt(), Q[:, 1]; out = most(xp, no(xp, py+grips*rad), no(xp, grip-.5)); inside = no(xp, rad-grips*py)*(1.-out); ny = (py+grips*rad)/(1.+grips*grips)
        across, upward = (1.-out)*pick(inside, 1.+0.*rad, grips*ny/rad), (1.-out)*pick(inside, py, ny); zp = (Q*across.reshape(p, 1)).reshape(3*p)*flat_+(upward.reshape(p, 1)*c["up"].reshape(1, 3)).reshape(3*p); yp = yp+RHO*(mixed-zp)
    asked = within(xp, got[6:], lo[6:], hi[6:])/scale_n+held; return asked, height, xp.concatenate([yl, yj, yp]), xp.concatenate([zl, zj, zp])


def muscles(xp, c, tension, firm, soak):
    """What a muscle does by itself while the sum drives it (native.DRIVES): (how stiff, how damped)."""
    return .35*tension*least(xp, firm, 1.5)*c["stiffness"], .30*tension*least(xp, soak, 1.5)*c["damping"]


NONE = dict(brace=0., yields=0., slack=0., let_go=0., crouch=0., crouched=0., settle=1., ahead=0., aside=0., high=1.)
#: what the step keeps from one pair of ticks to the next, and how many numbers each is: n joints, a all the solve's limits
KEEPS = dict(drift=3, was=3, height=1, seen=1, listened=1, calm=1, low=1, level=1, used="n", gave="n", said="n", known="n", stand="n", pull="n", y="a", z="a", stride=40, shift=40, leap=16, foot_rest=FEET, shift_rest=FEET, foot_brace=FEET, shift_brace=FEET)


def control(xp, plan_, c, s, asks, pose, dt, inverse, hist, felt):
    """Everything between two looks: `s` the body's state and KEEPS, `pose` how far from where it stands the joints are to be.
    (what the motors are told, KEEPS after, the two windows' new rows)."""
    o = motion(xp, plan_, c, s); m = o["m"]; o["ghosts"] = (o["com"].reshape(m, 1, 3)+(c["ghost_from"]@o["frame"][plan_["body"]].swapaxes(1, 2))).reshape(4*m, 3); now = feel(xp, c, o, s, dt); pair, beat, fresh = c["pair"], c["beat"], s["fresh"]
    was = pick(fresh, now["w"], s["was"]); drift = s["drift"]+now["stands"]*least(xp, pair/(dynamics.FEEL_S*beat), 1.)*((now["w"]-was)/pair-s["drift"])
    said, row = settle(xp, plan_, c, o, s, now, hist); said = asks["settle"]*said; tension, low, alarm, eased, heard = ease(xp, c, o, s, felt, asks, dt)
    F = feet(xp, c, o, s, now, drift); stride, shift = s["stride"], s["shift"]; leap = bout(xp, c, F, s["leap"], stride, shift); kc, ks = c["foot_k"], c["shift_k"]
    to, cost = goals(xp, c, o, now, F, drift, stride, shift, s["foot_rest"], kc); to_s, cost_s = goals(xp, c, o, now, F, drift, shift, stride, s["shift_rest"], ks)
    shift, rest_s = decide(xp, c, o, F, shift, stride, leap, s["shift_rest"], ks, cost_s); stride, rest = decide(xp, c, o, F, stride, shift, leap, s["foot_rest"], kc, cost)
    shift, brace_s, stand, lands_s = plan(xp, c, o, now, F, drift, shift, ks, to_s, s["shift_brace"], s["q"], s["stand"]); stride, brace, stand, lands = plan(xp, c, o, now, F, drift, stride, kc, to, s["foot_brace"], s["q"], stand); shift, stride = curve(xp, c, F, drift, shift, ks), curve(xp, c, F, drift, stride, kc)
    for step in (shift, stride): said = said*(1.-step[0:1]*yes(xp, step[1:2]-.5)*no(xp, -1.*step[19:20])*((one(c, xp, step[1:2])*c["is_foot"]).reshape(1, FEET)@c["legs"]).reshape(o["n"]))      # a leg on its way is not settled (aware.CARRY)
    minds = lambda level: level+least(xp, dt/(pick(yes(xp, alarm-level), aware.GOES+0.*level, aware.RETURNS+0.*level)*beat), 1.)*(alarm-level); level = minds(s["level"]); legs = c["legs"].swapaxes(0, 1)
    of_leg = lambda i: (legs@most(xp, kc[:, i]*brace, ks[:, i]*brace_s).reshape(FEET, 1)).reshape(o["n"]); firm, soak = 1.+of_leg(5), 1.+of_leg(6); lands = most(xp, lands, lands_s); target = pick(lands, s["q"], s["stand"]+asks["crouch"]*low*(c["ease_bend"]-s["stand"])+pose)                    # a leg that has just landed stays as it landed
    asked, height, y, z = solve(xp, c, o, s, now, F, drift, stride, shift, leap, tension, firm, soak, level, target, low, said, asks, inverse); tight, damped = muscles(xp, c, tension, firm, soak); stretch = within(xp, target-s["q"], -.05, .05)
    passive = within(xp, tight*stretch-damped*s["v"][6:], -.45*c["peak"], .45*c["peak"]); effort = asked-passive
    after = dict(drift=drift, was=now["w"], height=height, seen=s["seen"]+1., level=minds(level), said=said, known=asked-said, stand=stand, pull=asked, y=y, z=z, stride=stride, shift=shift, leap=leap, foot_rest=rest, shift_rest=rest_s, foot_brace=brace, shift_brace=brace_s, **eased)
    return dict(effort=effort, tight=tight, damped=damped, stretch=stretch, target=target, tension=tension), after, row, heard


#: ticks between two looks at the counterweights, and looks of hindsight (trainer/arena.h)
EACH, LATE = 8, 6


def counterpoise(xp, plan_, c, s, dt):
    """The counterweights' two wants (trainer/arena.h, Desires.counterweight) on counterweight.swinging's own text: that each free limb already was where the
    law needs it now, and that the torque in it is the torque that swings it there. `then`: how far each joint was from its pose LATE looks ago, if `had`.
    (ready, useful, where each limb ought to be by now, how fast it goes there, whether there was anything to right)."""
    o = motion(xp, plan_, c, s); now = feel(xp, c, o, s, dt); n, m, p, f = o["n"], o["m"], o["p"], o["f"]; tall, beat, goal = c["tall"], c["beat"], now["goal"]; load = most(xp, s["contact_n"], 0.); load = (load/most(xp, load.sum().reshape(1), c["heavy"])).reshape(p, 1)
    low, high = counterweight.ROOM*least(xp, c["lower"]-s["target"], 0.), counterweight.ROOM*most(xp, c["upper"]-s["target"], 0.); row = lambda a: a.reshape(1, n); k = {a[5:]: v for a, v in c.items() if a.startswith("sway_")}
    said = counterweight.swinging(axes=o["axes"], pins_at=o["pins_at"], nodes_at=o["com"], spots=o["spots"], root=s["hips"].reshape(1, 3), carries=c["carries"], spot_carries=c["touch_carries"], load=load, near=now["near"].reshape(p, 1), goal=goal.reshape(1, 2), mass=c["mass"].reshape(m, 1),
        rotor=row(c["rotor"]), stiffness=0.*row(low), damping=0.*row(low), peak=row(c["peak"]), quick=row(c["top_speed"]), low=row(low), high=row(high), hips=s["v"][:6].reshape(1, 6), rates=row(s["v"][6:]), part_turn=o["jw"].reshape(3*m, f).swapaxes(0, 1), part_spin=o["turned"].reshape(3*m, f).swapaxes(0, 1),
        away=row(s["away"]), going=row(s["going"]), step=(EACH*dt+0.*beat).reshape(1, 1), **k).reshape(3*n); push, need, goes = said[:n], said[n:2*n], said[2*n:]
    drift = s["drift"]; far = lambda a, lim: yes(xp, a*a-lim*lim); still = counterweight.STILL; moved = most(xp, most(xp, far(drift[0:1], still*beat), far(drift[2:3], still*beat)), most(xp, far(now["w"][0:1]-goal[0:1], still*tall), far(now["w"][2:3]-goal[1:2], still*tall)))
    out = xp.max((s["away"]*s["away"]).reshape(1, n), axis=1).reshape(1); on = now["stands"]*most(xp, moved, yes(xp, out-counterweight.HOME**2)); bears = (load.reshape(1, p)@c["touch_carries"]).reshape(n)*(1./counterweight.BEARS); bears = bears*bears; free = (1.-c["sway_catches"].reshape(n))/(1.+bears*bears)
    want, miss = (free*need*need).sum().reshape(1)*s["had"], (free*(need-s["then"])*(need-s["then"])).sum().reshape(1)*s["had"]; x, y = free*push/c["peak"], free*(s["torque"]-s["torque_still"])/c["peak"]; a, b, both = (x*x).sum().reshape(1), (y*y).sum().reshape(1), (x*y).sum().reshape(1)
    ready = on*want/(want+.01)*least(xp, ((miss+1e-12)/(want+1e-9)).sqrt(), 1.); useful = on*a/(a+1e-4)*.5*(1.-both/(a*b+1e-18).sqrt()); return ready, useful, pick(on, need, .6*s["away"]), pick(on, goes, .6*s["going"]), on


def facts(body, d):
    """A body's constants for all this, in its own order, from the numbers creature/live.py lays out for it."""
    from creature import live
    room = dict(live.ROOM); n, m, p = len(d.pins), len(d.mass), len(d.contact_n); e = live.extents({**room, "every": max(room["every"], p)}); s, last, _ = live.laid(body, e); N = n+1; rows = lambda i, w: np.eye(w)[np.asarray(i, int)]
    of, leg = s["foot_of"][:p].astype(int), s["leg_of"][:n].astype(int); legs = np.array([(leg == f)*(f > 0) for f in range(FEET)], float); first_ = s["leg_first"].astype(int); chest, head = s["stance"][6:8].astype(int); own = lambda b: max((i for i in range(m) if s["body"][i] == b and s["mass"][i] > 0), default=0)
    points = rows(of, FEET).T; second = np.zeros((1, KEPT)); means = np.zeros((2, KEPT)); means[0, 2:], means[1, 1:-1] = 1/tranquil.SLOW, 1/tranquil.SLOW
    for look in range(tranquil.SLOW): second[0, look:look+3] += np.array([1., -2., 1.])/tranquil.SLOW
    out = dict(role=s["every_role"][:p], goal_share=s["every_share"][:p], stance_at=s["stance"][:3], bearing_chest=s["stance"][8:17].reshape(3, 3), bearing_head=s["stance"][17:26].reshape(3, 3), uprights=rows([chest, head], N), own=rows([own(chest), own(head)], m), yaw_less=np.array([1., .25, 1.]),
               foot_points=points, foot_each=(1./s["foot_many"])[:, None], is_foot=(np.arange(FEET) > 0)*1., numbers=np.arange(FEET)*1., foot_bone=rows(s["foot_bone"], N), leg_root=rows(np.maximum(first_-5, 0), N), has_leg=(first_ > 0)*1., foot_side=s["foot_side"].copy(), foot_k=s["foot_k"].reshape(FEET, 16).copy(), shift_k=s["shift_k"].reshape(FEET, 16).copy(),
               legs=legs, foot_bears=((d.constants["touch_carries"] > 0)*1. @ legs.T > 0)*1., around=aware.AROUND.T.copy(), floor_of=np.array([[1., 0.], [0., 0.], [0., 1.]]), slew=s["slew"][:n], ears=rows([int(s["ease_ears"][0])], N), ear_at=s["ease_ears"][1:].reshape(2, 3), bends=second, means=means,
               ease_out=s["ease_out"][:n], ease_reach=s["ease_reach"].reshape(e["N"], e["N"])[:n, :n], ease_bend=s["ease_bend"][:n], ghost_from=s["ghost_at"].reshape(-1, 4, 3)[:m]-np.asarray(d.com)[:, None], six_sized=np.array([1., 1., 1., d.tall, d.tall, d.tall]), is_point=np.ones(p), eye_at=s["eye_at"].reshape(2, 3).copy(), sway_catches=((s["every_role"][:p]@d.constants["touch_carries"]) > 0)[None]*1.)
    still = np.r_[np.zeros(3), np.zeros(3)]; start = dict(drift=np.zeros(3), was=still[:3], height=np.ones(1), seen=np.zeros(1), listened=np.zeros(1), calm=np.ones(1), low=np.zeros(1), level=np.zeros(1), **{k: np.zeros(n) for k in ("used", "gave", "said", "known", "stand", "pull")}, y=np.zeros(6+2*n+3*p), z=np.zeros(6+2*n+3*p),
        stride=s["stride"].copy(), shift=s["shift"].copy(), leap=s["leap"].copy(), foot_rest=np.zeros(FEET), shift_rest=np.zeros(FEET), foot_brace=np.zeros(FEET), shift_brace=np.zeros(FEET)); start["stand"] = s["stand"][:n].copy()
    for k in ("stride", "shift", "leap"): start[k][0] = 1.                                                                                # it may step
    return out, start


def wide(n, m, p, d, mass, carries, rotor, peak):
    """What depends on how many joints, parts and points there are room for, not on the body."""
    k = {**resonance.tables(4*m, n), **resonance.scales((d.heavy, d.tall), 1/d.sample)}; seen = np.random.default_rng(3).normal(size=(HIST, 12*m+3*n))*1e-3*d.tall
    k.update(ones_n=np.ones((1, n)), ones_6=np.ones((1, 6)), carries=np.repeat(carries, 4, 0), mass=np.repeat(mass, 4)[:, None]/4, rotor=rotor[None], most=resonance.STRENGTH*peak[None], still=seen)
    before = lambda w: np.triu(np.ones((w, w)), 1)
    return {**{"calm_"+a: np.asarray(v, float) for a, v in k.items()}, "strictly": np.r_[np.full(6, STRICT), np.full(n, RHO)], "lift": np.tile([0., 1., 0.], p), f"earlier_{p}": before(p), f"earlier_{FEET}": before(FEET), "pair": np.array([2*d.sample/2]), "as_it_stands": np.zeros(1), "sway_cost": np.full((1, 1), counterweight.COST), **{"sway_"+a: np.asarray(v, float) for a, v in counterweight.tables(n, m).items()}, **{"sway_"+a: np.asarray(resonance.scales((d.heavy, d.tall), 1/d.sample)[a], float) for a in ("size", "snag")}}

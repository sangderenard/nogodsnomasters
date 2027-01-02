"""The network cards: different networks for the one socket. Each is given what cards.mind is given and says what it says: twelve things of every joint and nine of the
whole body, every cell's memory after, and how far open the switchable layers and the example's gate are. So the balance solver, the body, the loss and the
counterweights are the same chips for every card, and only `mind`, its reverse and its Adam are a card's own.

herd        what the trainer was made with (cards.mind)
linear      one linear layer, its own weights at every joint: a reflex, no memory and nothing bent
layers      two layers of tanh (Turing's classic perceptron), the same at every joint, which hears its neighbours' senses
gru         the classic gated memory, one cell at each joint
attention   every joint a token that looks at every other, two rounds of it: the same whatever the body's shape
rhythm      an oscillator at every joint, coupled to its neighbours', which the senses speed up, turn up and shift: how a spinal cord walks
evolved     the coop's small graph (learning_chips.small_neuron_layer), whose connections are switched on and off one at a time by descent, not by a gradient

Each that learns by a gradient starts out saying nothing, and then the balance solver has the body: those cards begin from the same place. The founders of the evolved
one each say a little already, for descent needs differences to choose between."""
from cards import *
from cards import sensed
M = MEMORY; MOTIONS, EYES = len(IDENTITIES), 2*GLANCE; HEAD = JOINT+BRAIN
EYE = {"look": (RAYS*RAYS, GLANCE), "look_bias": (1, GLANCE)}; LAST = ("out", "out_bias")
def glance(w, image): return ((image.reshape(2, RAYS*RAYS)-BLANK)@w["look"]+w["look_bias"]).tanh().reshape(1, EYES)
def rest(h, wide): return h[:, wide:]*0.
def relevant(c, s, call):
    """The gates' slow opening, as cards.mind has it. These networks have no switchable layers, so those stay shut; the last gate is the example's."""
    return s["gates"]+c["quickly"]*(call.reshape(LAYERS+1)*c["example_only"]-s["gates"])

def linear(xp, plan, c, s, w, goal, identity, show, glass):
    joint, brain, image = sensed(xp, plan, c, s, goal, show, glass); seen = (image.reshape(2, RAYS*RAYS)-BLANK)@w["look"]+w["look_bias"]; asked = identity.reshape(1, MOTIONS)
    x = xp.concatenate([c["joints"]@joint, c["everyone"]@(c["brain"]@brain)], 1); n = x.shape[0]
    said = (x.reshape(n, 1, HEAD)@w["at_joint"]).reshape(n, SAYS)+c["everyone"]@(c["brain"]@(asked@w["for_motion"]))+c["brain"]@(seen.reshape(1, EYES)@w["eyes"])+w["out_bias"]
    return said, s["hidden"]*0., relevant(c, s, .5+.5*(brain@w["call"]+asked@w["call_motion"]).tanh())
def linear_shapes(): return {**EYE, "at_joint": (kin_slots()+1, HEAD, SAYS), "for_motion": (MOTIONS, SAYS), "eyes": (EYES, SAYS), "out_bias": (kin_slots()+1, SAYS), "call": (BRAIN, LAYERS+1), "call_motion": (MOTIONS, LAYERS+1)}


WIDE = 48
def heard_all(xp, plan, c, s, w, goal, identity, show, glass):
    """A joint's own senses, its neighbours', those of all it carries, and what the whole body senses, sees and was asked for."""
    joint, brain, image = sensed(xp, plan, c, s, goal, show, glass); j = c["joints"]@joint; whole = xp.concatenate([brain, identity.reshape(1, MOTIONS)@w["token"], glance(w, image)], 1)
    return xp.concatenate([j, c["near"]@j, c["bears"]@j, c["everyone"]@(c["brain"]@whole)], 1), whole
HEARD, WHOLE_ = 3*JOINT+BRAIN+TOKEN+EYES, BRAIN+TOKEN+EYES
def asks(w, whole): return .5+.5*(whole@w["call"]).tanh()
COMMON = {**EYE, "token": (MOTIONS, TOKEN), "call": (WHOLE_, LAYERS+1)}
def layers(xp, plan, c, s, w, *a):
    x, whole = heard_all(xp, plan, c, s, w, *a); one = (x@w["first"]+w["first_bias"]).tanh(); two = (one@w["second"]+w["second_bias"]).tanh()
    return two@w["out"]+w["out_bias"], s["hidden"]*0., relevant(c, s, asks(w, whole))
def layers_shapes(): return {**COMMON, "first": (HEARD, WIDE), "first_bias": (1, WIDE), "second": (WIDE, WIDE), "second_bias": (1, WIDE), "out": (WIDE, SAYS), "out_bias": (1, SAYS)}


def gru(xp, plan, c, s, w, *a):
    x, whole = heard_all(xp, plan, c, s, w, *a); h = s["hidden"]; x = xp.concatenate([(x@w["in"]+w["in_bias"]).tanh(), c["near"]@h, c["everyone"]@h], 1); gate = lambda k, h: x@w[k]+h@w[k+"_own"]+w[k+"_bias"]
    keep, recall = .5+.5*gate("keep", h).tanh(), .5+.5*gate("recall", h).tanh(); new = gate("new", recall*h).tanh(); h = keep*h+(1.-keep)*new      # a sigmoid is a tanh at half its slope
    return h@w["out"]+w["out_bias"], h, relevant(c, s, asks(w, whole))
def gru_shapes(): return {**COMMON, "in": (HEARD, M), "in_bias": (1, M), **{k+e: z for k in ("keep", "recall", "new") for e, z in (("", (3*M, M)), ("_own", (M, M)), ("_bias", (1, M)))}, "out": (M, SAYS), "out_bias": (1, SAYS)}


HEADS, ROUNDS = 4, 2
def attention(xp, plan, c, s, w, *a):
    x, whole = heard_all(xp, plan, c, s, w, *a); e = (x@w["in"]+w["in_bias"]).tanh(); n = e.shape[0]; split = lambda t: t.reshape(n, HEADS, M//HEADS).swapaxes(0, 1)
    for k in map(str, range(ROUNDS)):
        q, key, v = split(e@w["ask"+k]), split(e@w["key"+k]), split(e@w["value"+k]); near = q@key.swapaxes(1, 2)*(M//HEADS)**-.5; near = (8.*(near*.125).tanh()).exp()*c["present"]      # a softmax over the joints the body has; held under 8, for exp
        e = e+((near@v)/(near@c["ones"])).swapaxes(0, 1).reshape(n, M)@w["back"+k]; e = e+((e@w["up"+k]+w["up_bias"+k]).tanh())@w["down"+k]
    return e.tanh()@w["out"]+w["out_bias"], s["hidden"]*0., relevant(c, s, asks(w, whole))
def attention_shapes(): return {**COMMON, "in": (HEARD, M), "in_bias": (1, M), **{a+str(k): z for k in range(ROUNDS) for a, z in (("ask", (M, M)), ("key", (M, M)), ("value", (M, M)), ("back", (M, M)), ("up", (M, 2*M)), ("up_bias", (1, 2*M)), ("down", (2*M, M)))}, "out": (M, SAYS), "out_bias": (1, SAYS)}


def rhythm(xp, plan, c, s, w, *a):
    x, whole = heard_all(xp, plan, c, s, w, *a); e = (x@w["in"]+w["in_bias"]).tanh(); at = s["hidden"][:, 0:1]; up, along = at.sin(), at.cos()
    pulled = along*(c["near"]@up)-up*(c["near"]@along); how = e@w["tempo"]+w["tempo_bias"]                                                    # towards its neighbours' moment, each by as much as it says; about two beats of the body a round to begin with
    at = at+c["dt"]*(1./c["beat"])*((2.302585093*how[:, 0:1].tanh()).exp()*3.14159265+4.*how[:, 1:2].tanh()*pulled+4.*how[:, 2:3].tanh()*up); up, along = at.sin(), at.cos()
    return e@w["out"]+up*(e@w["swing"])+along*(e@w["sway"])+w["out_bias"], xp.concatenate([at, rest(s["hidden"], 1)], 1), relevant(c, s, asks(w, whole))
def rhythm_shapes(): return {**COMMON, "in": (HEARD, WIDE), "in_bias": (1, WIDE), "tempo": (WIDE, 3), "tempo_bias": (1, 3), "swing": (WIDE, SAYS), "sway": (WIDE, SAYS), "out": (WIDE, SAYS), "out_bias": (1, SAYS)}


NEURONS = 10; FEW = 10+len(GOALS)                                             # of what the whole body senses: which way is up, its speeds, its height, and what it is to do
def evolved(xp, plan, c, s, w, goal, identity, show, glass):
    joint, brain, _ = sensed(xp, plan, c, s, goal, show, None, blind=True); h = s["hidden"][:, :NEURONS]
    x = xp.concatenate([c["joints"]@joint, c["everyone"]@(c["brain"]@brain[:, :FEW]), h, c["near"]@h], 1); new = (x@(w["weights"]*w["connections"])+w["bias"]).tanh()*w["neurons"]; h = h+.5*(new-h)
    return h@(w["out"]*w["out_connections"])+w["out_bias"], xp.concatenate([h, rest(s["hidden"], NEURONS)], 1), relevant(c, s, .5+.5*(brain[:, :FEW]@w["call"]).tanh())
def evolved_shapes(): x = JOINT+FEW+2*NEURONS; return {"weights": (x, NEURONS), "connections": (x, NEURONS), "bias": (1, NEURONS), "neurons": (1, NEURONS), "out": (NEURONS, SAYS), "out_connections": (NEURONS, SAYS), "out_bias": (1, SAYS), "call": (FEW, LAYERS+1)}


def kin_slots(): import shared; return shared.SLOTS
#: what is said last starts at nothing
SILENT = "out", "out_bias", "at_joint", "for_motion", "eyes", "swing", "sway"
def begun(shapes):
    def fresh(seed=0):
        r = np.random.default_rng(seed); w = {k: r.normal(size=z)/np.sqrt(z[-2]) for k, z in shapes().items()}
        for k in w:
            if k in SILENT: w[k] = 0.*w[k]
            elif k.endswith("_bias") or k in ("call", "call_motion"): w[k] = .1*w[k]
        if "token" in w: w["token"] *= np.sqrt(MOTIONS)
        if "connections" in w: w["connections"] = (r.random(w["connections"].shape) < .06)*1.; w["neurons"] = (np.arange(NEURONS) < 4)[None]*1.; w["out_connections"] = (r.random(w["out_connections"].shape) < .15)*1.; w["weights"] = r.normal(size=w["weights"].shape); w["out"] = .3*r.normal(size=w["out"].shape)
        return w
    return fresh
class Net:
    def __init__(self, title, mind, shapes, fresh, learns=True): self.title, self.mind, self.shapes, self.fresh, self.learns = title, mind, shapes, fresh, learns
NETS = {"herd": Net("herd network", mind, shapes, fresh), "linear": Net("one linear layer", linear, linear_shapes, begun(linear_shapes)), "layers": Net("two layers", layers, layers_shapes, begun(layers_shapes)), "gru": Net("gated memory", gru, gru_shapes, begun(gru_shapes)),
        "attention": Net("attention", attention, attention_shapes, begun(attention_shapes)), "rhythm": Net("rhythm", rhythm, rhythm_shapes, begun(rhythm_shapes)), "evolved": Net("evolved graph", evolved, evolved_shapes, begun(evolved_shapes), False)}
if __name__ == "__main__":
    for k, n in NETS.items(): print(f"  {k:10s} {n.title:18s} {sum(int(np.prod(z)) for z in n.shapes().values()):7d} weights", "" if n.learns else "  by descent")

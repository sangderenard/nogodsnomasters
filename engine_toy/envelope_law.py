"""The envelope unit's law: an ADSR envelope generator, and the touch screen's drag turned into knob targets.

Envelope (stage "envelope"): GATE IN (5 V) rising starts the attack from wherever the envelope stands (no click on
retrigger); the attack rises to PEAK in ATTACK s, the decay falls to SUSTAIN x PEAK in DECAY s, the sustain holds
while the gate is high, and the release falls to 0 in RELEASE s from wherever it was. CURVE (-1 .. 1) bends every
segment: 0 straight, above 0 exponential-like (fast start), below 0 the other way; a segment's shape is u^p with
p = 2^(-2 CURVE) on its progress u. ENV OUT is the level in volts (PEAK 8 V), END a 10 ms trigger as the release
reaches 0, STAGE the segment (0 idle, 1 attack, 2 decay, 3 sustain, 4 release) for the stage lamps, and PLAY the
position the screen's playhead stands at (0 .. 1 across the drawn curve: the screen's own time axis, envelope_rows).

Touch (stage "touch"): the screen reports TOUCHED and the finger's TOUCH_X, TOUCH_Y (0 .. 1, left to right, bottom
to top). On the press the nearest of the curve's four handles is grabbed (GRAB 1 .. 4: the attack's peak, the
decay's end, the release's start, the release's end), and held until the finger lifts. While held the handle's
drag sets the knobs' targets: the attack peak's x sets ATTACK, the decay end's x DECAY and its y SUSTAIN, the
release start's y SUSTAIN, the release end's x RELEASE. TARGET_k and DRIVE_k (1 while that knob is driven) go to
the servo card as SET and RELEASE frames, the same frames the automation port carries, so the knob turns under the
finger, and the screen draws from the knobs: the screen and the dials can never disagree, whichever is used.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

half = sp.Rational(1, 2)
GATE_V = sp.Rational(5, 2)
END_S = sp.Rational(1, 100)
#: the screen's time axis: attack, decay and release share SEGMENTS_W of the width by their times, the sustain
#: holds HOLD_W of it; the drawn time of the three timed segments is at most SPAN_S (the knobs' full range)
SEGMENTS_W, HOLD_W = sp.Rational(4, 5), sp.Rational(1, 5)
#: the knobs' ranges (s, or a fraction for sustain): a drag maps the screen onto these
ATTACK_RANGE, DECAY_RANGE, RELEASE_RANGE = (0.001, 4.0), (0.001, 4.0), (0.001, 8.0)
KNOBS = ("attack", "decay", "sustain", "release")

LAW = LawSystem()
dt = s("dt")
gate = s("gate_in") >= GATE_V
rising = gate & (s("gate_prev") < GATE_V)
stage = s("stage")
p = 2 ** (-2 * s("curve"))


def _shape(u):
    return sp.Max(0, sp.Min(1, u)) ** p


# progress through the current segment, kept so each segment's curve is a function of it
attack_t = sp.Max(s("attack"), sp.Rational(1, 10000))
decay_t = sp.Max(s("decay"), sp.Rational(1, 10000))
release_t = sp.Max(s("release"), sp.Rational(1, 10000))
progress = s("progress")
stage_next = sp.Piecewise(
    (1, rising),
    (4, ~gate & (stage > 0) & (stage < 4)),
    (2, (stage == 1) & (progress + dt / attack_t >= 1)),
    (3, (stage == 2) & (progress + dt / decay_t >= 1)),
    (0, (stage == 4) & (progress + dt / release_t >= 1)),
    (stage, True))
LAW.let("stage_next", stage_next)
LAW.let("progress_next", sp.Piecewise(
    (0, sp.Ne(stage_next, stage)),
    (sp.Min(1, progress + dt / attack_t), sp.Eq(stage, 1)),
    (sp.Min(1, progress + dt / decay_t), sp.Eq(stage, 2)),
    (sp.Min(1, progress + dt / release_t), sp.Eq(stage, 4)),
    (progress, True)))
# where each segment started (a retrigger or an early release starts from the level then)
LAW.let("from_level_next", sp.Piecewise((s("level"), sp.Ne(stage_next, stage)), (s("from_level"), True)))
sustain = sp.Max(0, sp.Min(1, s("sustain")))
LAW.let("level", sp.Piecewise(
    (s("from_level") + (1 - s("from_level")) * _shape(progress), sp.Eq(stage, 1)),
    (1 - (1 - sustain) * _shape(progress), sp.Eq(stage, 2)),
    (sustain, sp.Eq(stage, 3)),
    (s("from_level") * (1 - _shape(progress)), sp.Eq(stage, 4)),
    (0, True)))
LAW.let("env_out", s("peak") * s("level"))
LAW.let("end_t_next", sp.Piecewise((0, sp.Eq(stage, 4) & sp.Eq(stage_next, 0)), (s("end_t") + dt, True)))
LAW.let("end_out", sp.Piecewise((5, s("end_t") < END_S), (0, True)))
for k, name in enumerate(("idle", "attack", "decay", "sustain", "release")):
    LAW.let(f"{name}_lamp", sp.Piecewise((1, sp.Eq(stage, k)), (0, True)))
# the playhead on the screen's time axis
total = attack_t + decay_t + release_t
wa, wd, wr = SEGMENTS_W * attack_t / total, SEGMENTS_W * decay_t / total, SEGMENTS_W * release_t / total
LAW.let("play", sp.Piecewise(
    (wa * progress, sp.Eq(stage, 1)),
    (wa + wd * progress, sp.Eq(stage, 2)),
    (wa + wd + half * HOLD_W, sp.Eq(stage, 3)),
    (wa + wd + HOLD_W + wr * progress, sp.Eq(stage, 4)),
    (0, True)))

# the touch screen: grab the nearest handle on the press, drag it while held
touched = s("touched") > half
pressed = touched & (s("touched_prev") <= half)
handles_x = (wa, wa + wd, wa + wd + HOLD_W, 1)
nearest = sp.Piecewise(
    *((k + 1, sp.And(*(sp.Abs(s("touch_x") - hx) <= sp.Abs(s("touch_x") - other)
                        for j, other in enumerate(handles_x) if j != k)))
      for k, hx in enumerate(handles_x[:-1])), (4, True))
LAW.let("grab_next", sp.Piecewise((nearest, pressed), (0, ~touched), (s("grab"), True)))
grab = s("grab")
x, y = sp.Max(0, sp.Min(1, s("touch_x"))), sp.Max(0, sp.Min(1, s("touch_y")))
# a handle's x to its segment's time: the segment's width on screen, as a share of the knob's range
seg = lambda width, rng: sp.Max(rng[0], sp.Min(rng[1], rng[0] + (rng[1] - rng[0]) * width / SEGMENTS_W))  # noqa
LAW.let("target_attack", seg(x, ATTACK_RANGE))
LAW.let("target_decay", seg(x - wa, DECAY_RANGE))
LAW.let("target_sustain", y)
LAW.let("target_release", seg(x - wa - wd - HOLD_W, RELEASE_RANGE))
LAW.let("drive_attack", sp.Piecewise((1, touched & sp.Eq(grab, 1)), (0, True)))
LAW.let("drive_decay", sp.Piecewise((1, touched & sp.Eq(grab, 2)), (0, True)))
LAW.let("drive_sustain", sp.Piecewise((1, touched & (sp.Eq(grab, 2) | sp.Eq(grab, 3))), (0, True)))
LAW.let("drive_release", sp.Piecewise((1, touched & sp.Eq(grab, 4)), (0, True)))

STAGES = (("envelope", ["stage_next", "progress_next", "level", "from_level_next", "env_out", "end_t_next",
                        "end_out", "idle_lamp", "attack_lamp", "decay_lamp", "sustain_lamp", "release_lamp",
                        "play"]),
          ("touch", ["grab_next", *(f"target_{k}" for k in KNOBS), *(f"drive_{k}" for k in KNOBS)]))

PARAMS = dict(gate_in=0.0, gate_prev=0.0, attack=0.010, decay=0.200, sustain=0.6, release=0.400, curve=0.0,
              peak=8.0, stage=0.0, progress=0.0, from_level=0.0, level=0.0, env_out=0.0, end_t=1.0, end_out=0.0,
              idle_lamp=1.0, attack_lamp=0.0, decay_lamp=0.0, sustain_lamp=0.0, release_lamp=0.0, play=0.0,
              touched=0.0, touched_prev=0.0, touch_x=0.0, touch_y=0.0, grab=0.0,
              **{f"target_{k}": 0.0 for k in KNOBS}, **{f"drive_{k}": 0.0 for k in KNOBS})
#: the inputs whose last sample the law reads (the table keeps the field one sample longer)
PREVIOUS = {"gate_prev": "gate_in", "touched_prev": "touched"}


def stage_laws():
    return LAW.stage_laws(STAGES)

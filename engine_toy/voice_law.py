"""The analytic voice's law: spectral-analyzer's AnalyticVoice (analytic_model) as a CV-played rack voice.

Pitch and timing come in on CV, the way a voice module takes them from the MIDI interface, the sequencer or the
arpeggiator:
  PITCH IN   1 V an octave from C0 (16.3516 Hz), 0 .. 10 V; OFFSET adds semitones (AnalyticVoice.semitone_offset)
  GATE IN    high (above 2.5 V) holds the note; its rising edge starts the note (the envelope's attack, the chirp's
             clock `note_t`)
  FM IN, AM IN  each volt deviates the frequency by FM DEPTH Hz, the amplitude by AM DEPTH (AnalyticVoice.fm, .am)

The oscillator is AnalyticVoice's manifold. HARMONICS partials, each its own phase, partial k at ratio
k (1 + WARP (k - 1) / HARMONICS) (`harmonic_warp_strength`: 0, integer multiples) and amplitude 1 / k^BRIGHT,
normalised by the weights' sum; MANIFOLD "pure" takes the fundamental alone. A partial at or above Nyquist is
silent (dt times its frequency at or above 1/2).

The chirp is ChirpSpec, its clock the note's time `note_t`: the frequency moves by
  none         0
  linear       df_start + (df_end - df_start) min(t / tau, 1)
  exponential  df_end + (df_start - df_end) exp(-t / tau)
  power        df_start + (df_end - df_start) min(t / tau, 1)^power

The envelope is ADSRParams: with the gate high it rises at PEAK / ATTACK a second to PEAK, then falls toward
SUSTAIN x PEAK with time constant DECAY; with the gate low it falls toward 0 with time constant RELEASE.

OUT is LEVEL x envelope x (1 + AM DEPTH x AM IN) x the oscillator, in volts.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

C0_HZ = 16.351597831287414
PARTIALS = 16                                   # the most harmonics the voice sums
MANIFOLDS = ("pure", "harmonic", "harmonic_warp")
CHIRPS = ("none", "linear", "exponential", "power")
GATE_V = sp.Rational(5, 2)

LAW = LawSystem()
two_pi = 2*sp.pi
dt = s("dt")

# the note's clock and the gate's edge
gate = s("gate") > GATE_V
rising = gate & (s("gate_was") < sp.Rational(1, 2))
LAW.let("gate_was_next", sp.Piecewise((1, gate), (0, True)))   # the gate comparator, latched
LAW.let("note_t_next", sp.Piecewise((0, rising), (s("note_t") + dt, True)))

# the frequency: pitch CV and offset, the chirp, FM
t, tau = s("note_t"), sp.Max(s("tau"), sp.Rational(1, 1000))
ramp = sp.Min(t/tau, 1)
chirp = sp.Piecewise(
    (s("df_start") + (s("df_end") - s("df_start"))*ramp, sp.Eq(s("chirp_type"), 1)),
    (s("df_end") + (s("df_start") - s("df_end"))*sp.exp(-t/tau), sp.Eq(s("chirp_type"), 2)),
    (s("df_start") + (s("df_end") - s("df_start"))*ramp**sp.Max(s("chirp_power"), sp.Rational(1, 10)),
     sp.Eq(s("chirp_type"), 3)),
    (0, True))
f0 = C0_HZ*2**(sp.Min(sp.Max(s("pitch"), 0), 10) + s("offset")/12)
LAW.let("frequency", sp.Max(f0 + chirp + s("fm_depth")*s("fm"), 0))

# the manifold: each partial its own phase, so a warped ratio never jumps where the fundamental wraps
count = sp.Piecewise((1, sp.Eq(s("manifold"), 0)), (sp.Max(1, sp.Min(s("harmonics"), PARTIALS)), True))
warp = sp.Piecewise((s("warp"), sp.Eq(s("manifold"), 2)), (0, True))
wave, weights = 0, 0
for k in range(1, PARTIALS + 1):
    ratio = k*(1 + warp*(k - 1)/count)
    step = ratio*s("frequency")*dt
    advanced = s(f"phase_{k}") + step
    LAW.let(f"phase_{k}_next", advanced - sp.floor(advanced))
    on = sp.Piecewise((1, (k <= count) & (step < sp.Rational(1, 2))), (0, True))
    weight = on/sp.Integer(k)**s("brightness")
    wave += weight*sp.sin(two_pi*s(f"phase_{k}"))
    weights += weight
LAW.let("wave", wave/sp.Max(weights, sp.Rational(1, 1000)))

# the envelope
peak = s("peak")
attacking = sp.Piecewise((1, rising), (s("attacking"), gate), (0, True))
LAW.let("attacking_next", sp.Piecewise(
    (0, s("env") + dt*peak/sp.Max(s("attack"), sp.Rational(1, 10000)) >= peak), (attacking, True)))
LAW.let("env_next", sp.Piecewise(
    (sp.Min(peak, s("env") + dt*peak/sp.Max(s("attack"), sp.Rational(1, 10000))), gate & (attacking > 0)),
    (s("env") + (s("sustain")*peak - s("env"))*sp.Min(1, dt/sp.Max(s("decay"), sp.Rational(1, 10000))), gate),
    (s("env")*(1 - sp.Min(1, dt/sp.Max(s("release"), sp.Rational(1, 10000)))), True)))

LAW.let("out", s("level")*s("env")*(1 + s("am_depth")*s("am"))*s("wave"))
LAW.let("env_lamp", s("env"))

STAGES = (("note", ["gate_was_next", "note_t_next", "frequency"]),
          ("oscillator", [*(f"phase_{k}_next" for k in range(1, PARTIALS + 1)), "wave"]),
          ("envelope", ["attacking_next", "env_next"]),
          ("voice", ["out", "env_lamp"]))

PARAMS = dict(pitch=-12.0, gate=0.0, fm=0.0, am=0.0, gate_was=0.0, note_t=0.0, frequency=0.0,
              offset=0.0, manifold=1.0, harmonics=8.0, brightness=1.0, warp=0.0,
              chirp_type=0.0, df_start=0.0, df_end=0.0, tau=0.5, chirp_power=1.0,
              attack=0.005, decay=0.04, sustain=0.75, release=0.08, peak=1.0,
              fm_depth=0.0, am_depth=0.0, level=1.0, wave=0.0, attacking=0.0, env=0.0, out=0.0, env_lamp=0.0,
              **{f"phase_{k}": 0.0 for k in range(1, PARTIALS + 1)})


def stage_laws():
    return LAW.stage_laws(STAGES)


def from_voice(voice):
    """The panel's settings from an analytic_model.AnalyticVoice: {column: value}."""
    return {"offset": float(voice.semitone_offset), "manifold": float(MANIFOLDS.index(voice.manifold_type)),
            "harmonics": float(min(voice.harmonic_count, PARTIALS)), "brightness": float(voice.harmonic_brightness),
            "warp": float(voice.harmonic_warp_strength), "chirp_type": float(CHIRPS.index(voice.chirp.chirp_type)),
            "df_start": float(voice.chirp.f_delta_start), "df_end": float(voice.chirp.f_delta_end),
            "tau": float(voice.chirp.tau), "chirp_power": float(voice.chirp.chirp_power),
            "attack": float(voice.adsr.attack), "decay": float(voice.adsr.decay),
            "sustain": float(voice.adsr.sustain), "release": float(voice.adsr.release),
            "peak": float(voice.adsr.peak), "level": float(voice.amplitude),
            "fm_depth": float(voice.fm.depth_hz) if voice.fm else 0.0,
            "am_depth": float(voice.am.depth_amp) if voice.am else 0.0}

"""The cassette four-track's law: four mono tracks on one tape, one transport.

The transport runs while any track plays or records. `position` (seconds into the tape) advances by dt while it
runs and wraps at `length`, the recorded take's length (0 s, a blank tape: it runs on, recording a new take).

For each track k (1 .. 4):
  armed_k    REC k or ALL REC latched: the track records IN k (`take_k`, the column a host writes to the
             tape's channel k) and its output monitors the input, as a deck's armed track does;
  playing_k  PLAY k or ALL PLAY latched (and not armed): the track plays the tape (`track_k_sample`, the
             caller's lookup at `position`; 0 on a blank tape);
  out_k      LEVEL k times the armed input or the playing tape, else 0 V;
and the stereo mix: MIX L and R sum each out_k panned by PAN k (-1 left .. 1 right, linear) times MASTER.

The lamps: `rec_lamp_k` lit while armed, `play_lamp_k` while playing, `run_lamp` while the transport runs.

The LINK port (a tape mixer's commands in, the deck's status out): `link_play` plays every track as ALL PLAY does,
`link_arm` arms every track as ALL REC does, `link_stop` stops the transport whatever is latched, and
`link_locate` sends the tape to `link_locate_to` seconds. The status back is `position`, `run_lamp` and
`link_armed` (any track armed).
"""
import sympy as sp

from crt_law_kit import LawSystem, s

TRACKS = 4
LAW = LawSystem()
half = sp.Rational(1, 2)
stopped = s("link_stop") > half
armed = [((s(f"rec_{k}") > half) | (s("rec_all") > half) | (s("link_arm") > half)) & ~stopped
         for k in range(1, TRACKS + 1)]
playing = [((s(f"play_{k}") > half) | (s("play_all") > half) | (s("link_play") > half)) & ~armed[k - 1] & ~stopped
           for k in range(1, TRACKS + 1)]
running = sp.Or(*armed, *playing)
advanced = s("position") + s("dt")
LAW.let("position_next", sp.Piecewise(
    (s("link_locate_to"), s("link_locate") > half),
    (sp.Piecewise((advanced - s("length"), (s("length") > 0) & (advanced >= s("length"))), (advanced, True)),
     running),
    (s("position"), True)))
mix_l, mix_r = 0, 0
for k in range(1, TRACKS + 1):
    source = sp.Piecewise((s(f"in_{k}"), armed[k - 1]), (s(f"track_{k}_sample"), playing[k - 1]), (0, True))
    LAW.let(f"out_{k}", s(f"level_{k}")*source)
    LAW.let(f"take_{k}", sp.Piecewise((s(f"in_{k}"), armed[k - 1]), (0, True)))
    LAW.let(f"take_{k}_armed", sp.Piecewise((1, armed[k - 1]), (0, True)))
    LAW.let(f"rec_lamp_{k}", sp.Piecewise((1, armed[k - 1]), (0, True)))
    LAW.let(f"play_lamp_{k}", sp.Piecewise((1, playing[k - 1]), (0, True)))
    mix_l += s(f"out_{k}")*(1 - s(f"pan_{k}"))/2
    mix_r += s(f"out_{k}")*(1 + s(f"pan_{k}"))/2
LAW.let("mix_left", s("master")*mix_l)
LAW.let("mix_right", s("master")*mix_r)
LAW.let("run_lamp", sp.Piecewise((1, running), (0, True)))
LAW.let("link_armed", sp.Piecewise((1, sp.Or(*armed)), (0, True)))

TRACK_COLUMNS = [c for k in range(1, TRACKS + 1)
                 for c in (f"out_{k}", f"take_{k}", f"take_{k}_armed", f"rec_lamp_{k}", f"play_lamp_{k}")]
STAGES = (("tracks", ["position_next", *TRACK_COLUMNS]),
          ("mix", ["mix_left", "mix_right", "run_lamp", "link_armed"]))

PARAMS = dict(position=0.0, length=0.0, play_all=0.0, rec_all=0.0, master=0.8, mix_left=0.0, mix_right=0.0,
              run_lamp=0.0, link_play=0.0, link_stop=0.0, link_arm=0.0, link_locate=0.0, link_locate_to=0.0,
              link_armed=0.0,
              **{f"{c}_{k}": v for k in range(1, TRACKS + 1)
                 for c, v in (("play", 0.0), ("rec", 0.0), ("level", 0.8), ("pan", 0.0), ("in", 0.0),
                              ("out", 0.0), ("take", 0.0), ("rec_lamp", 0.0), ("play_lamp", 0.0))},
              **{f"track_{k}_sample": 0.0 for k in range(1, TRACKS + 1)},
              **{f"take_{k}_armed": 0.0 for k in range(1, TRACKS + 1)})


def stage_laws():
    return LAW.stage_laws(STAGES)


#: the caller's lookups (data, not law): track k's value on the tape where the transport is
LOOKUPS = {f"track_{k}_sample": {"media": "tape", "kind": "audio", "channel": k - 1, "at": ["position"]}
           for k in range(1, TRACKS + 1)}
MEDIA_SETS = {"tape": {"length": "duration"}}

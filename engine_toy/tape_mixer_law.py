"""The tape-sync mixer's law: four cassette four-tracks on LINK ports, their stereo mixes summed.

For each deck d (1 .. 4):
  commands out on its LINK: `link_d_play` while PLAY d or ALL PLAY is latched, `link_d_stop` while STOP d or ALL
             STOP is held, `link_d_arm` while ARM d is latched, `link_d_locate` while LOCATE is held, with
             `link_d_locate_to` the LOCATE knob's point (s);
  status in:  `deck_d_position` (s), `deck_d_running`, `deck_d_armed`: the deck's RUN and ARM lamps here;
  audio in:   `deck_d_left`, `deck_d_right` (the deck's MIX OUT), times LEVEL d, balanced by PAN d (-1 .. 1).
MIX L and R are the sum times MASTER. The COUNTER shows the SELECT deck's tape position.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

DECKS = 4
LAW = LawSystem()
half = sp.Rational(1, 2)
mix_l, mix_r = 0, 0
for d in range(1, DECKS + 1):
    LAW.let(f"link_{d}_play", sp.Piecewise((1, (s(f"play_{d}") > half) | (s("all_play") > half)), (0, True)))
    LAW.let(f"link_{d}_stop", sp.Piecewise((1, (s(f"stop_{d}") > half) | (s("all_stop") > half)), (0, True)))
    LAW.let(f"link_{d}_arm", sp.Piecewise((1, s(f"arm_{d}") > half), (0, True)))
    LAW.let(f"link_{d}_locate", sp.Piecewise((1, s("locate") > half), (0, True)))
    LAW.let(f"link_{d}_locate_to", s("locate_to"))
    LAW.let(f"run_lamp_{d}", sp.Piecewise((1, s(f"deck_{d}_running") > half), (0, True)))
    LAW.let(f"arm_lamp_{d}", sp.Piecewise((1, s(f"deck_{d}_armed") > half), (0, True)))
    pan = s(f"pan_{d}")
    mix_l += s(f"level_{d}")*s(f"deck_{d}_left")*sp.Min(1, 1 - pan)
    mix_r += s(f"level_{d}")*s(f"deck_{d}_right")*sp.Min(1, 1 + pan)
LAW.let("mix_left", s("master")*mix_l)
LAW.let("mix_right", s("master")*mix_r)
LAW.let("counter", sp.Piecewise(*((s(f"deck_{d}_position"), s("select") < d - half) for d in range(1, DECKS)),
                                (s(f"deck_{DECKS}_position"), True)))

LINK_COLUMNS = [f"link_{d}_{w}" for d in range(1, DECKS + 1) for w in ("play", "stop", "arm", "locate", "locate_to")]
LAMP_COLUMNS = [f"{c}_{d}" for d in range(1, DECKS + 1) for c in ("run_lamp", "arm_lamp")]
STAGES = (("transport", [*LINK_COLUMNS, *LAMP_COLUMNS, "counter"]),
          ("mix", ["mix_left", "mix_right"]))

PARAMS = dict(all_play=0.0, all_stop=0.0, locate=0.0, locate_to=0.0, master=0.8, select=1.0, counter=0.0,
              mix_left=0.0, mix_right=0.0,
              **{c: 0.0 for c in LINK_COLUMNS + LAMP_COLUMNS},
              **{f"{c}_{d}": v for d in range(1, DECKS + 1)
                 for c, v in (("play", 0.0), ("stop", 0.0), ("arm", 0.0), ("level", 0.8), ("pan", 0.0))},
              **{f"deck_{d}_{c}": 0.0 for d in range(1, DECKS + 1)
                 for c in ("position", "running", "armed", "left", "right")})


def stage_laws():
    return LAW.stage_laws(STAGES)

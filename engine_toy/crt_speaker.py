"""The passive speaker's law: the amplifier's output into a two-way cabinet,
and the cheap band detectors that move its cones.

  drive      the input, at `volume` (1: a passive cabinet has no level of
             its own; the receiver's amplifier sets it). It is what the
             page plays out of the computer's speaker on this cabinet's
             side;
  low        a one-pole low-pass of the drive at `crossover` hertz: the
             woofer's band; the tweeter's is the drive less it;
  woofer, tweeter
             each band's envelope: it rises at once to the band's
             magnitude and decays with time constant `release` (a peak
             detector), the cone's travel as a share of full excursion.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

LAW = LawSystem()
drive = LAW.let("drive", s("volume")*s("input"))
alpha = 1 - sp.exp(-2*sp.pi*s("crossover")*s("dt"))
low = LAW.let("low_next", s("low") + alpha*(drive - s("low")))
decay = sp.exp(-s("dt")/s("release"))
LAW.let("woofer_next", sp.Max(sp.Abs(low), decay*s("woofer")))
LAW.let("tweeter_next", sp.Max(sp.Abs(drive - low), decay*s("tweeter")))

STAGES = (("speaker", ["drive", "low_next", "woofer_next", "tweeter_next"]),)

PARAMS = dict(input=0.0, volume=1.0, crossover=800.0, release=0.05, low=0.0, woofer=0.0,
              tweeter=0.0)


def stage_laws():
    return LAW.stage_laws(STAGES)

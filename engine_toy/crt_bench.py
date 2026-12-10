"""The CRT bench: the lab scope with two tone generators stacked on it, each
patched into a scope channel by its own BNC cable.

Every instrument stands on the one below by its feet: an instrument's ground
anchor lands on the lower one's stacking seat (lab_instrument), slid along
it until the two front panels are flush. The upper
generator feeds CH2 (X), the lower CH1, the lower's SYNC goes to EXT TRIG,
and the lower's REF OUT to the upper's REF IN on the back, so the two
generators share one 10 MHz reference and a Lissajous figure between them
stands still. Each cable routes itself (bench_cables).

A page names each instrument by its placement ("scope", "tone_ch1",
"tone_ch2"): the generators are one design, and which channel one drives is
its placement's, so their settings are `tone_ch1/frequency` and the like.
"""
from __future__ import annotations

import numpy as np

import oscilloscope_parts as scope
import tone_generator_parts as tone
from bench_cables import bnc_cable
from light_table_scene import Placement, compose
from modular_assembly import AssembledMachine

#: the patch cables: (name, from socket, to socket, slack)
PATCHES = (("patch_ch1", "tone_ch1/tone-generator.output.centre",
            "scope/drive/scope_amplifier.ch1_jack.centre", 0.25),
           ("patch_ch2", "tone_ch2/tone-generator.output.centre",
            "scope/drive/scope_amplifier.ch2_jack.centre", 0.25),
           ("patch_sync", "tone_ch1/tone-generator.sync_output.centre",
            "scope/drive/scope_amplifier.ext_trigger_jack.centre", 0.3),
           ("patch_ref", "tone_ch1/tone-generator.ref_output.centre",
            "tone_ch2/tone-generator.ref_input.centre", 0.6))


def _ports(doc):
    return {p["identity"]: p for n in doc["nodes"] for p in n.get("ports", ())}


def _stand_on(lower_doc, upper_machine, name):
    """The placement that stands `upper_machine` on `lower_doc`'s seat."""
    seat = next(p for p in _ports(lower_doc).values() if p.get("port_role") == "instrument-seat"
                and p["identity"].endswith("stack_seat") and _top(lower_doc, p))
    stand = next(p for p in _ports(upper_machine.build_graph()).values()
                 if p.get("port_role") == "ground-anchor")
    at = np.asarray(seat["position"]) - np.asarray(stand["position"])
    # pushed back to the front: its front panel flush with the one below
    at[2] = _front(lower_doc, seat) - _front(upper_machine.build_graph(), stand)
    return Placement(name, upper_machine, tuple(at.tolist()))


def _front(doc, port):
    """The front face z of the instrument owning `port` (its front panel's)."""
    prefix = port["identity"].rsplit("/", 1)[0] + "/" if "/" in port["identity"] else ""
    return max(n["reference_position"][2] for n in doc["nodes"]
               if n.get("hull") == "front-panel" and n["identity"].startswith(prefix))


def _top(doc, port):
    """Is this seat the highest in the document (the top of the stack)?"""
    seats = [p for p in _ports(doc).values() if p.get("port_role") == "instrument-seat"]
    return port["position"][1] >= max(p["position"][1] for p in seats) - 1e-12


def crt_bench():
    """The bench as one machine: three instruments and four cables."""
    placements = [Placement("scope", scope.oscilloscope(), (0.0, 0.0, 0.0))]
    for name in ("tone_ch1", "tone_ch2"):
        placements.append(_stand_on(compose(placements), tone.tone_generator(), name))
    doc = compose(placements)
    ports = _ports(doc)
    cables = [Placement(name, bnc_cable(name, ports[a], ports[b], slack_fraction=slack),
                        (0.0, 0.0, 0.0))
              for name, a, b, slack in PATCHES]
    doc = compose([*placements, *cables])
    doc.update(identity="crt-bench", label="CRT bench")
    return AssembledMachine("crt-bench", "CRT bench",
                            "A lab scope with two tone generators stacked on it, patched into "
                            "CH1, CH2 and EXT TRIG, the generators sharing one reference.", doc)


BENCH_PARTS = {"crt-bench": crt_bench}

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
import raster_source_parts as raster
import tone_generator_parts as tone
from bench_cables import bnc_cable, machine_box, plug_box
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


def stacked_bench(identity, label, note, stack, patches, *, cabled=True):
    """A bench: `stack` (placement name, machine) bottom up, each standing on
    the one below, and `patches` (name, from socket, to socket, slack), each
    a BNC cable routed round the instruments and the other plugs. Uncabled,
    the stack alone: the photograph a machine page draws its cables over."""
    (bottom, machine), *upper = stack
    placements = [Placement(bottom, machine, (0.0, 0.0, 0.0))]
    for name, machine in upper:
        placements.append(_stand_on(compose(placements), machine, name))
    doc = compose(placements)
    ports = _ports(doc)
    # what each cable can meet: the instruments' boxes, and every other plug
    machines = [machine_box(doc, pl.name) for pl in placements]
    plugs = {(name, end): plug_box(ports[socket]) for name, a, b, _s in patches
             for end, socket in (("a", a), ("b", b))}
    if not cabled:
        doc.update(identity=identity, label=label)
        return AssembledMachine(identity, label, note, doc)
    cables = [Placement(name, bnc_cable(name, ports[a], ports[b], slack_fraction=slack,
                                        boxes=machines + [box for (other, _e), box in plugs.items()
                                                          if other != name]),
                        (0.0, 0.0, 0.0))
              for name, a, b, slack in patches]
    doc = compose([*placements, *cables])
    doc.update(identity=identity, label=label)
    return AssembledMachine(identity, label, note, doc)


def crt_bench():
    """The tone bench: the scope, two generators and four cables."""
    return stacked_bench(
        "crt-bench", "CRT bench",
        "A lab scope with two tone generators stacked on it, patched into CH1, CH2 and "
        "EXT TRIG, the generators sharing one reference.",
        [("scope", scope.oscilloscope()), ("tone_ch1", tone.tone_generator()),
         ("tone_ch2", tone.tone_generator())], PATCHES)


#: the picture monitor's patches: X and Y into the X-Y inputs, Z round the
#: back into the Z axis
RASTER_PATCHES = (("patch_x", "raster/raster-source.x_output.centre",
                   "scope/drive/scope_amplifier.ch2_jack.centre", 0.25),
                  ("patch_y", "raster/raster-source.y_output.centre",
                   "scope/drive/scope_amplifier.ch1_jack.centre", 0.25),
                  ("patch_z", "raster/raster-source.z_output.centre",
                   "scope/chassis/crt-oscilloscope.z_axis_input.centre", 0.35))


def raster_bench():
    """The picture monitor: the scope with the raster source on it."""
    return stacked_bench(
        "crt-raster-bench", "CRT picture bench",
        "A lab scope in X-Y with the raster video source stacked on it: X OUT to CH2, "
        "Y OUT to CH1, Z OUT round the back to the Z axis.",
        [("scope", scope.oscilloscope()), ("raster", raster.raster_source())], RASTER_PATCHES)


#: everything at once: each tone generator into a raster source input, the
#: raster source into the scope. SCAN OFF: the raster source passes the two
#: tones through (a Lissajous figure); RUN: the picture, moved by the tones.
FULL_PATCHES = (("patch_tone_x", "tone_ch1/tone-generator.output.centre",
                 "raster/raster-source.x_input.centre", 0.25),
                ("patch_tone_y", "tone_ch2/tone-generator.output.centre",
                 "raster/raster-source.y_input.centre", 0.25),
                *RASTER_PATCHES,
                # the line sync, for a timebase look at the ramps (X-Y off)
                ("patch_sync", "raster/raster-source.sync_output.centre",
                 "scope/drive/scope_amplifier.ext_trigger_jack.centre", 0.3),
                # one clock: the raster source leads, the generators chained
                # from it on the back, so the tones stand still against the frame
                ("patch_ref_1", "raster/raster-source.ref_output.centre",
                 "tone_ch1/tone-generator.ref_input.centre", 0.6),
                ("patch_ref_2", "tone_ch1/tone-generator.ref_output.centre",
                 "tone_ch2/tone-generator.ref_input.centre", 0.6))


def full_bench(*, cabled=True):
    """The scope, the raster source and two tone generators, all patched."""
    return stacked_bench(
        "crt-full-bench", "CRT full bench",
        "The lab scope with the raster video source and two tone generators stacked on it: "
        "each generator into a raster source input, the raster source into CH1, CH2 and "
        "the Z axis, its line sync to EXT TRIG; its 10 MHz reference leads, chained "
        "through both generators. With SCAN off the raster source passes the tones through.",
        [("scope", scope.oscilloscope()), ("raster", raster.raster_source()),
         ("tone_ch1", tone.tone_generator()), ("tone_ch2", tone.tone_generator())], FULL_PATCHES,
        cabled=cabled)


BENCH_PARTS = {"crt-bench": crt_bench, "crt-raster-bench": raster_bench,
               "crt-full-bench": full_bench,
               # the full bench without its cables: the machine page's photograph
               "crt-full-bench/uncabled": lambda: full_bench(cabled=False)}

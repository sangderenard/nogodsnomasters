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

import amplifier_parts as amp
import half_width_parts as half
import lab_instrument as lab
import rack_cabinet
import rack_parts as rack
import rack_ground
import rack_power
import oscilloscope_parts as scope
import raster_source_parts as raster
import speaker_parts as speaker
import tone_generator_parts as tone
from bench_cables import bnc_cable, machine_box, plug_box
from light_table_parts import _machine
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


#: the clear space between the stack and a machine standing beside it
BESIDE_GAP = 0.012


def _ports(doc):
    return {p["identity"]: p for n in doc["nodes"] for p in n.get("ports", ())}


def _stand_on(lower_doc, upper_machine, name, on=None, dx=0.0):
    """The placement that stands `upper_machine` on the top seat of
    `lower_doc` (of the instrument placed as `on`, if named), slid `dx`
    along it."""
    seat = next(p for p in _ports(lower_doc).values() if p.get("port_role") == "instrument-seat"
                and p["identity"].endswith("stack_seat")
                and (p["identity"].startswith(f"{on}/") if on else _top(lower_doc, p)))
    stand = next(p for p in _ports(upper_machine.build_graph()).values()
                 if p.get("port_role") == "ground-anchor")
    at = np.asarray(seat["position"]) - np.asarray(stand["position"])
    at[0] += dx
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


def stacked_bench(identity, label, note, stack, patches, *, beside=(), cabled=True, setup=None):
    """A bench: `stack` bottom up, each entry (placement name, machine)
    standing on the one below, or (name, machine, on, dx) standing on the
    instrument placed as `on`, slid `dx` across (a row of narrower ones);
    `beside` (name, build(height), side) floor-standing machines built from
    the stack's height (which they may take or ignore) to its left (-1) or
    right (+1), their fronts flush with the
    bottom one's; and `patches` (name, from socket, to socket, slack), each
    a BNC cable routed round the instruments and the other plugs. Uncabled,
    the stack alone: the photograph a machine page draws its cables over."""
    (bottom, machine), *upper = stack
    placements = [Placement(bottom, machine, (0.0, 0.0, 0.0))]
    for entry in upper:
        name, machine, *where = entry
        placements.append(_stand_on(compose(placements), machine, name, *where))
    if beside:
        doc = compose(placements)
        lo, hi = machine_box(doc)
        base_lo, base_hi = machine_box(doc, bottom)
        front = max(n["reference_position"][2] for n in doc["nodes"]
                    if n.get("hull") == "front-panel" and n.get("placement") == bottom)
        for name, build, side in beside:
            m = build(hi[1])
            graph = m.build_graph()
            m_lo, m_hi = machine_box(graph)
            m_front = max(n["reference_position"][2] for n in graph["nodes"]
                          if n.get("hull") == "front-panel")
            x = (hi[0] + BESIDE_GAP - m_lo[0]) if side > 0 else (lo[0] - BESIDE_GAP - m_hi[0])
            placements.append(Placement(name, m, (x, 0.0, front - m_front)))
    doc = compose(placements)
    ports = _ports(doc)
    # what each cable can meet: the instruments' boxes, and every other plug
    machines = [machine_box(doc, pl.name) for pl in placements]
    plugs = {(name, end): plug_box(ports[socket]) for name, a, b, _s in patches
             for end, socket in (("a", a), ("b", b))}
    if not cabled:
        doc.update(identity=identity, label=label, setup=dict(setup or {}))
        return AssembledMachine(identity, label, note, doc)
    cables = [Placement(name, bnc_cable(name, ports[a], ports[b], slack_fraction=slack,
                                        boxes=machines + [box for (other, _e), box in plugs.items()
                                                          if other != name]),
                        (0.0, 0.0, 0.0))
              for name, a, b, slack in patches]
    doc = compose([*placements, *cables])
    doc.update(identity=identity, label=label, setup=dict(setup or {}))
    return AssembledMachine(identity, label, note, doc)


def machine_front_units(machine):
    """The rack units a machine's rack-form front panel takes."""
    return next(n for n in machine.build_graph()["nodes"]
                if n.get("hull") == "front-panel" and n.get("rack"))["rack"]["units"]


def rack_views(doc, units, cabinet):
    """The frames a rack is shown in beside its whole picture: its cabinet
    (closed, whatever the door's opening), or the bare rack; and the rack's
    interior, every unit at the width of its opening, which a page scrolls."""
    rlo, rhi = machine_box(doc, "rack")
    lo, hi = rlo, rhi
    if cabinet is not None:     # the enclosure round the rack's front, its door shut
        clo, chi = machine_box(rack_cabinet.rack_cabinet(units).build_graph())
        lo, hi = np.minimum(lo, clo).tolist(), np.maximum(hi, chi).tolist()
    half = 0.5 * lab.RACK_OPENING + rack.RAIL_FACE
    bottom = rack.bottom_of_units()
    return [{"name": "cabinet", "box_m": [list(lo), list(hi)]},
            {"name": "interior", "scroll": True,
             "box_m": [[-half, bottom, rlo[2]], [half, bottom + units * lab.RACK_U, rhi[2]]]}]


def _rack_support(name, machine, at, u, rack_meta, rack_units):
    """What holds `machine` (placed at `at`, its lowest unit at slot `u`) up
    at the back: chassis slides when its sides are tapped for them, else a
    pair of support angles under its case, front rails to rear (rack_parts).
    An assembly of inserts rests on its host's pan, the widest one; a
    machine with no pan at all, or whose case leaves no room under it for a
    ledge, is held by its ears alone."""
    graph = machine.build_graph()
    pans = [n for n in graph["nodes"] if n.get("hull") == "bottom-pan"]
    pan = max(pans, key=lambda n: n["body_half_extent_m"][0], default=None)
    if pan is None:
        return None
    units_tall = rack_meta["units"]
    m = _machine(f"{name}-support", f"{name} support", "What holds the unit up at the back.")
    if rack_meta.get("slides_m"):
        back = next(n for n in graph["nodes"] if n.get("hull") == "back-panel")
        hx = back["body_half_extent_m"][0] + lab.SHEET
        zf = pan["reference_position"][2] + pan["body_half_extent_m"][2] + at[2]
        zb = back["reference_position"][2] - back["body_half_extent_m"][2] + at[2]
        parts, lines = rack.slides(name, u, units_tall, hx, back["reference_position"][1] + at[1], zf, zb,
                                   rack_units=rack_units)
    else:
        ledge_top = pan["reference_position"][1] - pan["body_half_extent_m"][1] + at[1]
        # a half-rack unit has a rail on its outer side only
        sides = ("left", "right") if rack_meta.get("width", 1.0) == 1.0 else (rack_meta.get("side"),)
        try:
            parts, lines = rack.support_angles(name, u, units_tall, ledge_top, rack_units=rack_units, sides=sides)
        except ValueError:
            # its case sits on its lowest unit's edge: no ledge fits under
            # it, and it is held by its ears (and the unit below) alone
            return None
    m.parts, m.lines = parts, lines
    return m


def racked_bench(identity, label, note, units, rows, patches, *, beside=(), cabled=True, setup=None,
                 cabinet=None, dressed=False):
    """A rack: an equipment rack `units` tall with `rows` bottom up, each a
    list of (placement name, machine in its rack form): one full-width
    instrument, or two half-rack ones side by side. Each hangs on the front
    rails by its ears (its rack origin on the slot of its lowest unit), its
    panel on the rails' face. `beside` and `patches` as in stacked_bench:
    floor-standing machines to its sides, each built from the rack's height
    (a machine may take or ignore it), their fronts flush with its front, and
    the BNC cables.

    The rows are hung deepest at the bottom, shallowest at the top (a row as
    deep as its deepest machine; equal depths keep their order), so from the
    camera's height behind the rack no machine's back hides the sockets of
    the ones under it.

    `cabinet`: None for an open rack, or the door's opening in degrees for a
    rack closed in a cabinet (rack_cabinet). In a cabinet the instruments
    hang at the top of the rack and steel blanks fill the units under them.

    `dressed`: the patch cables as built and hung: stock lengths, each
    relaxed to rest and baked (cable_bake), turned plugs (a right-angle one
    where a straight plug would bend the cable too tight), a colour band
    dealt from the palette on both plugs and a masking-tape label at each
    end naming the cable once."""
    def depth(row):
        return max(float(np.subtract(*machine_box(machine.build_graph())[::-1])[2]) for _name, machine in row)

    rows = sorted(rows, key=depth, reverse=True)
    frame = rack.equipment_rack(units)
    placements = [Placement("rack", frame, (0.0, 0.0, 0.0))]
    used = sum(max(machine_front_units(machine) for _name, machine in row) for row in rows)
    if used > units:
        raise ValueError(f"{identity}: its rows take {used}U of a {units}U rack")
    u = 0
    if cabinet is not None:
        u = units - used
        enclosure = rack_cabinet.rack_cabinet(units, door_open_deg=float(cabinet))
        enclosure.parts += rack_cabinet.blank_panels("rack-cabinet", 0, u)
        placements.append(Placement("cabinet", enclosure, (0.0, 0.0, 0.0)))
    for row in rows:
        tallest = 0
        for name, machine in row:
            front = next(n for n in machine.build_graph()["nodes"]
                         if n.get("hull") == "front-panel" and n.get("rack"))
            at = np.asarray(rack.slot(u)) - np.asarray(front["rack"]["origin_m"])
            at[2] += 2 * rack.HOLE_HALF * 0.1          # proud of the rails' hole marks
            placements.append(Placement(name, machine, tuple(at.tolist())))
            held = _rack_support(name, machine, at, u, front["rack"], units)
            if held is not None:
                placements.append(Placement(f"{name}_support", held, (0.0, 0.0, 0.0)))
            tallest = max(tallest, front["rack"]["units"])
        u += tallest
    for name, build, side in beside:
        m = build(rack.rack_height(units))
        graph = m.build_graph()
        m_lo, m_hi = machine_box(graph)
        m_front = max(n["reference_position"][2] for n in graph["nodes"] if n.get("hull") == "front-panel")
        x = (rack.OUTSIDE_HALF + BESIDE_GAP - m_lo[0]) if side > 0 else (-rack.OUTSIDE_HALF - BESIDE_GAP - m_hi[0])
        placements.append(Placement(name, m, (x, 0.0, 0.01 - m_front)))
    # the mains: a zero-U strip on the rear right rail, its circuit the law
    # every instrument's inlet meets on its cord (rack_power)
    strip = rack_power.power_strip(units * lab.RACK_U,
                                   x=0.5 * lab.RACK_OPENING + 0.5 * rack.RAIL_FACE,
                                   z=-rack.REAR_RAILS - rack.RAIL_SHEET - rack_power.STRIP_HALF[2],
                                   bottom=rack.bottom_of_units())
    placements.append(Placement("power_strip", strip, (0.0, 0.0, 0.0)))
    doc = compose(placements)
    doc.update(identity=identity, label=label, setup=dict(setup or {}), views=rack_views(doc, units, cabinet))
    if not cabled:
        return AssembledMachine(identity, label, note, doc)
    ports = _ports(doc)
    # what a cable hangs clear of: each machine's box (not the rack's frame,
    # its cabinet, or the supports under the units, inside the rack, whose
    # boxes would span it)
    machines = [machine_box(doc, pl.name) for pl in placements
                if pl.name not in ("rack", "cabinet") and not pl.name.endswith("_support")]
    plugs = {(name, end): plug_box(ports[socket]) for name, a, b, _s in patches
             for end, socket in (("a", a), ("b", b))}
    dress = {}
    if dressed:
        from bench_cables import band_colour, jack_name
        dress = {name: {"baked": True, "band": band_colour(i), "label": f"{jack_name(a)} > {jack_name(b)}"}
                 for i, (name, a, b, _s) in enumerate(patches)}
    cables = [Placement(name, bnc_cable(name, ports[a], ports[b], slack_fraction=slack,
                                        boxes=machines + [box for (other, _e), box in plugs.items()
                                                          if other != name], **dress.get(name, {})),
                        (0.0, 0.0, 0.0))
              for name, a, b, slack in patches]
    # a cord from the strip to every instrument's inlet (rack_power), routed
    # like the patch cables round the machines and the plugs
    power = [Placement(name, cord, (0.0, 0.0, 0.0)) for name, cord in rack_power.power_cords(doc, machines)]
    # the earth: a strap from every instrument's CHASSIS screw to the rack's
    # bar, the bar's stud to the strip's earth screw (rack_ground), and the
    # network solved into the strip's earth law
    earth = [Placement(name, lead, (0.0, 0.0, 0.0)) for name, lead in rack_ground.earth_straps(doc, machines)]
    bond = rack_ground.earth_bond(doc)
    if bond is not None:
        earth.append(Placement(bond[0], bond[1], (0.0, 0.0, 0.0)))
    doc = compose([*placements, *cables, *power, *earth])
    rack_power.wire_strip(doc)
    rack_ground.wire_ground(doc)
    doc.update(identity=identity, label=label, setup=dict(setup or {}), views=rack_views(doc, units, cabinet))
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


#: the whole bench: the A/V sampler is its one file reader. Its picture goes
#: out as RGB video with its key through the receiver (VIDEO 1, VIDEO OUT;
#: the key waits there for a keyer) into the raster scan generator's R, G and
#: B IN, which locks to it and drives the scope's Z with the channel its
#: CHANNEL switch picks; its sound goes into the
#: receiver (AUDIO 1, its SOURCE), whose REC OUT meets the tones at the A/B
#: switch (A the tones, B the sound), whose outputs move the picture through
#: the raster's X and Y IN. The scope's X and Y preamp outputs return to the
#: receiver's tape monitor (MONITOR IN, read a frame late, the one cable that
#: closes the loop); PRE OUT drives the speakers with the SOURCE or, on
#: MONITOR, what the scope draws.
AB = "ab/ab-switch"
RX = "receiver/chassis/av-receiver"
WHOLE_PATCHES = (("patch_tone_a1", "tone_ch1/tone-generator.output.centre", f"{AB}.in_a_1.centre", 0.4),
                 ("patch_tone_a2", "tone_ch2/tone-generator.output.centre", f"{AB}.in_a_2.centre", 0.4),
                 ("patch_sample_l", "sampler/stereo-sampler.left_output.centre", f"{RX}.audio_1_left.centre", 0.4),
                 ("patch_sample_r", "sampler/stereo-sampler.right_output.centre", f"{RX}.audio_1_right.centre", 0.4),
                 *((f"patch_video_{w}", f"sampler/stereo-sampler.video_{w}_output.centre",
                    f"{RX}.video_1_{w}.centre", 0.4) for w in ("r", "g", "b", "key")),
                 ("patch_rec_l", f"{RX}.rec_left.centre", f"{AB}.in_b_1.centre", 0.4),
                 ("patch_rec_r", f"{RX}.rec_right.centre", f"{AB}.in_b_2.centre", 0.4),
                 *((f"patch_monitor_{c}", f"{RX}.video_output_{c}.centre",
                    f"raster/raster-source.video_{c}.centre", 0.4) for c in ("r", "g", "b")),
                 ("patch_ab_x", f"{AB}.out_1.centre", "raster/raster-source.x_input.centre", 0.35),
                 ("patch_ab_y", f"{AB}.out_2.centre", "raster/raster-source.y_input.centre", 0.35),
                 *FULL_PATCHES[2:],
                 # the scope's X and Y preamp outputs to the receiver's tape monitor return: with
                 # MONITOR on, the speakers play the tones the picture is drawn with
                 ("patch_monitor_l", "scope/chassis/crt-oscilloscope.x_preamp_output.centre",
                  f"{RX}.monitor_in_left.centre", 0.4),
                 ("patch_monitor_r", "scope/chassis/crt-oscilloscope.y_preamp_output.centre",
                  f"{RX}.monitor_in_right.centre", 0.4),
                 ("patch_speaker_l", f"{RX}.pre_left.centre", "speaker_left/speaker-cabinet.input.centre", 0.3),
                 ("patch_speaker_r", f"{RX}.pre_right.centre", "speaker_right/speaker-cabinet.input.centre", 0.3))


#: the studio bench's starting point, its instruments' own settings
#: (`<placement>/<column>`): the scope in X-Y; the raster sized to the round
#: faceplate (113 x 85 mm, its corners 70 mm from the centre inside the 73 mm
#: phosphor); the position knobs trim the beam's standing offset (earth field)
#: back to the centre. A bench declares it (its graph's `setup`); a page starts
#: from it.
STUDIO_SETUP = {"scope/xy_mode": 1.0,
                "raster/raster_x_amplitude": 1.01, "raster/raster_y_amplitude": 0.557,
                "scope/x_position_voltage": 19.0, "scope/y_position_voltage": -5.8}
#: the speakers turned up from the scope's preamp level, to be heard; the
#: receiver starts on MONITOR, the scope's preamp outputs
SPEAKER_SETUP = {"speaker_left/volume": 10.0, "speaker_right/volume": 10.0, "receiver/monitor": 1.0}


#: the studio bench's instruments in their rack forms, a row each (the A/B
#: switch and sampler side by side in half-rack panels); racked_bench hangs
#: them deepest at the bottom
def _rack_rows(needle_left=0.0, needle_right=0.0, lcd_glyphs=None, lcd_k=None):
    lcd_glyphs = lcd_glyphs or {}
    lcd_k = lcd_k or {}
    return [[("receiver", amp.amplifier({}, needle_left=needle_left, needle_right=needle_right))], [("scope", scope.oscilloscope(mount={}))],
            [("raster", raster.raster_source({}))],
            [("tone_ch1", tone.tone_generator({}, lcd_glyphs=lcd_glyphs.get("tone_ch1"),
                                             lcd_k=lcd_k.get("tone_ch1", False)))],
            [("tone_ch2", tone.tone_generator({}, lcd_glyphs=lcd_glyphs.get("tone_ch2"),
                                             lcd_k=lcd_k.get("tone_ch2", False)))],
            [("ab", half.ab_switch({"width": 0.5, "side": "left"})),
             ("sampler", half.stereo_sampler({"width": 0.5, "side": "right"}))]]


def whole_bench(*, cabled=True, needle_left=0.0, needle_right=0.0,
                lcd_glyphs=None, lcd_k=None, control_angles=None, dressed=False):
    """Every instrument in its rack form in a 16U rack, a bookshelf speaker
    each side."""
    machine = racked_bench(
        "crt-whole-bench", "CRT studio rack",
        "The studio bench's instruments in their rack forms in a 16U rack: the A/V receiver at "
        "the bottom, the scope, the raster scan generator and the two tone generators, the A/B "
        "switch and the A/V sampler in half-rack panels on top; a bookshelf speaker each side. "
        "The sampler's picture goes through the receiver to the raster, which drives the scope; "
        "its sound through the receiver to the speakers, and back to the A/B switch, which picks "
        "tones or the sound to move the picture.",
        16, _rack_rows(needle_left, needle_right, lcd_glyphs, lcd_k), WHOLE_PATCHES,
        beside=(("speaker_left", lambda _height: speaker.speaker_cabinet("left"), -1),
                ("speaker_right", lambda _height: speaker.speaker_cabinet("right"), 1)),
        cabled=cabled, setup={**STUDIO_SETUP, **SPEAKER_SETUP}, dressed=dressed)
    if control_angles:
        from rack_control_pose import pose_knob
        for identity, angle in control_angles.items():
            pose_knob(machine, identity, angle)
    return machine


#: a full-height rack: 42 units, the instruments at its top
CABINET_UNITS = 42


def cabinet_bench(*, door_open_deg=0.0, cabled=True):
    """The whole bench's instruments at the top of a 42U rack closed in a
    smoked glass cabinet, blanks under them, a bookshelf speaker on the floor
    each side; the door open `door_open_deg` degrees."""
    return racked_bench(
        "crt-cabinet-bench", "CRT studio cabinet",
        "The studio rack's instruments at the top of a full-height 42U rack in a cabinet with a "
        "smoked glass door, steel blanks filling the units under them, a bookshelf speaker on "
        "the floor each side.",
        CABINET_UNITS, _rack_rows(0.0, 0.0, None, None), WHOLE_PATCHES,
        beside=(("speaker_left", lambda _height: speaker.speaker_cabinet("left"), -1),
                ("speaker_right", lambda _height: speaker.speaker_cabinet("right"), 1)),
        cabled=cabled, setup={**STUDIO_SETUP, **SPEAKER_SETUP}, cabinet=door_open_deg)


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
               "crt-full-bench/uncabled": lambda: full_bench(cabled=False),
               "crt-whole-bench": whole_bench,
               "crt-whole-bench/uncabled": lambda: whole_bench(cabled=False),
               "crt-cabinet-bench": cabinet_bench,
               # the cabinet's photographs: the door closed, and open 100 degrees
               "crt-cabinet-bench/closed": lambda: cabinet_bench(cabled=False),
               "crt-cabinet-bench/open": lambda: cabinet_bench(door_open_deg=100.0, cabled=False)}

#: what a bench's machine page photographs, and at what size: its uncabled
#: form by default (the page draws the cables); a cabinet open, so its
#: interior shows (the page darkens what the closed door covers), at a size
#: its scrolled interior is legible at, standing on the studio floor (the
#: photography table off; Studio takes the underlight and background light
#: with it)
PAGE_PHOTOGRAPHS = {"crt-cabinet-bench": {"part": "crt-cabinet-bench/open", "width": 3200, "height": 3200,
                                          "table": {"version": 2, "enabled": False}}}

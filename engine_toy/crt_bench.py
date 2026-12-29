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
from bench_cables import bnc_cable, machine_box, plug_box, speaker_wire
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


def stacked_bench(identity, label, note, stack, patches, *, beside=(), cabled=True, setup=None, extras=None):
    """A bench: `stack` bottom up, each entry (placement name, machine)
    standing on the one below, or (name, machine, on, dx) standing on the
    instrument placed as `on`, slid `dx` across (a row of narrower ones);
    `beside` (name, build(height), side) floor-standing machines built from
    the stack's height (which they may take or ignore) to its left (-1) or
    right (+1), their fronts flush with the
    bottom one's; and `patches` (name, from socket, to socket, slack), each
    a BNC cable routed round the instruments and the other plugs. Uncabled,
    the stack alone: the photograph a machine page draws its cables over.
    `extras`: a function of the cabled bench (its document) returning more
    placements (other cables), as racked_bench's."""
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
    if extras is not None:
        doc = compose([*placements, *cables, *extras(doc)])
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


def _region(port, back):
    """Where a socket is, for a cable's passage: "front" (on a front panel),
    "rear" (inside the rack's depth, behind), or "left"/"right" (beside
    the rack)."""
    x, _y, z = port["position"]
    if abs(x) > rack.OUTSIDE_HALF:
        return "left" if x < 0 else "right"
    return "front" if z > -0.03 else "rear"


def _passage(pa, pb, back, style, brush):
    """The points a cable from socket `pa` to `pb` must pass to get between
    them through the rack's walls: [(point, direction a toward b)].
    Front to rear: through the brush panel's slot and straight back along
    its empty unit (enclosed), or out round the side of the frame (open).
    Rear or front to a machine beside: round the rack's corner."""
    ra, rb = _region(pa, back), _region(pb, back)
    pa_, pb_ = np.asarray(pa["position"]), np.asarray(pb["position"])
    ymid = 0.5 * (pa_[1] + pb_[1])
    if {ra, rb} == {"front", "rear"}:
        sign = -1.0 if ra == "front" else 1.0                # travel along z, a toward b
        if style == "enclosed":
            x, yb = brush
            pts = [((x, yb, 0.004), (0.0, 0.0, sign)), ((x, yb, back + 0.02), (0.0, 0.0, sign))]
        else:
            front = pa_ if ra == "front" else pb_
            sx = 1.0 if front[0] >= 0 else -1.0
            vx = sx * (rack.OUTSIDE_HALF + 0.02)
            pts = [((vx, ymid, 0.03), (0.0, 0.0, sign)), ((vx, ymid, back - 0.03), (0.0, 0.0, sign))]
        return pts if ra == "front" else pts[::-1]
    side = {"left", "right"} & {ra, rb}
    inner = ({"front", "rear"} & {ra, rb})
    if len(side) == 1 and len(inner) == 1:
        sx = -1.0 if side == {"left"} else 1.0
        z = back - 0.04 if inner == {"rear"} else 0.06
        d = (sx, 0.0, 0.0) if ra in ("front", "rear") else (-sx, 0.0, 0.0)
        return [((sx * (rack.OUTSIDE_HALF + 0.03), ymid, z), d)]
    return []


def _through_patch_panel(patches, ports, back, couplers):
    """`patches` with each front-to-back one split at a coupler of the patch
    panel: (name, front socket, the coupler's front) and (name_rear, the
    coupler's back, rear socket), the couplers dealt left to right in the
    order of the front sockets."""
    def front_and_rear(a, b):
        return (a, b) if _region(ports[a], back) == "front" else (b, a)
    crossing = [(n, *front_and_rear(a, b), s) for n, a, b, s in patches
                if {_region(ports[a], back), _region(ports[b], back)} == {"front", "rear"}]
    if len(crossing) > len(couplers):
        raise ValueError(f"{len(crossing)} cables cross the rack; its patch panel has {len(couplers)} couplers")
    crossing.sort(key=lambda c: ports[c[1]]["position"][0])
    # couplers spread across the panel, kept in order
    step = max(1, len(couplers) // max(1, len(crossing)))
    chosen = [couplers[min(len(couplers) - 1, k * step + (len(couplers) - step * len(crossing)) // 2)]
              for k in range(len(crossing))]
    split = {}
    for (n, f, r, s), (fid, rid, _x) in zip(crossing, chosen):
        split[n] = [(n, f, f"patch_panel/{fid}.centre", s), (f"{n}_rear", f"patch_panel/{rid}.centre", r, s)]
    out = []
    for p in patches:
        out += split.get(p[0], [p])
    return out


def _rear_patch_offsets(doc, ports, draft):
    if draft is None or draft.rear_board is None:
        return {}
    from workbench import MOVABLE_FITTINGS

    placed = {node["identity"]:node for node in doc["nodes"]}
    stock = next(part for part in draft.machine.parts if part.identity == draft.patterns.back.part)
    fittings = {part.identity for part in draft.machine.parts if part.part_role in MOVABLE_FITTINGS}
    offsets = {}
    for identity,port in ports.items():
        owner,_,part = port["part"].rpartition("/")
        if part not in fittings or placed[port["part"]].get("panel_mount",{}).get("face") != "back":
            continue
        plate = placed.get(f"{owner}/{stock.identity}")
        if not plate or not np.allclose(plate["body_half_extent_m"],stock.half_extent_m,atol=1e-6):
            continue
        axes = np.asarray(plate.get("box_axes",np.eye(3)))
        offsets[identity] = plate["identity"],part,axes.tolist()
    return offsets


def route_rear_patch(recipe, moves):
    """Seat the original patch lead from its rack routing constraints and stock length."""
    from bench_cables import patch_cable_jacket

    sockets = []
    for port,fitting in zip(recipe["sockets"],recipe["fittings"],strict=True):
        if fitting is not None:
            part,axes = fitting
            move = moves.get(part,(0.,0.))
            port = {**port,"position":(np.asarray(port["position"])+np.asarray([*move,0.]) @ axes*.001).tolist()}
        sockets.append(port)
    route = bnc_cable(recipe["name"],*sockets,**recipe["options"])
    patch_cable_jacket(route)
    return route


def racked_bench(identity, label, note, units, rows, patches, *, beside=(), cabled=True, setup=None,
                 cabinet=None, dressed=False, rack_style="enclosed", passage="patch-panel", floor_rows=(),
                 aux_strips=(), aux_loads=None, extras=None, keep_order=False, power_drop=None, binder=True,rear_draft=None,
                 remote_wall=False, mau=True, ledger_path=None, ring_fitted=()):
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
    end naming the cable once.

    `rack_style`: "enclosed" (side panels and a top: cables may not pass
    them) or "open" (a bare four-post frame). Every cable gets a valid way
    between the rack's front and its back, `passage`:
      * "patch-panel" (the default): a 1U BNC patch panel takes the first
        free unit (the rack grows a unit if none is free); a front-to-back
        patch becomes two cables, the front one onto a coupler's front jack
        and a short one from its back jack to the rear socket, the coupler
        passing signal and shield through (bench_laws, rack_ground);
      * "brush": a 1U brush panel instead, each such cable through its slot
        (in an open frame, round the frame's side).
    A cable to a machine beside the rack goes round its corner.

    `binder`: mount the rack manual on the cabinet door or the right front post.

    `extras`: a function of the composed rack (its document) returning more
    placements to add to it: what stands beside the rack and is wired to
    what is in it (a battery bank and its harness), placed from where the
    rack's ports turned out to be.

    `keep_order`: hang `rows` bottom up as given instead of deepest lowest (a console shelf whose pulled-out
    drawer is no measure of where it belongs).

    `floor_rows`: rows hung from the rack's bottom unit up, under everything
    else (heavy gear: a UPS), blanks between them and the rest in a cabinet.

    POWER: the rack's strip on the rear right rail feeds every instrument's
    inlet. With a UPS racked (ups_parts), the strip's cord goes into the
    UPS's first battery-backed outlet and the UPS's own cord to the wall:
    the UPS takes over the rack's supply. `aux_strips` adds strips on the
    rear left rail, each fed as named: "ups-backed" (the UPS's next backed
    outlet), "ups-bypass" (its pass-through, surge-only outlet: loads that
    need no battery) or "wall" (a separately solved strip with its own cord).
    Named `aux_loads` patch instrument inlets to outlets on a specified
    zero-based auxiliary strip.
    With `remote_wall`, the containing room supplies the wall cords.

    `mau`: an IBM 8228 (token_ring_parts) in the rack's top two units: its RING IN and RING OUT are the rack table's
    Input and Output, and its lobes carry the rack's stack to and from its machines (stack_chain). The rack grows
    the units it needs."""
    def depth(row):
        return max(float(np.subtract(*machine_box(machine.build_graph())[::-1])[2]) for _name, machine in row)

    if not keep_order:
        rows = sorted(rows, key=depth, reverse=True)
    floor_rows = list(floor_rows)
    floor_used = sum(max(machine_front_units(machine) for _name, machine in row) for row in floor_rows)
    used = sum(max(machine_front_units(machine) for _name, machine in row) for row in rows) + floor_used
    if used > units:
        raise ValueError(f"{identity}: its rows take {used}U of a {units}U rack")
    walled = rack_style == "enclosed" or cabinet is not None
    brush_u = None
    import token_ring_parts as token_ring
    brush = bool((walled or passage == "patch-panel") and cabled and patches)
    mau_units = token_ring.MAU_UNITS if mau else 0
    if used + brush + mau_units > units:                   # no free units: the rack grows them
        units = used + brush + mau_units
    if brush:
        brush_u = (units - mau_units - (used - floor_used) - 1) if cabinet is not None else used
    mau_u = units - mau_units                              # the hub takes the rack's top
    frame = rack.equipment_rack(units, style=rack_style)
    if binder and cabinet is None:
        rack_cabinet.mount_side_binder(frame, units)
    placements = [Placement("rack", frame, (0.0, 0.0, 0.0))]
    u = 0
    if cabinet is not None:
        u = units - used
        enclosure = rack_cabinet.rack_cabinet(units, door_open_deg=float(cabinet), binder=binder)
        u = units - mau_units - (used - floor_used)
        enclosure.parts += rack_cabinet.blank_panels("rack-cabinet", floor_used, u if brush_u is None else brush_u)
        placements.append(Placement("cabinet", enclosure, (0.0, 0.0, 0.0)))
    order = [(row, None) for row in rows]
    if floor_rows:
        order = [(row, k) for k, row in enumerate(floor_rows)] + order
        top_u = u if cabinet is not None else floor_used
        u = 0
    import office_store
    orders = office_store.load_orders(ledger_path)
    for row, floor_k in order:
        if floor_rows and floor_k is None and u < top_u:
            u = top_u                          # the floor rows done: on to the rest
        tallest = 0
        for name, machine in row:
            if name in ring_fitted or office_store.ordered(identity, name, orders):
                machine = office_store.prebuilt_dropin(machine)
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
    mau_ports = {}
    if mau:
        hub, mau_ports = token_ring.ibm_8228(f"{identity}-8228", mau_u)
        placements.append(Placement("mau", hub, (0.0, 0.0, 0.0)))
    brush_slot, couplers = None, []
    if brush_u is not None and passage == "patch-panel":
        panel, couplers = rack.bnc_patch_panel("bnc-patch-panel", brush_u)
        placements.append(Placement("patch_panel", panel, (0.0, 0.0, 0.0)))
        brush_slot = (0.0, rack.bottom_of_units() + (brush_u + 0.5) * lab.RACK_U - 0.004)
    elif brush_u is not None:
        panel, centre = rack.brush_panel("brush-panel", brush_u)
        placements.append(Placement("brush_panel", panel, (0.0, 0.0, 0.0)))
        brush_slot = centre
    for name, build, side in beside:
        m = build(rack.rack_height(units))
        graph = m.build_graph()
        m_lo, m_hi = machine_box(graph)
        m_front = max(n["reference_position"][2] for n in graph["nodes"] if n.get("hull") == "front-panel")
        x = (rack.OUTSIDE_HALF + BESIDE_GAP - m_lo[0]) if side > 0 else (-rack.OUTSIDE_HALF - BESIDE_GAP - m_hi[0])
        placements.append(Placement(name, m, (x, 0.0, 0.01 - m_front)))
    # the mains: a zero-U strip on the rear right rail, its circuit the law
    # every instrument's inlet meets on its cord (rack_power)
    strip_z = -rack.REAR_RAILS - rack.RAIL_SHEET - rack_power.STRIP_HALF[2]
    strip = rack_power.power_strip(units * lab.RACK_U, x=0.5 * lab.RACK_OPENING + 0.5 * rack.RAIL_FACE, z=strip_z,
                                   bottom=rack.bottom_of_units())
    placements.append(Placement("power_strip", strip, (0.0, 0.0, 0.0)))
    for k, feed in enumerate(aux_strips):            # added strips down the rear left rail
        live = feed == "wall"
        extra = rack_power.power_strip(units * lab.RACK_U, x=-(0.5 * lab.RACK_OPENING + 0.5 * rack.RAIL_FACE) + 0.05 * k,
                                       z=strip_z - 0.05 * k, bottom=rack.bottom_of_units(),
                                       identity=f"aux-strip-{k}", law=live, side="output" if live else "aux-output")
        placements.append(Placement(f"aux_strip_{k}", extra, (0.0, 0.0, 0.0)))
    installed = [{"identity": name, "label": machine.label} for row, _floor in order for name,machine in row]
    installed.extend({"identity": placement.name, "label": placement.machine.label}
                     for placement in placements if placement.name in {"power_strip","patch_panel","brush_panel","mau"}
                     or placement.name.startswith("aux_strip_"))
    for placement in placements:
        if placement.name not in {"rack","cabinet"}:
            continue
        for part in placement.machine.parts:
            if part.attributes.get("rack_binder"):
                part.attributes.update(rack_manual_title=label,rack_manual_machines=installed)
    doc = compose(placements)
    doc.update(identity=identity, label=label, setup=dict(setup or {}), views=rack_views(doc, units, cabinet))
    if not cabled:
        return AssembledMachine(identity, label, note, doc)
    ports = _ports(doc)
    # what a cable hangs clear of: each machine's box (not the rack's frame,
    # its cabinet, or the supports under the units, inside the rack, whose
    # boxes would span it)
    machines = [machine_box(doc, pl.name) for pl in placements
                if pl.name not in ("rack", "cabinet", "brush_panel", "patch_panel")
                and not pl.name.endswith("_support")]
    walls = rack.wall_boxes(units, style=rack_style)
    back = -rack.REAR_RAILS
    if couplers:
        patches = _through_patch_panel(patches, ports, back, couplers)
    # the brush's slot shared out along it, in the order of the cables' front ends
    def front_x(a, b):
        return ports[a]["position"][0] if _region(ports[a], back) == "front" else ports[b]["position"][0]
    crossing = sorted((n for n, a, b, _s in patches
                       if {_region(ports[a], back), _region(ports[b], back)} == {"front", "rear"}),
                      key=lambda n: next(front_x(a, b) for m_, a, b, _s in patches if m_ == n))
    half = 0.5 * rack.BRUSH_SLOT[0] - 0.02
    slot_x = {n: (-half + 2 * half * k / (len(crossing) - 1)) if len(crossing) > 1 else 0.0
              for k, n in enumerate(crossing)}
    via = {name: _passage(ports[a], ports[b], back, "enclosed" if walled else "open",
                          (slot_x.get(name, 0.0), brush_slot[1] if brush_slot else 0.0))
           for name, a, b, _s in patches}
    for name, a, b, _s in patches:
        if a.startswith("patch_panel/") and "rear_" in a:      # back along the panel's unit
            x = ports[a]["position"][0]
            via[name] = [((x, brush_slot[1], back + 0.03), (0.0, 0.0, -1.0))]
    plugs = {(name, end): plug_box(ports[socket]) for name, a, b, _s in patches
             for end, socket in (("a", a), ("b", b))}
    dress = {}
    if dressed:
        from bench_cables import band_colour, jack_name
        # the two halves of a cable split at the patch panel share its band
        bases = list(dict.fromkeys(name.removesuffix("_rear") for name, _a, _b, _s in patches))
        dress = {name: {"baked": True, "band": band_colour(bases.index(name.removesuffix("_rear"))),
                        "label": f"{jack_name(a)} > {jack_name(b)}"}
                 for name, a, b, _s in patches}
    def cable(name, a, b, slack):
        boxes = machines + walls + [box for (other, _e), box in plugs.items() if other != name]
        if a.endswith(".plus"):          # speaker wire: the pair of clips at each end
            minus = lambda p: ports[p.removesuffix(".plus") + ".minus"]   # noqa: E731
            return speaker_wire(name, ports[a], minus(a), ports[b], minus(b), slack_fraction=slack, boxes=boxes,
                                via=via[name], **dress.get(name, {}))
        return bnc_cable(name, ports[a], ports[b], slack_fraction=slack, boxes=boxes, via=via[name],
                         **dress.get(name, {}))
    offsets = _rear_patch_offsets(doc,ports,rear_draft)
    cables = []
    harness_routes = {}
    for name,a,b,slack in patches:
        cord = cable(name,a,b,slack)
        cables.append(Placement(name,cord,(0.,0.,0.)))
        affected = {socket:offsets[socket] for socket in (a,b) if socket in offsets}
        if not affected or a.endswith(".plus"):
            continue
        from itertools import combinations
        from bench_cables import patch_cable_jacket

        patch_cable_jacket(cord)
        length = cord.lines[0].attributes["cable_length_m"]
        plates = sorted({plate for plate,_,_ in affected.values()})
        boxes = machines + walls + [box for (other,_),box in plugs.items() if other != name]
        for count in range(1,len(plates)+1):
            for revised in combinations(plates,count):
                mask = sum(1<<plates.index(plate) for plate in revised)
                recipe = {"name":name,"sockets":[ports[a],ports[b]],
                          "fittings":[list(affected[s][1:]) if s in affected and affected[s][0] in revised else None
                                      for s in (a,b)],
                          "options":{"slack_fraction":slack,"boxes":np.asarray(boxes).tolist(),"via":via[name],
                                     "length":length,**dress.get(name,{})},
                          "origin":[0.,0.,0.],"axes":np.eye(3).tolist()}
                route = route_rear_patch(recipe,rear_draft.moves_mm)
                route.lines.clear()          # only the original cable owns the circuit
                placement = f"{name}.rear-{mask}"
                for part in route.parts:
                    harness_routes[f"{placement}/{part.identity}"] = {"lead":name,"plates":plates,"revised":list(revised),
                        "grip":bool(part.attributes.pop("connected_to",None))}
                harness_routes[f"{placement}/{route.parts[0].identity}"]["recipe"] = recipe
                cables.append(Placement(placement,route,(0.,0.,0.)))
    # a cord from the strip to every instrument's inlet (rack_power), routed
    # like the patch cables round the machines and the plugs
    power = [Placement(name, cord, (0.0, 0.0, 0.0))
             for name, cord in rack_power.power_cords(doc, machines, aux_loads=aux_loads)]
    # the earth: a strap from every instrument's CHASSIS screw to the rack's
    # bar, the bar's stud to the strip's earth screw (rack_ground), and the
    # network solved into the strip's earth law
    earth = [Placement(name, lead, (0.0, 0.0, 0.0)) for name, lead in rack_ground.earth_straps(doc, machines)]
    bond = rack_ground.earth_bond(doc)
    if bond is not None:
        earth.append(Placement(bond[0], bond[1], (0.0, 0.0, 0.0)))
    final = [*placements, *cables, *power, *earth]
    doc = compose(final)
    strip_nodes = [n for n in doc["nodes"] if n["identity"].startswith("power_strip/") or
                   n["identity"].endswith("power-strip.body")]
    if strip_nodes:                       # the strip's breaker and its cord: into the UPS if there is one, else the wall
        from light_table_parts import _machine
        feeds = []
        ups_out = rack_power.ups_outlets(doc)
        backed = [o for o in ups_out if o[2]]
        bypass = [o for o in ups_out if not o[2]]
        supply = _machine("strip_supply", "Strip supply", "The strip's breaker and its cord.")
        if backed:
            supply.parts = rack_power.strip_feed(strip_nodes, backed.pop(0))
            if not remote_wall:
                ups_nodes = [n for n in doc["nodes"] if n.get("mains_input")]
                wall = _machine("ups_supply", "UPS supply", "The UPS's own cord to the wall.")
                wall.parts = rack_power.ups_wall_cord(ups_nodes,ceiling=power_drop)
                feeds.append(Placement("ups_supply", wall, (0.0, 0.0, 0.0)))
        else:
            supply.parts = rack_power.strip_supply(strip_nodes,ceiling=power_drop,remote_wall=remote_wall)
        feeds.append(Placement("strip_supply", supply, (0.0, 0.0, 0.0)))
        for k, feed in enumerate(aux_strips):
            nodes_k = [n for n in doc["nodes"] if n["identity"].startswith(f"aux_strip_{k}/")]
            m_k = _machine(f"aux_strip_{k}_supply", f"Added strip {k + 1} supply", f"Its cord: {feed}.")
            pool = backed if feed == "ups-backed" else bypass if feed == "ups-bypass" else []
            if pool:
                m_k.parts = rack_power.strip_feed(nodes_k, pool.pop(0), prefix=f"aux-strip-{k}")
            else:
                if feed != "wall":
                    raise ValueError(f"{identity}: no free {feed} outlet for added strip {k + 1}")
                m_k.parts = rack_power.strip_supply(nodes_k,run_m=0.7+0.1*k,prefix=f"aux-strip-{k}",
                                                    ceiling=power_drop,remote_wall=remote_wall)
            feeds.append(Placement(f"aux_strip_{k}_supply", m_k, (0.0, 0.0, 0.0)))
        final += feeds
        doc = compose(final)
    # The rack's stack: its machines' stack cards and the stack cables, top machine to bottom (stack_chain).
    stacked = [name for row, _floor in reversed(order) for name, _m in row]
    doc = compose([*final, stack_chain(doc, stacked, identity, mau_ports),
                   *(extras(doc) if extras is not None else ())])
    for node in doc["nodes"]:
        if route := harness_routes.get(node["identity"]):
            node["rear_harness"] = route
    rack_power.wire_strip(doc)
    rack_ground.wire_ground(doc)
    doc.update(identity=identity, label=label, setup=dict(setup or {}), views=rack_views(doc, units, cabinet))
    return AssembledMachine(identity, label, note, doc)


STACK_CARD_HALF = (0.0015, 0.022, 0.046)    # the stack card on a machine's left side: thin in x, two connectors on it
STACK_PORT_DZ = 0.022                        # STACK IN toward the front, STACK OUT toward the back
STACK_RELIEF = 0.018                         # a stack cable's strain relief: short, beside the machine
RACK_SIDE_RUN = 0.262                        # how far left of centre the stack cables run up and down inside the rack


def stack_chain(doc, names, rack_identity, mau_ports=None):
    """A rack is a table and each machine in it a table under the one above it: the rack's stack comes in at its top,
    runs down through every machine, top to bottom, and leaves at its bottom. Each machine shows it on its stack card,
    on its left side as one faces its front plate: two IBM Data Connectors, STACK IN where the stack comes into its
    table and STACK OUT where it leaves. The stack cables between them are the stack itself, no FIFO (a stack cable's
    contract is 'medium stack').

    The rack's own Input and Output are its 8228's RING IN and RING OUT (`mau_ports`, token_ring_parts), FIFO
    connectors for linking racks conventionally: lobe 1 runs down to the top machine's STACK IN, and the bottom
    machine's STACK OUT back up to lobe 2. Without an 8228 the chain's ends hang free. `names`: the machines'
    placements, top to bottom."""
    import connector_bin as cbin
    import synth_rack_parts
    from room_parts import _box
    harness = _machine("stack", "Rack stack", "The rack's table stack: each machine's stack card and the stack cables.")
    case_x = -lab.case_half((synth_rack_parts.PANEL_ROOM_HALF_WIDTH - 0.004, 0.01), 0.3)[0]
    ports = []
    for name in names:
        own = {n.get("stack_port"): n for n in doc["nodes"]
               if n.get("placement") == name and n.get("stack_port")}
        if {"in", "out"} <= set(own):                 # the ports are fitted in the machine's case
            face = -(cbin.IBM_DC["nose"] + .5 * cbin.IBM_DC["body"])
            ports.append({end: (np.asarray(own[end]["reference_position"], np.float64) + np.array((face, 0.0, 0.0)),
                                np.array((-1.0, 0.0, 0.0))) for end in ("in", "out")})
            continue
        lo, hi = machine_box(doc, name)
        x = max(float(lo[0]), case_x) - STACK_CARD_HALF[0]
        y = 0.5 * (float(lo[1]) + float(hi[1]))
        z = float(hi[2]) - 0.12
        hy = min(STACK_CARD_HALF[1], 0.5 * (float(hi[1]) - float(lo[1])) - 0.001)
        card = f"{name}.stack_card"
        harness.parts.append(_box(card, (x - STACK_CARD_HALF[0], y - hy, z - STACK_CARD_HALF[2]),
                                  (x + STACK_CARD_HALF[0], y + hy, z + STACK_CARD_HALF[2]),
                                  "fr4-laminate", role="stack-card", stack_card=name))
        ends = {}
        for end, dz in (("in", STACK_PORT_DZ), ("out", -STACK_PORT_DZ)):
            at = np.array((x - STACK_CARD_HALF[0], y, z + dz))
            con = cbin.ibm_data_connector(f"{card}.stack_{end}", tuple(at.tolist()), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                                          mount="panel", flange=False)
            con[0].attributes.update(stack_port=end, stack_machine=name, label=f"STACK {end.upper()}")
            harness.parts.extend(con)
            ends[end] = (at + np.array((-0.0080, 0.0, 0.0)), np.array((-1.0, 0.0, 0.0)))   # face, outward
        ports.append(ends)

    def plug(tag, face, out):
        """A cable's IBM Data Connector mated to the port whose face is at `face`, facing `out`; returns where its
        cable leaves the relief."""
        parts = cbin.ibm_data_connector(tag, tuple(face.tolist()), tuple(out.tolist()), (0.0, 1.0, 0.0),
                                        relief=STACK_RELIEF)
        for part in parts:
            part.attributes["service_cable"] = tag.rpartition(".")[0]
        parts[0].attributes["stack_plugged"] = True
        harness.parts.extend(parts)
        return face + out * (cbin.IBM_DC["nose"] + cbin.IBM_DC["body"] + STACK_RELIEF)

    def cable(tag, a, b, link):
        """A stack cable from port `a` to port `b` (each (face, outward)), down the rack's left side."""
        ea, eb = plug(f"{tag}.a", *a), plug(f"{tag}.b", *b)
        route = [ea]
        for e, (face, out) in ((ea, a), (eb, b)):
            if out[2] > 0.5:                                   # a front port (the hub): forward, then out to the side
                route_e = [e + (0.0, 0.0, 0.01), np.array((-RACK_SIDE_RUN, e[1], e[2] + 0.01)),
                           np.array((-RACK_SIDE_RUN, e[1], e[2] - 0.05))]
            else:                                              # a stack card: straight out to the side run
                route_e = [np.array((-RACK_SIDE_RUN, e[1], e[2]))]
            if e is ea:
                route += route_e
            else:
                route += route_e[::-1]
        route.append(eb)
        harness.parts.append(cbin._tube(tag, route, 0.0045, "pvc-grey-dark", role="stack-cable", service_cable=tag,
                                        stack_cable={"medium": "stack", **link}))

    if ports:
        for k in range(len(names) - 1):
            cable(f"stack_{k + 1}", ports[k]["out"], ports[k + 1]["in"], {"from": names[k], "to": names[k + 1]})
        if mau_ports:
            out_front = np.array((0.0, 0.0, 1.0))
            lobe_in, lobe_out = mau_ports["1"][1], mau_ports["2"][1]
            cable("stack_in", (lobe_in, out_front), ports[0]["in"],
                  {"from": f"{rack_identity}.ring_in", "to": names[0], "rack": rack_identity, "lobe": "1"})
            cable("stack_out", ports[-1]["out"], (lobe_out, out_front),
                  {"from": names[-1], "to": f"{rack_identity}.ring_out", "rack": rack_identity, "lobe": "2"})
    return Placement("stack", harness, (0.0, 0.0, 0.0))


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
                 # speaker wire from the receiver's amplifier to each passive speaker's clips
                 ("speaker_wire_l", f"{RX}.speaker_left.plus", "speaker_left/speaker-cabinet.input.plus", 0.3),
                 ("speaker_wire_r", f"{RX}.speaker_right.plus", "speaker_right/speaker-cabinet.input.plus", 0.3))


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
SPEAKER_SETUP = {"receiver/monitor": 1.0}


#: the studio bench's instruments in their rack forms, a row each (the A/B
#: switch and sampler side by side in half-rack panels); racked_bench hangs
#: them deepest at the bottom
def _rack_rows(needle_left=0.0, needle_right=0.0, lcd_glyphs=None, lcd_k=None, *, live_lcd=False):
    lcd_glyphs = lcd_glyphs or {}
    lcd_k = lcd_k or {}
    return [[("receiver", amp.amplifier({}, needle_left=needle_left, needle_right=needle_right))], [("scope", scope.oscilloscope(mount={}))],
            [("raster", raster.raster_source({}))],
            [("tone_ch1", tone.tone_generator({}, lcd_glyphs=lcd_glyphs.get("tone_ch1"),
                                             lcd_k=lcd_k.get("tone_ch1", False), live_lcd=live_lcd))],
            [("tone_ch2", tone.tone_generator({}, lcd_glyphs=lcd_glyphs.get("tone_ch2"),
                                             lcd_k=lcd_k.get("tone_ch2", False), live_lcd=live_lcd))],
            [("ab", half.ab_switch({"width": 0.5, "side": "left"})),
             ("sampler", half.stereo_sampler({"width": 0.5, "side": "right"}))]]


def whole_bench(*, cabled=True, needle_left=0.0, needle_right=0.0,
                lcd_glyphs=None, lcd_k=None, control_angles=None, dressed=False, rack_style="enclosed",
                passage="patch-panel"):
    """Every instrument in its rack form in a 16U rack, a bookshelf speaker
    each side; `rack_style` enclosed or open (rack_parts.RACK_STYLES)."""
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
        cabled=cabled, setup={**STUDIO_SETUP, **SPEAKER_SETUP}, dressed=dressed, rack_style=rack_style,
        passage=passage)
    if control_angles:
        from rack_control_pose import pose_knob
        for identity, angle in control_angles.items():
            pose_knob(machine, identity, angle)
    return machine


#: a full-height rack: 42 units, the instruments at its top
CABINET_UNITS = 42


def cabinet_bench(*, door_open_deg=0.0, cabled=True, dressed=False, power_drop=None, speakers=True, binder=True,
                  live_lcd=False,rear_draft=None):
    """The whole bench's instruments at the top of a 42U rack closed in a
    smoked glass cabinet, blanks under them, a bookshelf speaker on the floor
    each side; the door open `door_open_deg` degrees."""
    rows = _rack_rows(live_lcd=live_lcd)
    if live_lcd:
        import back_panel
        import front_panel

        for row in rows:
            for name, instrument in row:
                if name in ("tone_ch1", "tone_ch2"):
                    front_panel.fit(instrument)
                    back_panel.fit(instrument)
    return racked_bench(
        "crt-cabinet-bench", "CRT studio cabinet",
        "The studio rack's instruments at the top of a full-height 42U rack in a cabinet with a "
        "smoked glass door, steel blanks filling the units under them, a bookshelf speaker on "
        "the floor each side.",
        CABINET_UNITS, rows,
        [patch for patch in WHOLE_PATCHES if speakers or not patch[2].startswith("speaker_")],
        beside=(("speaker_left", lambda _height: speaker.speaker_cabinet("left"), -1),
                ("speaker_right", lambda _height: speaker.speaker_cabinet("right"), 1)) if speakers else (),
        cabled=cabled, setup={**STUDIO_SETUP, **SPEAKER_SETUP}, cabinet=door_open_deg, dressed=dressed,
        power_drop=power_drop, binder=binder, rear_draft=rear_draft)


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
               "crt-whole-bench/open": lambda: whole_bench(rack_style="open"),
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

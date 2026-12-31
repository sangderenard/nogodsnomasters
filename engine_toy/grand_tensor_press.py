"""Manual whole-sheet press and its compiled AbstractTensor material law."""
from __future__ import annotations

import math
from dataclasses import dataclass


IDENTITY = "grand-tensor-press"
RACK_UNITS = 4
DEPTH_M = .31
SHEET_M = (.297, .210)
SCREW_LEAD_M = .002
OPEN_GAP_M = .008
PAPER_M = .00025


@dataclass(frozen=True)
class PressStroke:
    """Platen travel, with one contact event per close/open stroke."""

    turns: float = 0.0

    @property
    def max_turns(self):
        return (OPEN_GAP_M - PAPER_M) / SCREW_LEAD_M

    @property
    def gap_m(self):
        return OPEN_GAP_M - self.turns * SCREW_LEAD_M

    def turn(self, delta_turns):
        if not math.isfinite(delta_turns):
            raise ValueError("expected finite handwheel travel")
        next_turns = min(self.max_turns, max(0., self.turns + delta_turns))
        contact = self.turns < self.max_turns and next_turns == self.max_turns
        return PressStroke(next_turns), contact


def grand_tensor_press(stroke=PressStroke(), *, paper_loaded=False):
    """Full-width open-frame rack press with a handwheel and a screw platen."""
    import connector_bin as fittings
    import fabricator
    import lab_instrument as lab
    from light_table_parts import _contact, _machine
    from studio_mounts import _turned

    name = IDENTITY
    machine = _machine(name, "Grand Tensor Press",
                       "Handwheel screw press with simultaneous plate transfer and ink soak.")
    half_h = .5 * (RACK_UNITS * lab.RACK_U - lab.RACK_CLEARANCE) - .001
    y = half_h + .008
    front = DEPTH_M / 2
    box = fabricator._box
    plate_x, plate_z = (edge / 2 + .006 for edge in SHEET_M)
    bed_top = .045
    crown_bottom, hub_y = .121, .151
    frame = "black_anodize"
    plate_face = bed_top + .002 + stroke.gap_m
    bed = box(f"{name}.bed", (0., bed_top - .009, 0.), (.205, .009, front), frame,
              hull="wrapper", role="press-bed")
    fascia = box(f"{name}.fascia", (0., y, front), (.207, half_h, .003), frame,
                 hull="front-panel", shape="rounded-loft", loft_half_m=[.207, half_h],
                 loft_normal=[0., 0., 1.], loft_u=[1., 0., 0.], loft_radius_m=.003,
                 loft_profile_m=[[0., -.003], [0., .002]], loft_cap=True,
                 loft_hole_m=[0., .001, .193, .065, .008])
    machine.parts.extend([bed, fascia])
    machine.parts.append(box(f"{name}.crown", (0., crown_bottom + .009, 0.),
                             (.205, .009, .104), frame))
    for side in (-1, 1):
        machine.parts.extend([
            box(f"{name}.column_{side}", (.181 * side, .083, 0.),
                (.024, .038, .102), frame),
            box(f"{name}.sheet_guide_{side}", (side * (plate_x + .003), bed_top + .002, .018),
                (.003, .002, .128), "brass", role="sheet-guide"),
        ])
    machine.parts.extend([
        box(f"{name}.tympan", (0., bed_top + .001, 0.), (plate_x, .001, plate_z),
            "black-nylon", role="tympan"),
        box(f"{name}.platen", (0., plate_face + .008, 0.),
            (plate_x, .006, plate_z), "steel-plate", role="platen",
            travel_axis=[0., -1., 0.], travel_m=OPEN_GAP_M - PAPER_M),
        box(f"{name}.forme", (0., plate_face + .001, 0.),
            (.5 * SHEET_M[0], .001, .5 * SHEET_M[1]), "brass", role="printing-plate"),
        box(f"{name}.delivery", (0., bed_top - .003, front + .026),
            (plate_x, .003, .026), "black-nylon", role="sheet-delivery"),
    ])
    if paper_loaded:
        machine.parts.append(box(f"{name}.paper", (0., bed_top + .002 + PAPER_M / 2, 0.),
                                 (.5 * SHEET_M[0], PAPER_M / 2, .5 * SHEET_M[1]), "bond-paper",
                                 role="loaded-sheet", mass_kg=math.prod(SHEET_M) * .180))
    axis = (0., 1., 0.)
    platen_top = plate_face + .014
    wheel_y = hub_y - stroke.turns * SCREW_LEAD_M
    machine.parts.extend([
        _turned(f"{name}.screw", (0., platen_top, 0.), axis,
                [(0., 0.), (0., .012), (wheel_y - platen_top, .012), (wheel_y - platen_top, 0.)],
                "steel-plate", role="lead-screw", lead_m=SCREW_LEAD_M),
        _turned(f"{name}.boss", (0., wheel_y, 0.), axis,
                [(-.007, 0.), (-.007, .024), (.008, .024), (.008, 0.)], "brass"),
        _turned(f"{name}.handwheel", (0., wheel_y, 0.), axis,
                [(-.006, .080), (-.006, .090), (0., .094), (.006, .090), (.006, .080)],
                frame, role="handwheel", control_role="rotary", control_label="Press handwheel",
                rotation_axis=list(axis), turns=stroke.turns, screw_lead_m=SCREW_LEAD_M),
    ])
    for spoke in range(5):
        angle = math.tau * (spoke / 5 + stroke.turns)
        dx, dz = math.cos(angle), math.sin(angle)
        machine.parts.append(fittings._tube(
            f"{name}.spoke_{spoke}", [(.02 * dx, wheel_y, .02 * dz),
                                      (.085 * dx, wheel_y, .085 * dz)],
            .005, "brass", role="handwheel-spoke"))
    handle_angle = math.tau * stroke.turns
    handle = (.085 * math.cos(handle_angle), wheel_y + .004, .085 * math.sin(handle_angle))
    machine.parts.append(_turned(f"{name}.spinner", handle, axis,
                                 [(0., 0.), (0., .006), (.015, .006), (.017, .004), (.017, 0.)],
                                 "brass", role="handwheel-grip"))
    machine.parts.append(fabricator._label(f"{name}.name", "GRAND TENSOR PRESS",
                                         -.165, y + .070, front + .002, .004))
    for part in machine.parts[1:]:
        machine.lines.append(_contact(f"{part.identity}.in_press", bed.identity, part.identity))
    return lab.rack_form(machine, units=RACK_UNITS)


def sheet_law(plate, ground, mask, contact, footprint, wick, center, soak,
              soak_density, reflectance, detector, *, stages):
    """One pigment plane. Port shapes are defined by the compiled tile driver."""
    from grand_tensor_press_material import apply_stage

    transfer = apply_stage(stages, "transfer", plate=plate, ground=ground,
                           mask=mask, contact=contact)
    wet_columns = transfer.unfold2d((3, 3))
    h, w = transfer.shape[-2:]
    wet = (footprint @ wet_columns).reshape(1, 1, h - 2, w - 2)
    wet_neighbors = wet.unfold2d((3, 3))
    optical_kernel = apply_stage(stages, "optical_kernel", center=center, wick=wick,
                                 soak=soak, soak_density=soak_density)
    density = optical_kernel @ wet_neighbors
    film = apply_stage(stages, "reflectance", paper=reflectance, density=density)
    film = film.reshape(1, 1, h - 4, w - 4)
    return (detector @ film.unfold2d((2, 2), stride=(2, 2))).reshape((h - 4) // 2, (w - 4) // 2)

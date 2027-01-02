"""OSRAM TO90 blue diode and its in-game Ø11 mm Dark Studio carrier."""
import numpy as np

from connector_bin import _lathe
from drone_optical_pod import circle, housing_plate
from light_table_parts import _contact, _machine, _port, kit, laser_module
from machines import MachineLine
from scatter_cluster import X, Y, Z, _seat


PRODUCT = "https://ams-osram.com/products/lasers/color-lasers-eel/osram-metal-can-plpt9-450lc-e"
DATASHEET = "https://look.ams-osram.com/m/8992eec443b4ce2/original/PLPT9-450LC_E.pdf"
DRAWING = "C67062-A0376-A1-01"
PART = "PLPT9 450LC_E"
ORDER = "Q65113A7605"
MM = .001

# Datums and dimensions from manufacturer drawing C67062-A0376-A1-01, p. 9.
FLANGE_DIAMETER_M, BARREL_DIAMETER_M, SHOULDER_DIAMETER_M = (9.00 * MM, 6.64 * MM, 7.27 * MM)
FLANGE_DEPTH_M, CAN_DEPTH_M = (1.50 * MM, 2.85 * MM)
LEAD_LENGTH_M, LEAD_DIAMETER_M, LEAD_PITCH_M, LEAD_ROW_M = (6.50 * MM, .60 * MM, 2.54 * MM, 1.00 * MM)
EMISSION_FROM_FLANGE_M = 1.96 * MM
WINDOW_OUTSIDE_M, WINDOW_CLEAR_M = (3.50 * MM, 2.50 * MM)
MASS_KG = .00118
TE_AXIS = X


def electrical_reference():
    """Published typical point and terminal identity for game readouts."""
    return dict(part=PART, order_code=ORDER, source=f"{DATASHEET}#page=5",
                pin_source=f"{DATASHEET}#page=10", case_temperature_c=25.,
                pins={1: "cathode", 2: "anode"}, case_isolated=True, esd_protection="parallel Zener",
                optical_w=5.5, electrical_current_a=3.3, forward_drop_v=4.1,
                dissipated_w=8., junction_to_case_k_w=8.)


def optical_reference():
    """The raw rectangular far-field axes, measured outside the diode window."""
    return dict(source=f"{DATASHEET}#page=5", kind="edge-emitting-laser-diode",
                wavelength_nm=455., centroid_range_nm=[447., 463.], optical_w=5.5,
                divergence_full_1e2_deg={"parallel": 9., "perpendicular": 49.},
                polarization="TE", polarization_typ_ratio=100., collimated=False)


def _flange_outline():
    # Turned rim with the drawing's two 90° V keys and .4 mm-deep flat keys.
    r = FLANGE_DIAMETER_M / (2 * MM)
    axis = circle(X, Y, 1., n=192)
    slope = abs(axis[:, 0]) - abs(axis[:, 1])
    radial = np.minimum(r, np.divide(r - .65, slope, out=np.full(len(axis), np.inf), where=slope > 0.))
    keyed = abs(axis[:, 0] * radial) <= .5
    radial[keyed] = np.minimum(radial[keyed], (r - .4) / abs(axis[keyed, 1]))
    return axis * radial[:, None]


def _package(machine, front):
    """Place the package with +Z along its optical axis and +Y at drawing top."""
    flange_front = -CAN_DEPTH_M
    case_back = flange_front - FLANGE_DEPTH_M
    pin_locations = ((1, "cathode", +.5 * LEAD_PITCH_M), (2, "anode", -.5 * LEAD_PITCH_M))
    holes = [circle(X, Y, .56, n=32) + x / MM * X + LEAD_ROW_M / MM * Y for _, _, x in pin_locations]
    first = len(machine.parts)
    flange = housing_plate(machine, "plpt9.base", (front + .5 * (flange_front + case_back) * Z) / MM,
                           _flange_outline(), holes, FLANGE_DEPTH_M / MM, "stainless-steel",
                           "laser-diode-baseplate", None)
    heat_point = front + case_back * Z
    flange.attributes.update(product=PART, drawing=DRAWING, drawing_source=f"{DATASHEET}#page=9",
                             package_diameter_m=FLANGE_DIAMETER_M, package_mass_kg=MASS_KG,
                             case_isolated=True, thermal_case={"center_m": heat_point.tolist(),
                             "direction": (-Z).tolist(), "junction_to_case_k_w": 8.,
                             "source": f"{DATASHEET}#page=12"})
    r, shoulder = .5 * BARREL_DIAMETER_M, .5 * SHOULDER_DIAMETER_M
    window_r = .5 * WINDOW_OUTSIDE_M
    # The drawing specifies the outside profile. Internal wall and window
    # thickness are illustrative surfaces for the game cutaway.
    inner = r - .18 * MM
    lip = flange_front + .28 * MM
    can = _seat(machine, _lathe("plpt9.can", front, Z,
                [(flange_front, inner), (flange_front, shoulder), (lip, shoulder),
                 (lip, r), (-.1 * MM, r), (0., r - .12 * MM), (0., window_r),
                 (-.20 * MM, window_r), (-.20 * MM, inner), (flange_front, inner)],
                "stainless-steel", role="laser-diode-can", segments=96), flange)
    window = _seat(machine, _lathe("plpt9.window", front, Z,
                   [(-.20*MM, 0.), (-.20*MM, window_r), (0., window_r), (0., 0.)],
                   "FUSED-SILICA", role="laser-diode-window", segments=64,
                   optical_window={"form": "plane-parallel", "clear_diameter_m": WINDOW_CLEAR_M,
                                   "substrate": "illustrative transparent glazing"}), can)
    _port(window, "clear", "optical-aperture", front, Z, .5 * WINDOW_CLEAR_M, mating=False, role="beam-front")
    window.attributes["laser_source"] = dict(optical_reference(), direction=Z.tolist(), tangent=TE_AXIS.tolist(),
        face_center_m=front.tolist(), vertex_m=(front + (flange_front + EMISSION_FROM_FLANGE_M) * Z).tolist(),
        gain=0., transport="requires astigmatic source support")
    leads = {}
    for number, pole, x in pin_locations:
        at = heat_point + x * X + LEAD_ROW_M * Y
        name = f"plpt9.pin{number}"
        pin_r, seal_r = .5 * LEAD_DIAMETER_M, .56 * MM
        _seat(machine, _lathe(f"{name}.seal", at, Z,
              [(0., pin_r), (0., seal_r), (.27*MM, seal_r), (.27*MM, pin_r), (0., pin_r)],
              "porcelain-insulator", role="laser-diode-feedthrough", segments=32), flange)
        lead = _seat(machine, _lathe(name, at, Z,
                     [(-LEAD_LENGTH_M, 0.), (-LEAD_LENGTH_M, pin_r), (0., pin_r), (0., 0.)],
                     "brass", role="laser-diode-lead", segments=24, pin_number=number, terminal=pole), flange)
        _port(lead, pole, "electrical-contact", at - LEAD_LENGTH_M * Z, -Z, pin_r,
              mating=False, role=f"diode-{pole}")
        leads[pole] = lead
    mass = sum(p.mass_kg for p in machine.parts[first:])
    for p in machine.parts[first:]:
        p.mass_kg *= MASS_KG / mass
    return flange, heat_point, leads


def diode():
    """Bare package with the front window at local z=0."""
    machine = _machine("plpt9-450lc-e", f"OSRAM {PART}", "Bare blue TO90 edge emitter")
    _package(machine, .5 * FLANGE_DIAMETER_M * Y)
    return machine


def fitted_module():
    """Use the stock CPS envelope and rear contacts with a bare diode insert."""
    machine = laser_module(gain=0.)
    machine.identity = "plpt9-450lc-e-fitted"
    machine.label = f"OSRAM {PART} in Ø11 mm carrier"
    machine.note = "Removable bare-diode carrier for the Dark Studio clamp"
    can, back = machine.parts[:2]
    machine.parts = [can, back]
    machine.lines = [line for line in machine.lines if line.b == back.identity]
    r, half = .5 * kit("cps_housing_d"), .5 * kit("cps_housing_length")
    bore = r - kit("cps_wall")
    if bore + 1.e-12 < .5 * FLANGE_DIAMETER_M:
        raise ValueError("The stock carrier bore does not accept the diode flange")
    flange, base, leads = _package(machine, r * Y + half * Z)
    # Game insert: the baseplate lands on a ring, with its insulated leads
    # through the centre. The ring touches the stock clamped outer carrier.
    through = 2.4 * MM
    sink = _seat(machine, _lathe("carrier.spreader", base, Z,
                 [(-1.5*MM, through), (-1.5*MM, bore), (0., bore),
                  (0., through), (-1.5*MM, through)], "copper",
                 role="laser-diode-seat", segments=96,
                 thermal_contact_area_m2=float(np.pi * (bore**2-through**2))), can)
    interface = _contact("plpt9.base_to_spreader", flange.identity, sink.identity)
    interface.attributes.update(heat_path="diode baseplate to copper spreader",
                                contact_radius_inner_m=through, contact_radius_outer_m=bore)
    machine.lines.append(interface)
    for pole, contact in zip(("cathode", "anode"), back.ports, strict=True):
        lead = leads[pole]
        machine.lines.append(MachineLine(f"plpt9.{pole}.feed", back.identity, lead.identity,
            constraint="electrical", radius=.25*MM, circuit_identity="diode-terminal", material="copper",
            attributes=dict(a_port=contact.identity, b_port=lead.ports[0].identity,
                            in_view=False, transport_domain="signal-electrical")))
    return machine

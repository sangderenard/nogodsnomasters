"""How the house's cameras reach PLAYER CAMERA (house_resident.resident_rack): the photo rack's camera units.

  * CCU: the broadcast head's camera control unit, 2U. Its rear SMPTE 304M female receptacle takes the camera's
    SMPTE 311M hybrid cable (cable_factory.smpte_hybrid_cable), which the player plugs in: the cable carries the
    head's two fibres and its power. The CCU powers the head over the copper; its two fibres are spliced through
    to its rear LC duplex port (`optical_through`), not processed.
  * FIBRE ROUTER: 1U. A Wi-Fi access point for the removable cameras (the printer Wi-Fi's board,
    fab_chips.wifi_network_board), the CCU's LC duplex in, and one LC duplex uplink: the same fibre the cameras'
    traffic reaches PLAYER CAMERA on.

The uplink's run to the annex is the house fibre's (blueprint_machine.install_fiber); this module places ports.
"""
from __future__ import annotations

from dataclasses import asdict

import connector_bin as cbin
import pcb
import server_parts
import synth_rack_parts as srp
from room_parts import _box

X, Y, Z = (1., 0., 0.), (0., 1., 0.), (0., 0., 1.)
#: the fibre faces the house's fibre install pairs up
CCU_UPLINK, ROUTER_CAMERAS, ROUTER_UPLINK = "camera_ccu", "camera_router_ccu", "camera_router_uplink"


def _rear(m):
    return min(p.position[2] - p.half_extent_m[2] for p in m.parts if p.attributes.get("hull") == "back-panel")


def _lc(m, name, at, purpose):
    parts = cbin.lc_adapter(f"{m.identity}.{name}", at, (0., 0., -1.), Y, fibre="singlemode", caps=False)
    parts[0].attributes.update(blueprint_fiber=purpose)
    parts[1].attributes.update(fiber_face=purpose, face_normal=[0., 0., -1.])
    m.parts += parts
    return parts[0].identity


def camera_ccu(name="camera-ccu"):
    """2U: the broadcast head's power and its fibre pair, SMPTE 304M in at the back, LC duplex out beside it."""
    m, (cx, cy), face = srp.rack_chassis(name, "Camera CCU", "Camera control unit: powers the broadcast head over "
                                         "its SMPTE hybrid cable and passes its fibres on.", units=2, depth=.30,
                                         rated_w=180., full=True)
    m.parts.append(server_parts._label(f"{name}.legend", "CCU", cx - .170, cy + .012, face + .0005, .008))
    m.parts.append(cbin._box(f"{name}.tally", (cx + .150, cy + .020, face + .0008), (.006, .004, .0008),
                             [X, Y, Z], "led-lens-red-off", role="tally-lamp"))
    back = _rear(m)
    smpte = cbin.smpte_304m_receptacle(f"{name}.smpte", (cx - .060, cy, back), (0., 0., -1.), Y, gender="female")
    smpte[0].attributes.update(smpte_face="ccu", face_normal=[0., 0., -1.])
    m.parts += smpte
    uplink = _lc(m, "uplink", (cx + .040, cy, back), CCU_UPLINK)
    # A splice, not a chip: the head's fibre pair continues as the uplink, as the house fibre's patches do.
    smpte[0].attributes["optical_through"] = {"from": smpte[0].identity, "to": uplink}
    return m


def fibre_router(name="camera-router"):
    """1U: the removable cameras' Wi-Fi access point, the CCU's fibre in and the uplink to PLAYER CAMERA."""
    import fab_chips as fc

    m, (cx, cy), face = srp.rack_chassis(name, "Camera router", "Wi-Fi access point and fibre router for the "
                                         "house's cameras.", units=1, depth=.20, rated_w=12., full=True)
    m.parts.append(server_parts._label(f"{name}.legend", "CAMERA WI-FI", cx - .150, cy, face + .0005, .006))
    back = _rear(m)
    ccu = _lc(m, "ccu", (cx - .040, cy, back), ROUTER_CAMERAS)
    uplink = _lc(m, "uplink", (cx + .040, cy, back), ROUTER_UPLINK)
    antenna = cbin._lathe(f"{name}.antenna", (cx + .190, cy + .012, back), Y,
                          [(0., .004), (.150, .003), (.158, 0.)], "black-nylon", role="antenna",
                          camera_wifi=True)
    m.parts.append(antenna)
    radio = fc.wifi_network_board(access_point=True)
    design = pcb.Machine(name, [radio], [pcb.Connector("radio", "phy.radio_rx", antenna.identity, "wifi"),
                                         pcb.Connector("uplink", "phy.line", uplink, "lc-duplex")])
    m.parts.append(_box(f"{name}.board", (cx - .150, cy - .015, back + .02), (cx + .150, cy - .013, back + .16),
                        "fr4-laminate", role="circuit-board", pcb_machine=asdict(design)))
    # The CCU's pair is spliced through beside the radio's frames.
    m.parts[[q.identity for q in m.parts].index(ccu)].attributes["optical_through"] = {"from": ccu, "to": uplink}
    return m


def wifi_adapter(camera, at, *, up=Y):
    """Fit a camera with its Wi-Fi card, which is its own spooler: the peer card's radio behind a stub antenna standing
    on `up` at `at`, and the queue of the shots ordered of this camera (fab_chips.camera_wifi_board). The router's access
    point (fibre_router) is its other end. Returns the antenna's identity."""
    import fab_chips as fc

    name = camera.identity
    antenna = cbin._lathe(f"{name}.wifi_antenna", at, up, [(0., .0035), (.055, .0025), (.060, 0.)], "black-nylon",
                          role="antenna", camera_wifi_peer=True)
    camera.parts.append(antenna)
    design = pcb.Machine(f"{name}-wifi", [fc.camera_wifi_board()],
                         [pcb.Connector("radio", "phy.radio_rx", antenna.identity, "wifi")])
    x, y, z = at
    camera.parts.append(_box(f"{name}.wifi_card", (x - .012, y - .030, z - .020), (x + .012, y - .028, z + .020),
                             "fr4-laminate", role="circuit-board", pcb_machine=asdict(design)))
    return antenna.identity


def survey(graph):
    """Every camera's Wi-Fi card in the placed house: the camera, the card its spool runs on, and whether it is the one the
    player carries."""
    import fab_chips as fc

    carried = {node["identity"].rsplit("/", 1)[0] for node in graph["nodes"] if node.get("handheld_camera")}
    return [{"owner": (owner := node["identity"].rsplit("/", 1)[0]), "board": node["identity"], "carried": owner in carried}
            for node in graph["nodes"]
            if any(chip["source"] == fc.CAMERA_SPOOL for board in (node.get("pcb_machine") or {}).get("boards", ())
                   for chip in board["chips"])]


#: the overhead camera's sampling buttons (none: it is driven, not operated)
OVERHEAD_SAMPLING = ()


def overhead_camera(name="overhead-camera", *, drop_m=.18):
    """A small digital camera on a ceiling bracket, looking straight down, on Wi-Fi: the light table's overhead
    view. `drop_m` from the ceiling to the lens. Its head is the one Studio camera circuit."""
    import lab_instrument as lab
    from studio_room_parts import camera_head_circuit

    camera = __import__("light_table_parts")._machine(name, "Overhead camera",
                                                      "Ceiling-bracket digital camera over the light table, on Wi-Fi.")
    top = 0.
    camera.parts += [
        _box(f"{name}.ceiling_plate", (-.045, top - .006, -.045), (.045, top, .045), "black_anodize"),
        _box(f"{name}.bracket_arm", (-.010, -drop_m + .060, -.010), (.010, top - .006, .010), "black_anodize"),
        _box(f"{name}.body", (-.058, -drop_m + .020, -.038), (.058, -drop_m + .060, .038), "black_matte_paint"),
        cbin._lathe(f"{name}.lens", (0., -drop_m + .020, 0.), (0., -1., 0.), [(0., .024), (.030, .024), (.032, .021)],
                    "black_anodize", role="camera-lens", segments=64),
        cbin._lathe(f"{name}.front_glass", (0., -drop_m - .012, 0.), (0., -1., 0.),
                    [(0., .019), (.002, .017), (.004, 0.)], "clear-glass", role="camera-pupil", segments=64),
        lab.push_button(name, "finder", .040, -drop_m + .040, .038,
                        {"setting": "view", "law_column": "view", "control_role": "button",
                         "control_label": "Look through Overhead Camera"}),
    ]
    antenna = wifi_adapter(camera, (-.040, -drop_m + .060, 0.))
    design = camera_head_circuit(name, OVERHEAD_SAMPLING, antenna, "wifi")
    camera.parts.append(_box(f"{name}.head", (-.050, -drop_m + .050, -.032), (.050, -drop_m + .052, .036),
                             "fr4-laminate", role="circuit-board", pcb_machine=asdict(design),
                             camera_head=f"{name}.front_glass", overhead_view="beam-diagram"))
    from camera_dt import fit
    fit(camera,camera.parts[-1],(-.020,-drop_m+.0418,.038),(0.,0.,1.),(0.,-1.,0.))
    return camera

"""Outdoor service shed and its shelf- or wall-mounted irrigation controller."""

from dataclasses import asdict, dataclass
from math import isfinite

import numpy as np
import connector_bin as cbin
import pcb
from fittings import Sprinkler
from light_modifiers import _panel
from light_table_parts import _contact, _machine, _port
from light_table_scene import Placement, compose, port_landing
from modular_assembly import AssembledMachine
from room_parts import _box


WIDTH, DEPTH = 3.2, 2.5
DOOR_X, DOOR_WIDTH, DOOR_HEIGHT = 1.65, 1.04, 2.08
CASE_WIDTH, CASE_HEIGHT, CASE_DEPTH = .36, .38, .24
CARD_SIZE = (.266, .130)


@dataclass(frozen=True)
class IrrigationCard:
    area_m2: float
    start_s: float
    duration_s: float

    def __post_init__(self):
        if not all(isfinite(x) for x in (self.area_m2, self.start_s, self.duration_s)):
            raise ValueError("Irrigation card values must be finite")
        if self.area_m2 <= 0 or not 0 <= self.start_s < 86400 or not 0 < self.duration_s <= 86400:
            raise ValueError("Use a positive area and a daily watering window")


def irrigation_card_step(card, elapsed_s, dt, mass_flow_kg_s, pressure_pa, applied_l):
    """Advance one slot using the existing pressure-gated sprinkler appliance."""
    if not all(isfinite(x) for x in (elapsed_s, dt, mass_flow_kg_s, pressure_pa, applied_l)):
        raise ValueError("Irrigation state must be finite")
    if min(elapsed_s, dt, mass_flow_kg_s, pressure_pa, applied_l) < 0:
        raise ValueError("Irrigation state must be nonnegative")

    def scheduled_seconds(time):
        days, within_day = divmod(time - card.start_s, 86400)
        return days * card.duration_s + min(within_day, card.duration_s)

    active = scheduled_seconds(elapsed_s + dt) - scheduled_seconds(elapsed_s)
    sprinkler = Sprinkler(area_m2=card.area_m2, applied_l=applied_l)
    sprinkler.run(mass_flow_kg_s if active else 0., pressure_pa, active, {})
    return sprinkler.applied_l, sprinkler.applied_l / card.area_m2


def irrigation_card_row(area_m2, start_s, duration_s, elapsed_s, dt, flow_kg_s, pressure_pa, applied_l):
    card = IrrigationCard(area_m2, start_s, duration_s)
    applied, depth = irrigation_card_step(card, elapsed_s, dt, flow_kg_s, pressure_pa, applied_l)
    return depth, applied


def _card_board(index):
    signal = pcb.Signal("f64", rate_hz=60.)
    pins = tuple(pcb.Pin(name,"in",signal) for name in
                 ("area_m2","start_s","duration_s","elapsed_s","dt","flow_kg_s","pressure_pa"))
    pins += (pcb.Pin("applied_l","state",signal), pcb.Pin("depth_mm","out",signal))
    chip = pcb.Chip(f"watering_{index}","python",pins,source="garden_shed:irrigation_card_row")
    return pcb.Board(f"slot_{index}", [chip])


def sprinkler_programmer(slots=4, *, populated=(1,)):
    """An outdoor case with independent removable PCB guide slots."""
    if type(slots) is not int or not 1 <= slots <= 20:
        raise ValueError("The sprinkler programmer accepts 1 to 20 card slots")
    if len(set(populated)) != len(populated) or any(type(i) is not int or not 1 <= i <= slots for i in populated):
        raise ValueError("Each compatible PCB needs its own numbered slot")
    machine = _machine("sprinkler-programmer", "Sprinkler programmer",
                       "Gasketed irrigation case with independent card guides.")
    case = (
        ("back", (0, .025, 0), (CASE_WIDTH, CASE_HEIGHT, .012), "galvanized-steel"),
        ("base", (0, .025, .012), (CASE_WIDTH, .038, CASE_DEPTH), "galvanized-steel"),
        ("lid", (0, CASE_HEIGHT-.015, .012), (CASE_WIDTH, CASE_HEIGHT, CASE_DEPTH), "galvanized-steel"),
        ("left", (0, .038, .012), (.012, CASE_HEIGHT-.015, CASE_DEPTH), "galvanized-steel"),
        ("right", (CASE_WIDTH-.012, .038, .012), (CASE_WIDTH, CASE_HEIGHT-.015, CASE_DEPTH), "galvanized-steel"),
        ("face", (.006, .031, CASE_DEPTH), (CASE_WIDTH-.006, CASE_HEIGHT-.004, CASE_DEPTH+.012), "door-enamel"),
    )
    for name, lo, hi, material in case:
        machine.parts.append(_box(f"sprinkler-programmer.{name}", lo, hi, material, role="weather-casing"))
        if name != "back":
            machine.lines.append(_contact(f"sprinkler-programmer.{name}.fixed",
                                          "sprinkler-programmer.back", f"sprinkler-programmer.{name}"))
    for name, x0, y0, x1, y1 in (
        ("left",.012,.04,.018,CASE_HEIGHT-.018),
        ("right",CASE_WIDTH-.018,.04,CASE_WIDTH-.012,CASE_HEIGHT-.018),
        ("lower",.018,.04,CASE_WIDTH-.018,.046),
        ("upper",.018,CASE_HEIGHT-.024,CASE_WIDTH-.018,CASE_HEIGHT-.018),
    ):
        machine.parts.append(_box(f"sprinkler-programmer.gasket_{name}", (x0,y0,CASE_DEPTH-.005),
                                   (x1,y1,CASE_DEPTH), "black-nylon", role="weather-seal"))
    back = machine.parts[0]
    if populated:
        back.attributes["pcb_machine"] = asdict(pcb.Machine("sprinkler-programmer",
                                                           [_card_board(i) for i in sorted(populated)]))
    _port(back, "wall", "machine-support", (CASE_WIDTH/2, .16, 0), (0, 0, -1),
          .014, role="wall-mount")
    _port(back, "shelf", "machine-support", (CASE_WIDTH/2, 0, CASE_DEPTH/2), (0, -1, 0),
          .02, role="shelf-footprint")
    for index, (x, z) in enumerate(((.04, .04), (.32, .04), (.04, .20), (.32, .20))):
        foot = _box(f"sprinkler-programmer.foot_{index}", (x-.018, 0, z-.018),
                    (x+.018, .025, z+.018), "black-nylon", role="machine-foot")
        machine.parts.append(foot)
        machine.lines.append(_contact(f"{foot.identity}.fixed", "sprinkler-programmer.base", foot.identity))
    for index in range(slots):
        y = .058 + index*.015
        socket = _box(f"sprinkler-programmer.card_slot_{index+1}", (.047, y-.004, .019),
                      (.313, y+.004, .034), "black-nylon", role="pcb-slot",
                      irrigation_slot={"number": index+1, "card_size_m": list(CARD_SIZE)})
        machine.parts.append(socket)
        machine.lines.append(_contact(f"{socket.identity}.fixed", back.identity, socket.identity))
        card = _box(f"sprinkler-programmer.card_{index+1}", (.047,y-.001,.034),
                    (.047+CARD_SIZE[0],y+.001,.034+CARD_SIZE[1]),
                    "fr4-laminate",role="circuit-board", irrigation_card_slot=index+1,
                    irrigation_installed=index+1 in populated)
        machine.parts.append(card)
        machine.lines.append(_contact(f"{card.identity}.seated", socket.identity, card.identity))
    return machine


def place_supported(name, machine, seat, role, *, extent=None, rotation=None):
    """Land the machine by its authored mounting port on a shelf or wall seat."""
    target = seat.position
    at = port_landing(machine, role, target, rotation)
    placed = Placement(name, machine, at, rotation)
    mount, = [port for node in machine.build_graph()["nodes"] for port in node.get("ports", ())
              if port["port_role"] == role]
    if mount["kind"] != seat.kind or not np.allclose(placed.matrix() @ mount["direction"], -seat.direction):
        raise ValueError(f"{name} does not face its mounting seat")
    if role == "shelf-footprint":
        if extent is None:
            raise ValueError("A shelf mount needs its usable width and depth")
        footprint = compose([placed])
        lower, upper = np.asarray(target)[[0, 2]] - extent, np.asarray(target)[[0, 2]] + extent
        feet = [node for node in footprint["nodes"] if node.get("part_role") == "machine-foot"]
        if not feet:
            raise ValueError(f"{name} has no declared machine feet")
        for node in feet:
            center = np.asarray(node["reference_position"])
            reach = np.asarray(node["body_half_extent_m"]) @ np.abs(node["box_axes"])
            if np.any((center-reach)[[0, 2]] < lower-1e-8) or np.any((center+reach)[[0, 2]] > upper+1e-8):
                raise ValueError(f"{name} overhangs the shelf at its feet")
            if abs(center[1] - reach[1] - target[1]) > 1e-8:
                raise ValueError(f"{name} has a foot off the shelf plane")
    return placed


def garden_shed(*, wall_programmer=False, slots=4, populated=(1,)):
    from garden_services import irrigation_meter, soil_wheelbarrow

    shell = _machine("garden-shed", "Garden service shed",
                     "Raised base, overlapping sheet roof, sealed cladding and two weather doors.")
    shell.parts.append(_box("garden-shed.floor", (0,-.16,0), (WIDTH,.004,DEPTH),
                            "concrete", role="shed-floor", garden_zone="garden_shed"))
    for side, x in (("left", 0.), ("right", WIDTH-.08)):
        top = 2.38 + .20*(x+.18)/(WIDTH+.36)
        shell.parts.append(_box(f"garden-shed.{side}_wall", (x,.004,0),
                                (x+.08,top,DEPTH), "galvanized-steel", role="room-wall"))
    for end, z in (("rear", 0.), ("front", DEPTH)):
        for name, x0, x1, bottom in (("left",0,DOOR_X-DOOR_WIDTH/2,.004),
                                      ("right",DOOR_X+DOOR_WIDTH/2,WIDTH,.004),
                                      ("header",DOOR_X-DOOR_WIDTH/2,DOOR_X+DOOR_WIDTH/2,DOOR_HEIGHT)):
            shell.parts.append(_box(f"garden-shed.{end}_{name}", (x0,bottom,z-.04),
                                    (x1,2.26,z+.04), "galvanized-steel", role="room-wall"))
        shell.parts.append(_panel(f"garden-shed.{end}_flashing",
                                   (0,2.24,z), (WIDTH,2.24,z),
                                   (WIDTH,2.38+.20*(WIDTH+.18)/(WIDTH+.36),z),
                                   (0,2.38+.20*.18/(WIDTH+.36),z),
                                   "galvanized-steel", role="roof-flashing", panel_thickness_m=.07))
        # Opposite hinges keep both leaf swings outside the workspace.
        sign = 1 if end == "front" else -1
        leaf = _box(f"garden-shed.{end}_door.leaf", (DOOR_X-DOOR_WIDTH/2+.025,.025,z-.025),
                    (DOOR_X+DOOR_WIDTH/2-.025,DOOR_HEIGHT-.025,z+.025), "door-enamel",
                    role="door-leaf", joint={"type":"revolute","axis":[0,-sign,0],
                    "value_deg":0.,"limit_deg":[0.,100.],"action":"open",
                    "origin_offset":[-DOOR_WIDTH/2+.025,0.,0.]})
        shell.parts.append(leaf)
        gasket_z = z - sign*.027
        for edge, left, bottom, right, top in (
            ("bottom",DOOR_X-.48,.028,DOOR_X+.48,.039),
            ("top",DOOR_X-.48,DOOR_HEIGHT-.04,DOOR_X+.48,DOOR_HEIGHT-.029),
            ("left",DOOR_X-.48,.039,DOOR_X-.469,DOOR_HEIGHT-.04),
            ("right",DOOR_X+.469,.039,DOOR_X+.48,DOOR_HEIGHT-.04),
        ):
            shell.parts.append(_box(f"{leaf.identity}.seal_{edge}", (left,bottom,gasket_z-.002),
                                    (right,top,gasket_z+.002), "black-nylon", role="weather-seal"))
    shell.parts.append(_panel("garden-shed.roof", (-.18,2.38,-.18), (WIDTH+.18,2.58,-.18),
                               (WIDTH+.18,2.58,DEPTH+.18), (-.18,2.38,DEPTH+.18),
                               "galvanized-steel", role="shed-roof", panel_thickness_m=.034))
    shelf = _box("garden-shed.shelf", (.09,.89,.63), (.68,.94,1.88), "galvanized-steel", role="room-wall")
    shell.parts.append(shelf)
    _port(shelf,"support","machine-support",(.385,.94,1.255),(0,1,0),.02,mating=False,role="machine-shelf")
    rail = _box("garden-shed.wall_rail", (2.58,1.17,.042), (3.07,1.32,.065),
                "galvanized-steel", role="wall-mount")
    shell.parts.append(rail)
    from room_parts import stud_wall_sheet
    from construction_work import FRAMING
    recipe = stud_wall_sheet()
    for index, (material, count) in enumerate(recipe["materials"].items()):
        z = .55 + index*.44
        shell.parts.append(_box(
            f"garden-shed.wall_stock_{index}", (2.38,.08,z), (2.93,.28,z+.32), material,
            construction_stock={"material":material,"count":count}))
    for index, fastener in enumerate(FRAMING.values()):
        z = .57+index*.32
        shell.parts.append(_box(
            f"garden-shed.fastener_stock_{index}", (2.44,.29,z), (2.63,.40,z+.21), "reference-gray",
            construction_stock={"material":"","count":recipe["framing_fasteners"],
                                "fastener":asdict(fastener)}))
    shell.parts.extend((
        _box("garden-shed.claw-hammer.handle",(2.72,.72,.42),(2.76,1.04,.46),"studio-oak"),
        _box("garden-shed.claw-hammer.head",(2.65,1.01,.413),(2.83,1.066,.467),"steel-plate",
             construction_tool={"kind":"hammer","label":"Claw hammer","head_standout_mm":1.5},
             tool_members=["garden-shed.claw-hammer.head","garden-shed.claw-hammer.handle"]),
        _box("garden-shed.nailer.body",(2.88,.97,.44),(3.08,1.07,.54),"reference-gray",
             construction_tool={"kind":"pneumatic","label":"Pneumatic framing nailer","head_standout_mm":0.},
             tool_members=["garden-shed.nailer.body","garden-shed.nailer.grip","garden-shed.nailer.magazine"]),
        _box("garden-shed.nailer.grip",(2.97,.81,.46),(3.049,1.0,.521),"black-nylon"),
        _box("garden-shed.nailer.magazine",(2.86,.86,.46),(3.067,.90,.517),"steel-plate"),
    ))
    _port(rail,"support","machine-support",(2.82,1.245,.065),(0,0,1),.014,mating=False,role="machine-wall")
    programmer = sprinkler_programmer(slots, populated=populated)
    mounted = (place_supported("programmer",programmer,rail.ports[0],"wall-mount") if wall_programmer else
               place_supported("programmer",programmer,shelf.ports[0],"shelf-footprint",extent=(.295,.625)))
    shovel = _machine("garden-shovel", "Garden shovel", "A steel spade with a wooden handle.")
    blade = _box("garden-shovel.blade", (-.11,0,-.012), (.11,.26,.012), "galvanized-steel", role="garden-spade")
    _port(blade,"rest","machine-support",(0,0,0),(0,-1,0),.10,mating=False,role="portable-rest")
    shovel.parts.extend((
        blade,
        cbin._tube("garden-shovel.handle", [(0,.22,0),(0,1.14,0)],.018,"studio-oak",sides=12,
                   role="garden-tool-handle",portable_label="Garden shovel"),
    ))
    from gaussian_current import multimeter
    from house_edit_tools import edit_tool, garden_junction_case, movable_stool
    document = compose([Placement("shell",shell,(0,0,0)),
                        mounted,
                        Placement("meter",irrigation_meter(),(2.84,1.13,DEPTH+.10)),
                        Placement("wheelbarrow",soil_wheelbarrow(),(4.05,0,DEPTH+1.08)),
                        Placement("room_editor",edit_tool("room"),(.28,.94,.73)),
                        Placement("placement_tool",edit_tool("placement"),(.48,.94,.83)),
                        Placement("multimeter",multimeter(),(.35,.94,1.09)),
                        Placement("junction_case",garden_junction_case(),(.38,.94,1.67)),
                        Placement("stool",movable_stool(),(1.16,.022,1.15)),
                        Placement("shovel",shovel,(2.7,.20,DEPTH-.12))])
    support_node = "shell/" + (rail.identity if wall_programmer else shelf.identity)
    contacts = ["programmer/sprinkler-programmer.back"] if wall_programmer else [
        f"programmer/sprinkler-programmer.foot_{i}" for i in range(4)]
    for index, part in enumerate(contacts):
        edge = asdict(_contact(f"programmer.mount_{index}", support_node, part))
        edge.update(edge.pop("attributes"))
        document["edges"].append(edge)
    document.update(identity="garden-shed", label="Garden service shed", automation=False)
    return AssembledMachine("garden-shed","Garden service shed","Outdoor irrigation and tool storage.",document)

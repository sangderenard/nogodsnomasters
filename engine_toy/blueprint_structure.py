"""Expansion contracts for structure and component breakage on the Blueprint Desk."""

from hashlib import blake2b
import json

from construction_work import FAILURE_MODES
from simulation_override import OverridePort, SimulationOverride, TensorMessage


EDITION = TensorMessage("edition_member", "i64", (2,))
LOAD = TensorMessage("soil_pressure_pa_inward_xyz_area_m2_weight_n_elapsed_s", "f64", (7,))
REACTION = TensorMessage("force_xyz_n_moment_xyz_nm_deflection_m", "f64", (7,))
RELEASE = TensorMessage("edition_member_component", "i64", (3,))

RIGID_BODY = SimulationOverride("structural-rigid-body", (
    OverridePort("member_key","in",(EDITION,)),
    OverridePort("load","in",(LOAD,)),
    OverridePort("reaction","out",(REACTION,)),
), local_row="nodus.studio.structure.rigid_body", connector_profile="expansion-20")

BREAKAGE = SimulationOverride("structural-breakage", (
    OverridePort("member_key","in",(EDITION,)),
    OverridePort("reaction","in",(REACTION,)),
    OverridePort("release","out",(RELEASE,)),
), local_row="nodus.studio.structure.breakage", connector_profile="expansion-20")

SLOTS = (
    ("rigid_body", "RIGID BODY", RIGID_BODY),
    ("breakage", "BREAKAGE", BREAKAGE),
)


def expansion_design(machine):
    """Route the two card edges on the carrier with both cards optional."""
    import pcb

    host = pcb.Chip("structure","nodus",tuple(
        pcb.Pin(name,"state",pcb.TENSOR_HANDLE)
        for name in ("member_key","load","reaction_in","reaction_out","release")),
        source="Blueprint edition member and structural expansion contacts")
    machine.boards[0].chips.append(host)
    for name, _, contract in SLOTS:
        bindings = {port.name:f"structure.{port.name}" for port in contract.ports}
        bindings["reaction"] = "structure.reaction_in" if name=="rigid_body" else "structure.reaction_out"
        machine = contract.connect(machine,"main",name,bindings)
        machine.chips()[name].settings["installed"] = False
    return machine


def catalogue(nodes):
    """The current edition's groups and the exact authored parts a release can name."""
    groups = {}
    roles = {"exterior-wall","room-wall","roof-panel","roof-fascia","rafter","ceiling",
             "floor-joist","ceiling-joist","ceiling-panel"}
    for node in nodes:
        identity = node["identity"]
        owner = identity.rpartition("/")[0]
        if "/stud-wall." in identity:
            kind,key = "wall",owner
        elif node.get("part_role") in roles:
            role = node["part_role"]
            if role in ("exterior-wall","room-wall"):
                kind,key = "wall",identity
            else:
                kind = "roof" if role in ("roof-panel","roof-fascia","rafter") else "ceiling"
                key = f"{owner}/{kind}"
        else:
            continue
        component = {k:node[k] for k in ("reference_position","body_half_extent_m","box_axes",
                                        "mass_kg","material","framing_connection") if k in node}
        component.update(identity=identity,key=_key(identity))
        groups.setdefault(key, {"kind":kind,"components":[]})["components"].append(component)
    members = [
        {"identity":identity,"key":_key(identity),"kind":body["kind"],
         "components":sorted(body["components"],key=lambda part:part["identity"])}
        for identity,body in sorted(groups.items())
    ]
    return {
        "schema":"studio.blueprint.structure.v1",
        "edition":_key(json.dumps(members,sort_keys=True)),
        "slots":{name:contract.contract() for name,_,contract in SLOTS},
        "fastener_failure_modes":FAILURE_MODES,
        "members":members,
    }


def _key(value):
    # Fit the positive signed i64 lane without making keys depend on list order.
    return int.from_bytes(blake2b(value.encode(),digest_size=8).digest(),"little") & ((1<<63)-1)


def analysis_scopes(nodes, *, members=()):
    """Resolve Blueprint room and part keys without cutting their load paths."""
    rooms = {}
    for node in nodes:
        if room := node.get("room_id"):
            rooms.setdefault(room, []).append(node["identity"])
    scopes = {0: ("whole structure", tuple(node["identity"] for node in nodes))}
    for room, identities in rooms.items():
        scopes[_key(room)] = (room, tuple(identities))
    for node in nodes:
        identity = node["identity"]
        scopes[_key(identity)] = (identity, (identity,))
    for member in members:
        identity = member["identity"]
        scopes[member["key"]] = (identity, tuple(part["identity"] for part in member["components"]))
    return scopes


def analysis_key(edition, identity=None):
    """Build the two signed integer lanes for a room, member or whole structure."""
    return edition, _key(identity) if identity is not None else 0


SERVICE_BAY = "clinical_service_bay"


def service_bay_primary_frame(house):
    """The installed main beams over the bay and their outside bearings and posts."""
    import numpy as np

    from house_parts import BEAM
    from milspec import SheetSection, WeldedISection
    from turret_production import ProductionGraph

    nodes = house["nodes"]
    depth, width, flange, web = BEAM
    section = WeldedISection(depth, width, web, flange, material="a36")
    graph = ProductionGraph("clinical-service-bay-primary-steel")

    for side in ("rear", "front"):
        suffix = f"/garage-steel.main_{side}_top"
        member, = (node for node in nodes if node["identity"].endswith(suffix))
        center = np.asarray(member["reference_position"], dtype=float)
        low, high = center[0] + np.array([-1., 1.]) * member["body_half_extent_m"][0]
        center[1] -= (depth - flange) / 2
        post, = (node for node in nodes if node.get("part_role") == "floor-post"
                 and node["identity"].startswith(member["identity"].split(suffix)[0] + "/")
                 and abs(node["reference_position"][2] - center[2]) < 1e-6
                 and abs(node["reference_position"][0] - low - width / 2) < 1e-6)
        post_center = np.asarray(post["reference_position"], dtype=float)
        px, _, pz = post_center
        half = np.asarray(post["body_half_extent_m"], dtype=float)
        positions = ((low, "west_wall"), (float(px), "post_head"), ((low + high) / 2, "midspan"),
                     (high, "east_wall"))
        for x, name in positions:
            identity = f"{side}.{name}"
            attachment = {"fixed_to": "adjacent foundation wall"} if name.endswith("wall") else {"room_id": SERVICE_BAY}
            graph.node(identity, (x, *center[1:]), "load-bearing-structure", mass_kg=0.,
                       render_primitive=False, **attachment)
        for (_, a), (_, b) in zip(positions, positions[1:]):
            graph.edge(f"{side}.main.{a}", f"{side}.{a}", f"{side}.{b}", "rigid-distance",
                       radius=width / 2, alloy=section.material, section_properties=section.graph_properties(),
                       section_up=[0., 1., 0.])

        # The exposed upper support meets the beam's underside. The end
        # connection carries the real offset from that face to the beam axis.
        graph.node(f"{side}.post_top", (px, post_center[1] + half[1], pz), "load-bearing-structure",
                   room_id=SERVICE_BAY, mass_kg=0., render_primitive=False)
        graph.node(f"{side}.footing", (px, post_center[1] - half[1], pz), "load-bearing-structure",
                   fixed_to="foundation below the bay", mass_kg=0., render_primitive=False)
        b, t = 2 * half[[0, 2]]
        post_section = SheetSection(b, t, material="a36")
        graph.edge(f"{side}.post", f"{side}.footing", f"{side}.post_top", "rigid-distance",
                   section=post_section, section_up=[0., 0., 1.],
                   section_properties={"second_moment_z_m4": t * b**3 / 12})
        graph.edge(f"{side}.post_cap", f"{side}.post_top", f"{side}.post_head", "rigid-distance", rigid=True)

    return graph.as_document()


def stage_service_bay_card(house, destination):
    """Fit a structural edition of the bay to the Blueprint desk's socket."""
    from pathlib import Path

    from machine_sim_card import deploy_card
    from structural_analysis import StructuralAnalysis, export_structural_card

    frame = service_bay_primary_frame(house)
    analysis = StructuralAnalysis(frame)
    identity = f"service-bay-{analysis.edition:x}"
    descriptor = export_structural_card(frame, identity, Path(destination).resolve(), refresh=True)
    canvas = deploy_card(descriptor)
    return {"canvas": canvas.as_posix(), "member_key": analysis_key(analysis.edition, SERVICE_BAY),
            "pose_lanes": 6 * len(analysis.node_order), "room": SERVICE_BAY}

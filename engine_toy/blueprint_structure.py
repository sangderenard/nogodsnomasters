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

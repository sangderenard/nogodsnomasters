"""Board declarations for the native projectile trigger and law adapters.

A house builder can place these boards, their timing card and the native
law products without constructing new physics. The connector records
are the native Projectile Signals FIFO payloads. They are not REST
manifests or addresses.
"""
from dataclasses import asdict
import json
from pathlib import Path
from struct import Struct, pack

import pcb

from calibres import CALIBRES
from projectile_laws import LAWS
from projectiles import ProjectileField, PROJECTILE_GRAVITY_M_S2
import timing_card


# Match the declared fixed-width native records in house/projectile_signals.h.
SHOT_REQUEST_BYTES = Struct("<Q6d32s").size
FLIGHT_STATE_BYTES = Struct("<QQ32s17d").size
SHOT_CARTRIDGE = Struct("<32s6d")
SHOT_LAUNCH_BYTES = 8 + FLIGHT_STATE_BYTES
ACTOR_SHOT_REQUEST_BYTES = SHOT_REQUEST_BYTES + 16
ACTOR_SHOT_LAUNCH_BYTES = SHOT_LAUNCH_BYTES + 16
FLIGHT_ADVANCE_BYTES = FLIGHT_STATE_BYTES + Struct("<7d").size
FLIGHT_SEGMENT_BYTES = FLIGHT_STATE_BYTES + Struct("<6d").size
TRAVERSAL_BYTES = Struct("<QQII11d").size
IMPACT_REQUEST_BYTES = FLIGHT_STATE_BYTES + TRAVERSAL_BYTES + Struct("<12d").size
IMPACT_RESPONSE_BYTES = IMPACT_REQUEST_BYTES + Struct("<17d").size
TUMBLE_REQUEST_BYTES = FLIGHT_STATE_BYTES + Struct("<4d").size
TUMBLE_RESPONSE_BYTES = TUMBLE_REQUEST_BYTES + Struct("<2d").size
AREA_REQUEST_BYTES = FLIGHT_STATE_BYTES
AREA_RESPONSE_BYTES = AREA_REQUEST_BYTES + Struct("<d").size
BALLISTIC_PERIOD_S = ProjectileField.ballistic_dt_s


def _packet(size, meaning):
    assert size % 8 == 0
    return pcb.Signal("i64", size // 8, rate_hz=1. / BALLISTIC_PERIOD_S, meaning=meaning)


def _law_columns(name):
    equations = LAWS[name]()
    inputs = sorted({str(symbol) for eq in equations for symbol in eq.rhs.free_symbols})
    outputs = tuple(str(eq.lhs) for eq in equations)
    return inputs, outputs


def _law_board(name, law, batch, in_pin, in_bytes, out_pin, out_bytes):
    inputs, outputs = _law_columns(law)
    signal = pcb.Signal("f64", lanes=batch, rate_hz=1. / BALLISTIC_PERIOD_S, meaning="law column")
    field = lambda key, direction: pcb.Pin(key, direction, signal)
    input_chip = pcb.Chip(f"{name}_in", "nodus",
                         (pcb.Pin(in_pin, "in", _packet(in_bytes, in_pin)),
                          *(field(key, "out") for key in inputs)),
                         source=f"projectile_{name}_in")
    law_chip = pcb.Chip(law, "sympy", tuple(
        [field(key, "in") for key in inputs] + [field(key, "out") for key in outputs]),
        source=f"projectile_laws:{LAWS[law].__name__}", batch=batch)
    output_chip = pcb.Chip(f"{name}_out", "nodus",
                          (*(field(key, "in") for key in outputs),
                           pcb.Pin(out_pin, "out", _packet(out_bytes, out_pin))),
                          source=f"projectile_{name}_out")
    traces = [pcb.Trace(f"{input_chip.name}.{key}", (f"{law_chip.name}.{key}",)) for key in inputs]
    traces.extend(pcb.Trace(f"{law_chip.name}.{key}", (f"{output_chip.name}.{key}",)) for key in outputs)
    board = pcb.Board(name, [input_chip, law_chip, output_chip], traces)
    connectors = [pcb.Connector(in_pin, f"{input_chip.name}.{in_pin}", kind="board-header"),
                  pcb.Connector(out_pin, f"{output_chip.name}.{out_pin}", kind="board-header")]
    return board, connectors


def controller_machine(batch):
    if batch < 1:
        raise ValueError("A projectile board needs at least one law lane")
    trigger = pcb.Chip("trigger", "nodus",
                       (pcb.Pin("shot_request", "in", _packet(SHOT_REQUEST_BYTES, "shot request")),
                        pcb.Pin("shot_launch", "out", _packet(SHOT_LAUNCH_BYTES, "shot launch")),
                        pcb.Pin("actor_shot_request", "in", _packet(ACTOR_SHOT_REQUEST_BYTES, "actor shot request")),
                        pcb.Pin("actor_shot_launch", "out", _packet(ACTOR_SHOT_LAUNCH_BYTES, "actor shot launch"))),
                       source="projectile_trigger")
    boards = [pcb.Board("trigger", [trigger])]
    connectors = [pcb.Connector("shot_request", "trigger.shot_request", kind="board-header"),
                  pcb.Connector("shot_launch", "trigger.shot_launch", kind="board-header"),
                  pcb.Connector("actor_shot_request", "trigger.actor_shot_request", kind="board-header"),
                  pcb.Connector("actor_shot_launch", "trigger.actor_shot_launch", kind="board-header")]
    for name, law, ip, ib, op, ob in (
        ("trajectory", "projectile_trajectory_step", "advance", FLIGHT_ADVANCE_BYTES, "segment", FLIGHT_SEGMENT_BYTES),
        ("impact", "projectile_impact", "impact", IMPACT_REQUEST_BYTES, "candidates", IMPACT_RESPONSE_BYTES),
        ("tumble", "projectile_tumble_step", "tumble", TUMBLE_REQUEST_BYTES, "tumble_result", TUMBLE_RESPONSE_BYTES),
        ("area", "projectile_presented_area", "area", AREA_REQUEST_BYTES, "area_result", AREA_RESPONSE_BYTES),
    ):
        board, contacts = _law_board(name, law, batch, ip, ib, op, ob)
        boards.append(board)
        connectors.extend(contacts)
    machine = pcb.Machine("projectile", boards, connectors, klass="realtime")
    pcb.plan(pcb.Bench([machine]))
    return machine


def _trigger_settings():
    cartridges = [
        SHOT_CARTRIDGE.pack(name.encode("ascii"), c.mass_kg, c.diameter_m, c.length_m,
                            c.muzzle_m_s, c.hardness_pa, c.yaw_rad)
        for name, c in CALIBRES.items()
    ]
    return pack("<4sIQ", b"HPRJ", 1, len(cartridges)) + b"".join(cartridges) + pack("<Q", 1)


def write_flight_profiles(out, material_names, capacity=64, max_flight_s=None):
    """Package explicit Engine Sim terminal profiles for the native material binding row."""
    from ballistics import declared_terminal_profile
    profiles=[]
    for name in sorted(material_names):
        terminal=declared_terminal_profile(name)
        if terminal is not None:
            profiles.append((name,*terminal))
    def string(value):
        data=value.encode("utf-8")
        return pack("<Q",len(data))+data
    settings=pack("<4sIQQ",b"HPFL",2 if max_flight_s is not None else 1,capacity,len(profiles))
    for material,key,profile in profiles:
        settings+=string(material)+string(key)+pack("<6dIId",profile.toughness_j_m3,profile.yield_strength_pa,
            profile.hardness_pa,profile.density_kg_m3,profile.ductility,profile.ricochet_angle_deg,
            int(profile.shell_wall_m is not None),0,profile.shell_wall_m or 0.)
    if max_flight_s is not None:
        settings+=pack("<d",max_flight_s)
    (Path(out)/"flight.settings").write_bytes(settings)
    return profiles


def write_projectile_clock(out):
    """The native clock's authored integration period and default atmosphere."""
    (Path(out)/"clock.settings").write_bytes(pack("<4sI7d",b"HPCK",1,
        ProjectileField.ballistic_dt_s,ProjectileField.air_density_kg_m3,
        ProjectileField.drag_coefficient,PROJECTILE_GRAVITY_M_S2,*ProjectileField.wind))


def _table_class(law, batch, record_bytes):
    inputs, outputs = _law_columns(law)
    return (
        f"nodus.table-class.v1\nclass {law}\n"
        "field batch_count int64 1\nfield batch_sent int64 1\n"
        "field batch_computed int64 1\nfield batch_ready float64 1\nfield batch_many float64 1\n"
        f"field batch_records uint8 {batch * record_bytes}\n"
        + "".join(f"field {field} float64 {batch}\n" for field in (*inputs, *outputs))
    )


def write_controller(out, batch):
    """Write the authored boards and their native settings, without building
    a law or changing a running house. The product's existing law-row
    manifest supplies the actual CPU row DLL and ABI when installed.
    """
    machine = controller_machine(batch)
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "machine.json").write_text(json.dumps(asdict(machine), indent=2), encoding="utf-8")
    card = timing_card.machine(crystal_hz=16_000_000)
    (folder / "timing-card.json").write_text(json.dumps(asdict(card), indent=2), encoding="utf-8")
    (folder / "trigger.settings").write_bytes(_trigger_settings())
    (folder / "batch.settings").write_bytes(pack("<4sIQ", b"HPBA", 1, batch))
    for law, size in (("projectile_trajectory_step", FLIGHT_ADVANCE_BYTES),
                      ("projectile_impact", IMPACT_REQUEST_BYTES),
                      ("projectile_tumble_step", TUMBLE_REQUEST_BYTES),
                      ("projectile_presented_area", AREA_REQUEST_BYTES)):
        (folder / f"{law}.class.txt").write_text(_table_class(law, batch, size), encoding="utf-8")
    return folder

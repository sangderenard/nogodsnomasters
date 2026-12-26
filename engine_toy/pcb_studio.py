"""The studio flash set as boards, read off the machines' meshes: camera -> sync distributor -> monolights.

Each board is built from the machine it belongs to (flash_parts): a distributor output's channel, delay and
pre-flash count, a monolight's channel and power, are read from the law parameters the mesh carries, the same
values its DIP rockers and knob pointers are drawn from, so the photo, the radio link and the schedule agree.

  camera            its shutter's X contact closes when the shutter is fully open: a contact (bool) on PC sync
  sync distributor  one sync in (PC or 3.5 mm), per output: ON, DELAY, PRE (pre-flashes) and a radio relay on its
                    channel; the outputs' 3.5 mm jacks cabled, their radio relays matched by channel
  monolight         its pack and tube in one body (no head cable: the circuit never leaves the machine), fired by
                    its 3.5 mm sync, its radio channel or its slave cell; its light into one Studio light

Sync is a contact: `bool`, one byte a step. Most flashes draw next to nothing on the sync line, so the sync
cord is a signal (a FIFO edge), never a circuit; a distributor's rear ANALYSIS BNC, when fitted, carries the line's
waveform (c128) for studying the trigger circuit itself.

Managed dt: every table here steps at 50 us (two steps to Studio's 0.1 ms exposure grid).
"""
from __future__ import annotations

import flash_parts
import pcb
from pcb import Board, Bench, Cable, Chip, Connector, Machine, Pin, Signal, Trace

STEP_HZ = 20000.0
CONTACT = Signal("bool", 1, 1, STEP_HZ, "contact")
LIGHT = Signal("f64", 1, 1, STEP_HZ, "radiant-power")
PACK_STATE = Signal("f64", 5, 1, STEP_HZ, "pack-state")         # v, i, firing, trigger_last, energy
OUTPUT_STATE = Signal("f64", 2, 1, STEP_HZ, "output-state")     # seconds since the edge, the trigger's last level
WAVEFORM = Signal("c128", 1, 1, STEP_HZ, "sync-waveform")
DELAY = Signal("f64", 1, 1, STEP_HZ, "delay in milliseconds")
FLASHES = Signal("i32", 1, 1, STEP_HZ, "flash count")


def _law(mesh):
    for p in mesh.parts:
        law = (p.attributes or {}).get("law")
        if law:
            return law
    raise ValueError(f"{mesh.identity} carries no law")


def camera_board(name="camera"):
    shutter = Chip("shutter", "sympy", (Pin("x_sync", "out", CONTACT),), source="camera_shutter",
                   settings={"exposure_s": 1 / 125, "sync": "X"})
    return Machine(name, [Board("main", [shutter])], [Connector("x_sync", "shutter.x_sync", kind="pc-sync"),
                                                     Connector("shoe", "shutter.x_sync", kind="hot-shoe-ISO518")],
                   klass="realtime")


def distributor_board(mesh, name="dist"):
    prm = _law(mesh)["parameters"]
    outputs = sorted(int(k.split("_")[1]) for k in prm if k.endswith("_enabled"))
    # one row lane an output (sync_rows.sync_row, batch = the outputs): out_n and state_n are lane n of the
    # row's out and (since, last) columns; the built-in receiver hears the camera on its RX CH
    pins = [Pin("sync_in", "in", CONTACT), Pin("radio", "in", CONTACT)]
    chips, connectors = [], [Connector("in_pc", "sync.sync_in", kind="pc-sync"),
                             Connector("rx", "sync.radio", kind="radio", channel=int(prm["in_channel"]))]
    controls = {"test": CONTACT}
    for n in outputs:
        pins += [Pin(f"out_{n}", "out", CONTACT), Pin(f"state_{n}", "state", OUTPUT_STATE)]
        connectors.append(Connector(f"out_{n}", f"sync.out_{n}", kind="phone-3.5"))
        connectors.append(Connector(f"radio_{n}", f"sync.out_{n}", kind="radio",
                                    channel=int(prm[f"out_{n}_channel"])))
        controls.update({f"out_{n}_enabled": CONTACT, f"out_{n}_delay_ms": DELAY, f"out_{n}_flashes": FLASHES})
    parts = {part.attributes.get("law_column"): part.identity for part in mesh.parts
             if part.part_role in ("control-button", "control-knob")}
    for key, signal in controls.items():
        pins.append(Pin(key, "in" if key == "test" else "state", signal))
        connectors.append(Connector(key, f"sync.{key}", parts[key], "panel-control"))
    if any(p.attributes.get("carries") == "sync_waveform" for p in mesh.parts):
        pins.append(Pin("waveform", "out", WAVEFORM))
        connectors.append(Connector("analysis", "sync.waveform", kind="bnc"))
    settings = {k: prm[k] for k in prm}
    chips.append(Chip("sync", "nodus", tuple(pins), source=f"sync_rows.row_request(batch={len(outputs)})",
                      batch=len(outputs), settings=settings))
    traces = [Trace(f"sync.state_{n}", (f"sync.state_{n}",)) for n in outputs]
    return Machine(name, [Board("main", chips, traces)], connectors, klass="realtime")


def monolight_board(mesh, name=None):
    prm = _law(mesh)["parameters"]
    name = name or f"light{int(prm['studio_light'])}"
    pack = Chip("pack", "sympy", (
        Pin("sync", "in", CONTACT), Pin("radio", "in", CONTACT),
        Pin("state", "state", PACK_STATE), Pin("light", "out", LIGHT),
    ), source="flash_pack_law", settings=dict(prm))
    inputs = [Connector("sync", "pack.sync", kind="phone-3.5")]
    if mesh.identity == "camera-flash":
        inputs = [Connector("pc_sync", "pack.sync", "camera-flash.pc_sync", "pc-sync"),
                  Connector("shoe", "pack.sync", "camera-flash.foot", "hot-shoe-ISO518")]
    return Machine(name, [Board("main", [pack], [Trace("pack.state", ("pack.state",))])], inputs + [
        Connector("radio", "pack.radio", kind="radio", channel=int(prm["channel"])),
        Connector("light", "pack.light", kind="studio-light"),
    ], klass="realtime")


def dimmer_board(mesh):
    """The controls and the per-outlet RMS feeds of the dimmer pack."""
    params = _law(mesh)["params"]
    channels = sum(key.endswith("_level") for key in params)
    rate = 1.0 / params["dt"]
    signals = {
        "level": Signal("f64", rate_hz=rate, meaning="fader travel"),
        "mode": Signal("i32", rate_hz=rate, meaning="mode detent"),
        "breaker_reset": Signal("bool", rate_hz=rate, meaning="contact"),
    }
    parts = {part.attributes.get("law_column"): part.identity for part in mesh.parts
             if part.part_role in ("control-fader", "control-knob", "control-button")}
    outlets = {part.attributes["carries"]: part for part in mesh.parts
               if part.attributes.get("port_role") == "dimmer-output"}
    rms_voltage = Signal("f64", rate_hz=rate, meaning="RMS voltage")
    pins, connectors = [], []
    for channel in range(1, channels + 1):
        for setting, signal in signals.items():
            key = f"ch_{channel}_{setting}"
            pins.append(Pin(key, "in", signal))
            connectors.append(Connector(key, f"dimmer.{key}", parts[key], "panel-control"))
        output = f"ch_{channel}_output_v"
        outlet = outlets[output]
        pins.append(Pin(output, "out", rms_voltage))
        connectors.append(Connector(f"out_{channel}", f"dimmer.{output}", outlet.identity,
                                    outlet.attributes["connector"]))
    chip = Chip("dimmer", "nodus", tuple(pins),
                source=f"hot_light_rows.row_request('dimmer_row', batch={channels})",
                batch=channels, settings=dict(params))
    return Machine(mesh.identity, [Board("main", [chip])], connectors, klass="realtime")


def bench():
    """Camera into the distributor; output 1 cabled to the key light, the rest of the lights on radio."""
    dist = flash_parts.sync_distributor(outputs=4, channels=[1, 2, 3, 4], delays_ms=[0, 0, 0, 0],
                                        flashes=[1, 1, 2, 1])
    lights = [flash_parts.monolight(studio_light=0, channel=1, power_stops=0.0),
              flash_parts.monolight(studio_light=1, channel=2, power_stops=-1.0),
              flash_parts.monolight(studio_light=2, channel=3, power_stops=-2.5)]
    machines = [camera_board(), distributor_board(dist), *[monolight_board(m) for m in lights]]
    return Bench(machines, [Cable("camera.x_sync", "dist.in_pc"), Cable("dist.out_1", "light0.sync")]), \
        (dist, lights)


#: Studio's controls, ported onto the set one at a time: (control, where it is today, the part that takes it).
PORTS = (
    ("Fire flash in Phong / stage programmer FLASH key", "trigger_grid_bridge.pulse (a 10 ms window)",
     "the distributor's TEST button and the camera's X contact into its sync in"),
    ("camera_trigger_timing.flash_duration_s", "marble_photo.py, agent API only",
     "each monolight's discharge: t.5 from its POWER, its tube and its bank"),
    ("Key/fill/... strength sliders (flash share)", "studio_scene_builder roleStrength",
     "each monolight's POWER knob (stops, 0 .. -6), dialled at the light"),
    ("Trigger grid Mix / Delay", "RoutingGraph edges",
     "the distributor's outputs: ON toggles, DELAY knobs, radio channels and sync cords"),
    ("Modulators mod:1..3", "trigger_generators", "the distributor's PRE knobs (pre-flashes for metering, red-eye)"),
    ("camera_trigger_timing.shop_cutoff_lead_s", "marble_photo.py", "the camera's shutter (X contact at full open)"),
    ("Per-light filter", "roleColor", "a gel in a monolight's filter holder"),
    ("Exposure seconds / substeps / ISO", "photo-seconds / photo-substeps / photo-iso",
     "the camera's shutter speed and ISO dial; substeps from the 50 us step"),
)


if __name__ == "__main__":
    b, _ = bench()
    print(pcb.plan(b).describe())

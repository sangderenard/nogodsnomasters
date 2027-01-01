"""The photo rack's control units: every setting of a photo's pipeline on a faceplate, a unit for each stage.

Each control is one name of the photo's JSON contract (turing examples/meowdoku/house_photo_settings.py for the
shutter, marble_photo.retouch_settings for the retouch card), a dotted name reaching into an object of it. A control
is a pin of its unit's card and a field of its table (survey), and the unit's network board answers for it by REST
(rest_chip), so a hand on the knob and a PUT from the server set the same pin. The card's `settings` pin gives the
stage's settings to the camera the CAMERA unit's selector names. A control at its start mark sends null, and the camera
decides that value: its focus, its lens's stop, its shutter's time.
"""
from __future__ import annotations

from dataclasses import asdict

import board_layout
import lab_instrument as lab
import pcb
import print_labels
import server_parts
import synth_rack_parts as rack
from room_parts import _box

SOURCE = "nodus.studio.photo_settings"
DEPTH = .30
#: a tensor handle to the stage's settings, as JSON bytes
SETTINGS = pcb.Signal("i64", 1, 1, 1., "the stage's settings (tensor of JSON bytes)")
PER_ROW = 8
CAMERAS = ("photo_studio/studio_camera", "photo_studio/oblique_camera", "player-camera",
           "dark_studio/optics_bench/overhead_camera")
SELECTOR = "camera_identity"
SWITCH = (False, True)


def _dial(name, legend, low, high, start=None, dtype="f64", step=1., kind="add"):
    """A knob from low to high; with no start value its bottom stop is the start mark, "the camera's own". A detent
    adds `step`, or for the kind "scale" multiplies by it."""
    return {"name": name, "legend": legend, "range": (low, high), "start": start, "dtype": dtype, "step": step,
            "kind": kind}


def _switch(name, legend, positions, start):
    return {"name": name, "legend": legend, "positions": tuple(positions), "start": start, "dtype": "i64"}


#: the stages in the order the light and the picture go through them: unit -> (title, controls); a control's start is
#: the shutter's own value
STAGES = {
    "photo-camera": ("CAMERA / OPTICS", (
        _switch(SELECTOR, "CAMERA", CAMERAS, CAMERAS[0]),
        _switch("camera.resolution", "PIXELS", (128, 256, 512, 768, 1024, 2048, 4096), 512),
        _switch("camera.optical_mode", "LENS LAW", ("analytical", "compound-four-group",
                                                    "compound-manifest-four-group"), "analytical"),
        _dial("camera.aperture_radius_m", "STOP M", 1e-5, .03125, step=2. ** .5, kind="scale"),
        _dial("camera.focus_distance_m", "FOCUS M", .1, 10., step=1.125, kind="scale"),
        _dial("camera.aperture_blades", "BLADES", 0, 16, 0, "i64"),
        _dial("camera.lens_extension_m", "BELLOWS M", 0., .3, 0., step=2. ** -10),
        _switch("camera.white_balance", "WHITE", ("as_shot", "reference"), "as_shot"))),
    "photo-light": ("LIGHT TRANSPORT", (
        _switch("camera_estimator", "TRACER", ("gpu-caustic", "native-t5", "light-bake"), "gpu-caustic"),
        _switch("light_bake.style", "RAY STYLE", ("bench", "diagram", "beams"), "bench"),
        _switch("transport", "BANDS", ("fixed:3", "fixed:4", "fixed:8"), "fixed:3"),
        _dial("max_bounces", "BOUNCES", 1, 200, 4, "i64"),
        _switch("bounce_mode", "BOUNCE LIMIT", ("manual", "auto"), "manual"),
        _dial("emitter_sampling.ray_budget", "LAMP RAYS", 128, 65536, 32768, "i64", 2., "scale"),
        _dial("caustic_photons.rays", "PHOTONS", 1024, 4194304, 65536, "i64", 2., "scale"),
        _switch("caustic_photons.spectrum", "PHOTON COLOUR", ("band-lines", "continuous"), "band-lines"),
        _switch("direct_lighting_mis", "LAMP MIS", SWITCH, False),
        _dial("gpu_rows_per_dispatch", "GPU ROWS", 1, 64, dtype="i64", step=2., kind="scale"))),
    "photo-exposure": ("EXPOSURE / SAMPLING", (
        _dial("exposure_seconds", "TRACE SEC", .1, 3600., step=2., kind="scale"),
        _dial("exposure_iso", "ISO", 25., 6400., step=2., kind="scale"),
        _dial("highlight_clip_percent", "CLIP PCT", 0., 25., 0., step=.5),
        _dial("gamma", "GAMMA", .2, 5., 1., step=.0625),
        _dial("samples_per_output_pixel", "SAMPLES", 1, 65536, dtype="i64", step=2., kind="scale"),
        _dial("oversampling", "OVERSAMPLE", 1, 4, 1, "i64"),
        _switch("progressive_still", "HOLD LAMPS", SWITCH, False),
        _switch("camera_visible", "SHOW CAMERA", SWITCH, False))),
    "photo-film": ("FILM RESPONSE", tuple(
        _dial(f"film_response.centers_nm.{k}", f"{band} NM", 380., 780., centre)
        for k, (band, centre) in enumerate((("RED", 650.), ("GREEN", 550.), ("BLUE", 450.)))) + tuple(
        _dial(f"film_response.sigmas_oct.{k}", f"{band} WIDTH", .01, 1., .06, step=2. ** -7)
        for k, band in enumerate(("RED", "GREEN", "BLUE")))),
    "photo-retouch": ("RETOUCH", (
        _dial("exposure", "EV", -6., 6., 0., step=.125), _dial("gamma", "GAMMA", .2, 3., 1., step=.0625),
        _dial("saturation", "SATURATION", 0., 2., 1., step=.0625), _dial("vibrance", "VIBRANCE", -1., 1., 0., step=.0625),
        _dial("whitebalance", "WARMTH", -3., 3., 0., step=.125), _dial("tint", "TINT", -3., 3., 0., step=.125),
        _dial("intensity", "INTENSITY", 0., 3., 1., step=.0625), _dial("black_point", "BLACK", 0., .5, 0., step=2. ** -6),
        _switch("normalization", "WHITE FROM", ("auto99", "manual", "percentile", "specular"), "auto99"),
        _dial("normalization_percentile", "PERCENTILE", 1., 100., 99.),
        _switch("tone_curve", "TONE", ("exponential", "linear"), "exponential"),
        _switch("display_look", "LOOK", ("reference", "color_priority"), "reference"),
        _switch("firefly_filter", "FIREFLIES", SWITCH, False),
        _dial("firefly_threshold", "FIREFLY X", 2., 64., 8.),
        _switch("edge_smoothing", "SMOOTH", SWITCH, False),
        _switch("linear_denoise", "DENOISE", SWITCH, True))),
}


def survey(graph):
    """What the units' rows need of the house (nodus photo_settings.h): each unit's card, with its controls as fields of
    its table, and the cameras in the order the selector names them. None in a house without the units."""
    cards = {}
    for node in graph["nodes"]:
        for board in (node.get("pcb_machine") or {}).get("boards", ()):
            for chip in board["chips"]:
                if chip["source"] == SOURCE:
                    cards[chip["settings"]["stage"]] = node["identity"]
    if not cards:
        return None
    if missing := STAGES.keys() - cards.keys():
        raise ValueError(f"The photo rack lacks the control units {sorted(missing)}")
    knobs = {n["identity"] for n in graph["nodes"] if n.get("setting") and n.get("control_role")}
    units = []
    for stage, (_, controls) in STAGES.items():
        unit = {"board": cards[stage], "selector": "", "controls": [], "knobs": []}
        for control in controls:
            field = control["name"].replace(".", "_")
            stops = control.get("positions", ())
            knob = f"{cards[stage].removesuffix('.main')}.knob_{field}"
            if knob not in knobs:
                raise ValueError(f"The photo control {knob} is not fitted")
            # the diagnostic bench's own record of a knob (map_bench_scalar): what it is of, and what a detent does
            unit["knobs"].append({"identity": knob, "field": field,
                                  "step": len(stops) if stops else control["step"],
                                  "kind": "switch" if stops else control["kind"]})
            if control["name"] == SELECTOR:
                unit["selector"] = field
                continue
            positions = control.get("positions", ())
            start = control["start"]
            unit["controls"].append({
                "field": field, "name": ("retouch." if stage == "photo-retouch" else "") + control["name"],
                "start": positions.index(start) if positions else control["range"][0] if start is None else start,
                "whole": control["dtype"] == "i64" and not positions, "positions": list(positions),
                "range": [0, len(positions) - 1] if positions else list(control["range"])})
        units.append(unit)
    return {"units": units, "cameras": list(CAMERAS)}


def control_unit(name):
    """One stage's unit: its faceplate, its card and its network board."""
    title, controls = STAGES[name]
    rows = -(-len(controls) // PER_ROW)
    mesh, (_, y), face = rack.rack_chassis(name, title.title(), f"The photo's {title.lower()} settings.",
                                           units=1 + rows, depth=DEPTH, rated_w=8.)
    pitch = 2 * (rack.PANEL_ROOM_HALF_WIDTH - .012) / PER_ROW
    pins, connectors = [pcb.Pin("settings", "out", SETTINGS)], []

    def ink(tag, text, x, at, height):
        mesh.parts.append(print_labels.decal(f"{name}.{tag}", text, (x, at, face + .0062), (1, 0, 0), (0, 0, 1), height,
                                             ink="pad-white"))

    top = y + .5 * (1 + rows) * lab.RACK_U - .010
    ink("legend", title, 0., top, .005)
    for k, control in enumerate(controls):
        x = (k % PER_ROW - .5 * (PER_ROW - 1)) * pitch
        at = top - .030 - .040 * (k // PER_ROW)
        key = control["name"].replace(".", "_")
        stops = control.get("positions")
        attributes = {"setting": control["name"], "control_label": control["legend"],
                      "control_role": "switch" if stops else "knob", "control_pointer": f"{name}.pointer_{key}"}
        if stops:
            attributes.update(control_positions=[str(stop) for stop in stops], control_value=stops.index(control["start"]))
        else:
            low = control["range"][0]
            attributes.update(control_range=list(control["range"]),
                              control_value=low if control["start"] is None else control["start"],
                              control_start="own" if control["start"] is None else control["start"])
            attributes["control_step"] = control["step"]
            if control["kind"] == "scale":
                attributes["control_multiplicative"] = True
        parts, lines = lab.knob(name, key, x, at, face + .006, attributes)
        mesh.parts.extend(parts)
        mesh.lines.extend(lines)
        ink(f"{key}_label", control["legend"], x, at - .017, .0034)
        pins.append(pcb.Pin(key, "state", pcb.Signal(control["dtype"], 1, 1, 60., control["legend"])))
        connectors.append(pcb.Connector(key, f"settings.{key}", parts[0].identity, "panel-control"))
    chip = pcb.Chip("settings", "nodus", tuple(pins), source=SOURCE, settings={"stage": name})
    mesh.parts.append(_box(f"{name}.main", (-.14, y - .025, .02), (.14, y - .022, .16), "fr4-laminate",
                           role="circuit-board", pcb_machine=asdict(pcb.Machine(name, [pcb.Board("main", [chip])], connectors))))
    server_parts.fit_rj45(mesh, addressed=False)
    return mesh


def control_units():
    return {name: control_unit(name) for name in STAGES}

"""CRT products as modular machines: modules seated, contacts wired, and the
law chain that follows from what is installed (modular_assembly)."""
import importlib
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import crt_scope_panel as panel  # noqa: E402
import modular_assembly as modular  # noqa: E402
import oscilloscope_parts as scope  # noqa: E402
import signal_ports  # noqa: E402
import studio_parts  # noqa: E402

PRODUCTS = sorted(scope.PRODUCTS)
#: the law modules a CRT is built from, and the stages that are no module's:
#: the broadcast the TV set receives
LAW_MODULES = ("crt_scope_board", "crt_emitter", "crt_plates", "crt_yoke", "crt_envelope",
               "crt_screen", "crt_tv_board", "crt_yoke_driver")
SOURCES = {("crt_tv_board", "tv_station")}


@lru_cache(maxsize=None)
def _doc(product):
    return scope.crt_machine(product).build_graph()


@lru_cache(maxsize=None)
def _laws(module):
    return importlib.import_module(module).stage_laws()


def _node(graph, identity):
    return next(n for n in graph["nodes"] if n["identity"] == identity)


def _column(symbol):
    name = str(symbol)
    return name[:-len("_next")] if name.endswith("_next") else name


# ---------------------------------------------------------------- assembly
@pytest.mark.parametrize("product", PRODUCTS)
def test_every_contact_is_fed_every_seat_mated(product):
    report = modular.assembly_report(_doc(product))
    assert report == {"unfed": [], "pinout_faults": [], "doubly_fed": [], "loose_mounts": []}


@pytest.mark.parametrize("product", PRODUCTS)
def test_every_column_read_is_written_or_an_operating_point(product):
    assert modular.law_report(_doc(product), panel.PARAMS) == []


@pytest.mark.parametrize("product", PRODUCTS)
def test_the_chain_runs_every_installed_stage_after_what_it_reads(product):
    doc = _doc(product)
    chain = modular.law_chain(doc)
    assert sorted(chain) == sorted(modular.installed_laws(doc))
    written = set()
    for module, stage in chain:
        eqs = _laws(module)[stage]
        for eq in eqs:
            for column in {str(f) for f in eq.rhs.free_symbols}:
                # a hard output another installed stage writes is already written
                writers = [(m, s) for m, s in chain
                           if any(_column(e.lhs) == column and not str(e.lhs).endswith("_next")
                                  for e in _laws(m)[s])]
                assert not writers or set(writers) <= written | {(module, stage)}, (stage, column)
        written.add((module, stage))


def test_every_law_stage_is_installed_in_some_product():
    installed = {s for product in PRODUCTS for s in modular.installed_laws(_doc(product))}
    every = {(module, stage) for module in LAW_MODULES for stage in _laws(module)}
    assert installed | SOURCES == every


def test_the_tv_chain_keeps_the_verified_order():
    chain = [s for _m, s in modular.law_chain(_doc("tv_set"))]
    order = ["tv_receiver", "yoke_vertical_amp", "hout_edge", "hout_advance",
             "tv_yoke_coupling", "crt_yoke_field", "crt_yoke_exit", "crt_flight"]
    assert [s for s in chain if s in order] == order


# ---------------------------------------------------------------- modules
MODULES = {"electrostatic tube": lambda: scope.crt_tube("electrostatic"),
           "magnetic tube": lambda: scope.crt_tube("magnetic"),
           "yoke": scope.deflection_yoke, "hv supply": scope.hv_supply,
           "scope amplifier": scope.scope_amplifier, "tv receiver": scope.tv_receiver,
           "deflection board": scope.deflection_board}


@pytest.mark.parametrize("name", sorted(MODULES))
def test_a_modules_contacts_are_its_laws_own(name):
    machine = MODULES[name]()
    reads, writes = set(), set()
    for part in machine.parts:
        law = part.attributes.get("law")
        if law:
            for stage in law["stages"]:
                for eq in _laws(law["module"])[stage]:
                    reads |= {str(f) for f in eq.rhs.free_symbols}
                    writes.add(_column(eq.lhs))
    for part in machine.parts:
        for port in part.ports:
            if port.flow == "in":
                assert port.column in reads, port.identity
            elif port.flow == "out":
                # a module with no law sets an operating point (the HV supply's voltage)
                assert port.column in writes or (not writes and port.column in panel.PARAMS), \
                    port.identity


def test_every_panel_control_belongs_to_a_module_or_the_display():
    owned = list(modular.controls_of([build() for build in MODULES.values()]))
    owned += scope.DISPLAY_CONTROLS
    assert sorted(owned) == sorted(name for name, *_ in panel.CONTROLS)


@pytest.mark.parametrize("product", PRODUCTS)
def test_one_knob_per_control_of_the_installed_modules(product):
    doc = _doc(product)
    modules, _columns = scope.product_modules(product)
    knobs = [n for n in doc["nodes"] if n.get("part_role") == "control-knob"]
    assert [k["control_role"] for k in knobs] == list(
        modular.controls_of([m for _n, m, _b, _h in modules]))
    chain = modular.law_chain(doc)
    read = {str(f) for m, s in chain for eq in _laws(m)[s] for f in eq.rhs.free_symbols}
    for knob in knobs:
        assert knob["law_column"] in panel.PARAMS and knob["law_column"] in read


# ---------------------------------------------------------------- what cannot be built
def _assembled(modules, columns):
    controls = modular.controls_of([m for _n, m, _b, _h in modules])
    bays = [bay for _n, _m, bay, host in modules if host == "chassis"]
    root = scope.chassis("test", "test", "", controls, bays)
    return modular.assemble("test", "test", "", ("chassis", root),
                            [modular.Fit(*row) for row in modules], columns).build_graph()


def test_a_flyback_cannot_drive_plates():
    doc = _assembled([("tube", scope.crt_tube("electrostatic"), "tube", "chassis"),
                      ("hv", scope.hv_supply(), "hv", "chassis"),
                      ("receiver", scope.tv_receiver(), "drive_a", "chassis"),
                      ("deflection", scope.deflection_board(), "drive_b", "chassis")],
                     ("blank", "grid_voltage", "h_drive_edge_time", "v_input", "supply_voltage"))
    unfed = modular.assembly_report(doc)["unfed"]
    assert unfed == ["tube/electrostatic_tube.neck.in_x_deflection_voltage",
                     "tube/electrostatic_tube.neck.in_y_deflection_voltage"]
    with pytest.raises(ValueError, match="0 in contacts"):
        modular.harness(doc, ("h_current",))


def test_a_magnetic_tube_without_its_yoke_is_missing_the_deflection():
    doc = _assembled([("tube", scope.crt_tube("magnetic"), "tube", "chassis"),
                      ("hv", scope.hv_supply(), "hv", "chassis"),
                      ("drive", scope.scope_amplifier(), "drive_a", "chassis")],
                     ("blank", "supply_voltage"))
    missing = dict(modular.law_report(doc, panel.PARAMS))
    assert set(missing) == {f"deflected_{a}" for a in "xyz"} | {f"deflected_p_{a}" for a in "xyz"}


# ---------------------------------------------------------------- drawing
@pytest.mark.parametrize("face", scope.FACES)
def test_one_margin_round_the_screen_and_the_fascia(face):
    """Inside the front panel's border bevel, the bezel's window and the fascia
    are spaced by one margin: left, between screen and controls, right, top
    and bottom."""
    doc = scope.crt_machine("lab_scope", face=face).build_graph()
    front = _node(doc, "chassis/crt-oscilloscope.front_panel")
    fascia = _node(doc, "chassis/crt-oscilloscope.fascia")
    cx, cy, _ = front["reference_position"]
    hx, hy = (h - front["loft_profile_m"][-1][0] for h in front["loft_half_m"])
    (fx, fy, _), (fhx, fhy, _) = fascia["reference_position"], fascia["body_half_extent_m"]
    bezels = [n for n in doc["nodes"] if "bezel_window_half_m" in n]
    (w,) = {n["bezel_window_half_m"] for n in bezels}
    left = min(n["reference_position"][0] - (n.get("outer_radius_m") or n["body_half_extent_m"][0])
               for n in bezels)
    right = max(n["reference_position"][0] + (n.get("outer_radius_m") or n["body_half_extent_m"][0])
                for n in bezels)
    gaps = [left - (cx - hx), (fx - fhx) - right, (cx + hx) - (fx + fhx),
            (cy + hy) - (fy + fhy), (fy - fhy) - (cy - hy)]
    assert right - left == pytest.approx(2 * w)
    assert gaps == pytest.approx([scope.PANEL_MARGIN] * 5)


@pytest.mark.parametrize("face", scope.FACES)
def test_the_hull_is_folded_sheet_tucked_under_the_front(face):
    doc = scope.crt_machine("lab_scope", face=face).build_graph()
    hull = {n["hull"]: n for n in doc["nodes"] if "hull" in n and n["hull"] != "wrapper-flange"}
    assert set(hull) == {"bottom-pan", "front-panel", "control-bevel", "wrapper", "back-panel"}
    assert {hull[k]["material"] for k in ("bottom-pan", "front-panel", "back-panel")} == {"aluminium"}
    assert hull["wrapper"]["material"] == "beige-wrinkle-paint"
    xs = [q[0] for q in hull["wrapper"]["sheet_path_m"]]
    lip = hull["front-panel"]["loft_profile_m"][0][0]
    # the wrapper's outside sits inside the front panel's lip, which reaches back past its front end
    assert max(xs) + lip <= hull["front-panel"]["loft_half_m"][0]
    wrapper_front = hull["wrapper"]["reference_position"][2] + hull["wrapper"]["sheet_half_length_m"]
    assert hull["front-panel"]["reference_position"][2] + hull["front-panel"]["loft_profile_m"][0][1] \
        < wrapper_front
    flanges = [n for n in doc["nodes"] if n.get("hull") == "wrapper-flange"]
    screws = [n for n in doc["nodes"] if n.get("part_role") == "fastener"]
    assert len(flanges) == 3 and len(screws) >= 8
    back = hull["back-panel"]["reference_position"][2] - hull["back-panel"]["body_half_extent_m"][2]
    assert all(n["reference_position"][2] < back for n in flanges + screws)


def test_every_knob_has_a_scale_ring_and_a_pointer():
    doc = _doc("lab_scope")
    knobs = {n["identity"]: n for n in doc["nodes"] if n.get("part_role") == "control-knob"}
    rings = [n for n in doc["nodes"] if n.get("part_role") == "control-scale"]
    pointers = [n for n in doc["nodes"] if n.get("part_role") == "control-pointer"]
    def knob_of(part):
        (knob,) = [o for e in doc["edges"] if part["identity"] in (e["a"], e["b"])
                   for o in (e["a"], e["b"]) if o in knobs]
        return knobs[knob]
    assert sorted(knob_of(n)["identity"] for n in rings) == sorted(knobs) \
        == sorted(knob_of(n)["identity"] for n in pointers)
    for ring in rings:
        knob = knob_of(ring)
        assert ring["inner_radius_m"] > knob["drum_radius_m"]
        assert ring["reference_position"][:2] == knob["reference_position"][:2]
    for pointer in pointers:
        knob = knob_of(pointer)
        assert pointer["material"] == "white-enamel" and pointer["pointer_angle_deg"] == knob["pointer_angle_deg"]
        top = knob["reference_position"][2] + 0.5 * knob["drum_length_m"]
        assert pointer["reference_position"][2] - pointer["body_half_extent_m"][2] == pytest.approx(top)


@pytest.mark.parametrize("product", PRODUCTS)
def test_every_dial_and_jack_has_a_clear_label_region(product):
    doc = _doc(product)
    ident = scope.PRODUCTS[product]["identity"]
    fascia = _node(doc, f"chassis/{ident}.fascia")
    (cx, cy, _), (hx, hy, _) = fascia["reference_position"], fascia["body_half_extent_m"]
    controls = [n for n in doc["nodes"] if n.get("part_role") in ("control-knob", "signal-jack")]
    assert controls and all("label_region" in n for n in controls)
    rect = lambda n: (lambda c, h: (c[0] - h[0], c[1] - h[1], c[0] + h[0], c[1] + h[1]))(
        n["label_region"]["center_m"], n["label_region"]["half_extent_m"])
    def body(n):
        (x, y, _), r = n["reference_position"], n.get("drum_radius_m") or n["body_half_extent_m"][0]
        r = scope.SCALE_RING[1] if n.get("part_role") == "control-knob" else r
        return x - r, y - r, x + r, y + r
    overlap = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
    for n in controls:
        x0, y0, x1, y1 = rect(n)
        assert cx - hx <= x0 and x1 <= cx + hx and cy - hy <= y0 and y1 <= cy + hy, n["identity"]
        assert n["label_region"]["center_m"][2] == pytest.approx(scope.FACE_Z)
        for other in controls:
            assert not overlap(rect(n), body(other)), (n["identity"], other["identity"])
            assert other is n or not overlap(rect(n), rect(other)), (n["identity"], other["identity"])


def test_a_rectangular_tube_shows_the_whole_raster():
    doc = scope.crt_machine("lab_scope", face="rectangular").build_graph()
    face = _node(doc, "tube/electrostatic_tube.faceplate")
    assert face["faceplate"] == "rectangular" and "shape" not in face
    assert min(face["body_half_extent_m"][:2]) >= 0.5 * panel.SPAN
    round_screen = _node(_doc("lab_scope"), "tube/electrostatic_tube.faceplate")["screen"]
    assert face["screen"] == {**round_screen, "shape": "rectangular"} and round_screen["shape"] == "round"
    top = _node(doc, "chassis/crt-oscilloscope.bezel_top")
    assert top["reference_position"][1] - top["body_half_extent_m"][1] - face["reference_position"][1] \
        >= 0.5 * panel.SPAN


def test_tube_is_drawn_from_the_law_parameters():
    p = panel.PARAMS
    lab, tv = _doc("lab_scope"), _doc("tv_set")
    face = _node(lab, "tube/electrostatic_tube.faceplate")
    neck = _node(lab, "tube/electrostatic_tube.neck")
    gun = _node(lab, "tube/electrostatic_tube.gun")
    yoke = _node(tv, "yoke/deflection_yoke.coils")
    tv_gun = _node(tv, "tube/magnetic_tube.gun")
    # law z differences survive the placement exactly
    face_z = face["reference_position"][2] - 0.5 * face["drum_length_m"]
    cathode_z = gun["reference_position"][2] - 0.5 * gun["drum_length_m"]
    yoke_z = yoke["reference_position"][2] - 0.5 * yoke["thickness_m"]
    tv_cathode_z = tv_gun["reference_position"][2] - 0.5 * tv_gun["drum_length_m"]
    assert face_z - cathode_z == pytest.approx(p["screen_z"], abs=1e-12)
    assert yoke_z - tv_cathode_z == pytest.approx(p["yoke_z"], abs=1e-12)
    assert face["drum_length_m"] == pytest.approx(p["faceplate_thickness"])
    assert neck["drum_radius_m"] == pytest.approx(p["neck_radius"])
    assert (yoke["inner_radius_m"], yoke["outer_radius_m"], yoke["thickness_m"]) == \
        pytest.approx((p["yoke_radius"], p["ferrite_radius"], p["yoke_length"]))
    assert face["screen"]["radius_of_curvature_m"] == p["faceplate_radius"]
    for key, axis in (("y_plates", 1), ("x_plates", 0)):
        a = _node(lab, f"tube/electrostatic_tube.{key}_minus")
        b = _node(lab, f"tube/electrostatic_tube.{key}_plus")
        inner = (b["reference_position"][axis] - b["body_half_extent_m"][axis]) - \
                (a["reference_position"][axis] + a["body_half_extent_m"][axis])
        assert inner == pytest.approx(p[key[0] + "_plate_gap"], abs=1e-12)


def test_the_lab_scope_has_plates_and_the_tv_a_yoke():
    lab = {n.get("part_role") for n in _doc("lab_scope")["nodes"]}
    tv = {n.get("part_role") for n in _doc("tv_set")["nodes"]}
    assert "deflection-plate" in lab and "deflection-yoke" not in lab
    assert "deflection-yoke" in tv and "deflection-plate" not in tv


def test_probe_jacks_feed_the_amplifier_signal_columns():
    doc = _doc("lab_scope")
    # CH1 is the Y input; CH2 is the X input the X-Y switch routes to the X plates
    jacks = signal_ports.signal_jacks(doc)
    assert [j["device_input"] for j in jacks] == ["signal", "x_signal", "ext_trigger"]
    for jack in jacks:
        assert jack["device_part"] == "drive/scope_amplifier.board"
        assert jack["device_input"] in panel.PARAMS
        assert jack["insert"] == signal_ports.PASS_THROUGH and jack["board"] is None


@pytest.mark.parametrize("product", PRODUCTS)
def test_knobs_sit_on_the_fascia_clear_of_the_jacks(product):
    doc = _doc(product)
    ident = scope.PRODUCTS[product]["identity"]
    fascia = _node(doc, f"chassis/{ident}.fascia")
    (cx, cy, _), (hx, hy, _) = fascia["reference_position"], fascia["body_half_extent_m"]
    jacks = [n for n in doc["nodes"] if n.get("part_role") == "signal-jack"]
    assert jacks
    for knob in (n for n in doc["nodes"] if n.get("part_role") == "control-knob"):
        (x, y, _), r = knob["reference_position"], knob["drum_radius_m"]
        assert cx - hx <= x - r and x + r <= cx + hx, knob["identity"]
        assert cy - hy <= y - r and y + r <= cy + hy, knob["identity"]
        for jack in jacks:
            jx, jy, _ = jack["reference_position"]
            assert max(abs(jx - x), abs(jy - y)) > r, (knob["identity"], jack["identity"])


def test_scope_is_a_studio_instrument_not_an_optic():
    catalog = studio_parts.studio_part_catalog()
    entry = catalog["instruments"][0]
    assert tuple(e["key"] for e in catalog["instruments"]) == (
        "crt-oscilloscope", "crt-oscilloscope/rectangular-tube", "tone-generator", "raster-source",
        "ab-switch", "stereo-sampler", "stereo-amplifier", "equipment-rack/16U", "crt-bench",
        "crt-raster-bench", "crt-full-bench", "crt-full-bench/uncabled", "crt-whole-bench",
        "crt-whole-bench/uncabled", "crt-rack-bench", "crt-rack-bench/uncabled",
        "crt-rack-amp-bench", "crt-rack-amp-bench/uncabled")
    assert entry["key"] not in {p["key"] for p in catalog["parts"]}
    t = entry["triangles"]
    assert len(t["vertices_m"]) == 9 * len(t["body"])
    screens = [b for b in entry["bodies"] if b.get("screen")]
    assert [b["identity"] for b in screens] == ["tube/electrostatic_tube.faceplate"]
    drawn = set(t["body"])
    assert all(i in drawn for i, b in enumerate(entry["bodies"]) if b["role"] == "control-knob")
    # the instrument's bodies stand on the ground (members are its contact lines)
    v = np.asarray(t["vertices_m"]).reshape(-1, 9)[:, 1::3]
    bodies = [i for i, b in enumerate(entry["bodies"]) if b["kind"] == "node"]
    assert v[np.isin(t["body"], bodies)].min() == pytest.approx(0.0, abs=1e-9)

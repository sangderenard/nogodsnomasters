"""The dimmer pack, its tungsten fresnel and the speed-ring modifiers."""
import math

import sympy as sp

import dimmer_law
import hot_light_parts
import light_modifiers
import tungsten_head_law


_COMPILED = {}


def _step(laws, values):
    """Evaluate `laws` in order (a plain-float reference, not what runs)."""
    key = id(laws)
    if key not in _COMPILED:
        _COMPILED[key] = [(str(eq.lhs), sorted(map(str, eq.rhs.free_symbols)),
                           sp.lambdify(sorted(eq.rhs.free_symbols, key=str), eq.rhs, "math")) for eq in laws]
    out = {}
    for name, args, f in _COMPILED[key]:
        env = {**values, **out}
        out[name] = float(f(*[env[a] for a in args]))
    return out


def test_the_firing_angle_gives_exactly_the_curve():
    g = sp.Symbol("g")
    f = sp.lambdify(g, dimmer_law.firing_angle(g), "math")
    worst = max(abs(dimmer_law.reference_rms(f(k / 100)) - k / 100) for k in range(1, 100))
    assert worst < 1e-9


def test_a_dimmed_fresnel_settles_and_the_breaker_holds_it():
    ch = {**dimmer_law.params(1), "ch_1_level": 0.5, "ch_1_curve": 1.0}     # power curve: half the power
    lamp = dict(tungsten_head_law.PARAMS)
    pack = dimmer_law.stage_laws(1)["pack"]
    head = tungsten_head_law.stage_laws()
    head = head["lamp"] + head["beam"]
    for _ in range(500):                                          # 2 s at 4 ms
        lamp_r = (lamp["lamp_resistance_cold_ohm"] + (lamp["lamp_resistance_hot_ohm"] - lamp["lamp_resistance_cold_ohm"])
                  * min(1, max(0, (lamp["filament_temperature_k"] - 293.15) / (3200 - 293.15))))
        ch["ch_1_load_ohm"] = lamp_r
        o = _step(pack, ch)
        ch["ch_1_breaker_heat"], ch["ch_1_tripped"] = o["ch_1_breaker_heat_next"], o["ch_1_tripped_next"]
        lamp["lamp_voltage_v"] = o["ch_1_output_v"]
        h = _step(head, lamp)
        lamp["filament_temperature_k"] = h["filament_temperature_k_next"]
    assert abs(o["ch_1_output_v"] - 120 * math.sqrt(0.5)) < 0.05
    assert ch["ch_1_tripped"] == 0.0                                 # a cold filament's inrush does not trip it
    assert 0.2 < h["light_relative"] < 0.45                          # tungsten: lumens ~ V^3.4 (0.707^3.4 = 0.31)
    assert 2500 < h["colour_k"] < 3000                               # dimmed tungsten warms


def test_an_overload_trips_and_latches_until_reset():
    ch = {**dimmer_law.params(1), "ch_1_level": 1.0, "ch_1_load_ohm": 6.0}  # 20 A on a 10 A breaker
    pack = dimmer_law.stage_laws(1)["pack"]
    t = 0.0
    while ch["ch_1_tripped"] < 0.5 and t < 60:
        o = _step(pack, ch)
        ch["ch_1_breaker_heat"], ch["ch_1_tripped"] = o["ch_1_breaker_heat_next"], o["ch_1_tripped_next"]
        t += ch["dt"]
    assert 8.0 < t < 12.0                                            # twice rated: BREAKER_S / 3
    assert _step(pack, ch)["ch_1_output_v"] == 0.0


def test_the_machines_build_and_declare_what_studio_reads():
    import pcb

    for build in (*hot_light_parts.HOT_LIGHT_PARTS.values(), *light_modifiers.MODIFIER_PARTS.values()):
        build().build_graph()
    pack = hot_light_parts.dimmer_pack()
    board = next(part.attributes["pcb_machine"] for part in pack.parts if "pcb_machine" in part.attributes)
    circuit = pcb.machine_from_record(board)
    for outlet in (part for part in pack.parts if part.attributes.get("port_role") == "dimmer-output"):
        column = outlet.attributes["carries"]
        pin = circuit.chips()["dimmer"].pin(column)
        assert pin.direction == "out" and pin.signal.element == "f64"
        assert any(port.part == outlet.identity and port.pin == f"dimmer.{column}" for port in circuit.connectors)
    lens = next(p for p in hot_light_parts.fresnel().parts if p.part_role == "emitter")
    assert lens.attributes["emitter"]["column"] == "light_relative"
    box = light_modifiers.softbox()
    front = next(p for p in box.parts if p.part_role == "emitter")
    assert front.attributes["emitter"]["lambertian"] and front.attributes["emitter"]["grid_half_angle_deg"] == 45.0


def test_photo_board_notebooks_keep_each_placed_controller_request(tmp_path):
    import json
    import yaml

    from chip_programmer import export_board_notebooks
    from light_table_scene import Placement, compose
    from photo_cabinet import photo_cabinet

    contracts = tmp_path / "compiler/extraction_contracts"
    contracts.mkdir(parents=True)
    (contracts / "program_extraction.yaml").write_text("{}",encoding="utf-8")
    nodes = compose([Placement("photo",photo_cabinet(),(0.,0.,0.))])["nodes"]
    books = export_board_notebooks(nodes,tmp_path,contracts.parent)
    assert {book["board"] for book in books} == {
        "photo/dimmer/dimmer-pack.board", "photo/sync/sync-distributor-rack.board"}
    assert len({book["source"] for book in books}) == 2
    for book in books:
        request = json.loads((tmp_path/book["request"]).read_text(encoding="utf-8"))
        contract = yaml.safe_load((tmp_path/book["contract"]).read_text(encoding="utf-8"))
        entry, lanes = {"Dimmer pack":("dimmer_row",4), "Flash sync distributor":("sync_row",8)}[book["label"]]
        assert request["row_entry"] == entry and request["backend"] == "llvm"
        assert "source_text" not in request and "output_dir" not in request
        assert f"def {entry}(" in (tmp_path/book["source"]).read_text(encoding="utf-8")
        assert all(column["shape"] == [lanes] for column in request["columns"])
        assert [value["parameter"] for value in contract["program_abi"]["values"]] == [
            column["name"] for column in request["columns"] if column["role"] == "input"]
        if entry == "dimmer_row":
            table = (tmp_path/book["socket_table"]).read_text(encoding="utf-8").splitlines()
            fields = (tmp_path/book["socket_class"]).read_text(encoding="utf-8").splitlines()
            assert "socket dimmer" in table and not any(line.startswith("tool ") for line in table)
            assert {"bind dimmer heat_next heat", "bind dimmer tripped_next tripped"} <= set(table)
            assert {"field heat float64 4", "field tripped float64 4", "field output_v float64 4"} <= set(fields)

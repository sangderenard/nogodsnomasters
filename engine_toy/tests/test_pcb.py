"""Boards, traces and cables: the contracts the Nodus lowering reads."""
import pytest

import pcb
import pcb_synth
from pcb import Bench, Board, Cable, Chip, Connector, Machine, Pin, Signal, Trace

A = Signal("f64", 1, 64, 48000.0)


def test_the_synth_bench_plans_its_tables_and_edges():
    p = pcb.plan(pcb_synth.bench())
    osc = next(s for s in p.schedules if s.machine == "osc")
    assert osc.rows == ("automation_receiver", "tone", "matrix")
    assert osc.klass == "realtime" and abs(osc.period_s - 64 / 48000) < 1e-12
    assert "tone.phase" in osc.state
    audio = next(f for f in p.fifos if f.reader == "fft.input")
    assert audio.stride == 64 and audio.packets_per_read == 16 and audio.keep == 0
    # the realtime oscillator never waits: the edge holds the analyser's whole deadline beyond one read
    assert audio.slots >= 16 + 64
    assert audio.legend().startswith("KPN LOSSLESS")


def test_a_complex_signal_is_paired_f64_lanes():
    assert Signal("c128", 513, 1, 46.875).stride == 1026


def _one(chips, traces, connectors=(), klass="normal", name="m"):
    return Machine(name, [Board("b", list(chips), list(traces))], list(connectors), klass)


def test_a_trace_between_mismatched_signals_is_refused():
    w = Chip("w", "sympy", (Pin("o", "out", A),))
    r = Chip("r", "sympy", (Pin("i", "in", Signal("f64", 2, 64, 48000.0)),))
    with pytest.raises(ValueError, match="meets"):
        pcb.schedule(_one([w, r], [Trace("w.o", ("r.i",))]))


def test_a_loop_without_state_is_refused_and_one_with_state_runs():
    a = Chip("a", "sympy", (Pin("i", "in", A), Pin("o", "out", A)))
    b = Chip("b", "sympy", (Pin("i", "in", A), Pin("o", "out", A)))
    with pytest.raises(ValueError, match="no state pin"):
        pcb.schedule(_one([a, b], [Trace("a.o", ("b.i",)), Trace("b.o", ("a.i",))]))
    c = Chip("c", "sympy", (Pin("i", "in", A), Pin("s", "state", A)))
    d = Chip("d", "sympy", (Pin("i", "in", A), Pin("o", "out", A)))
    s = pcb.schedule(_one([c, d], [Trace("c.s", ("d.i",)), Trace("d.o", ("c.i",))]))
    assert s.rows == ("d", "c") and s.state == ("c.s",)


def test_a_realtime_writer_cannot_wait_on_a_background_reader():
    w = _one([Chip("w", "sympy", (Pin("o", "out", A),))], [], [Connector("out", "w.o")], "realtime", "w")
    r = _one([Chip("r", "sympy", (Pin("i", "in", A),))], [], [Connector("in", "r.i")], "background", "r")
    with pytest.raises(ValueError, match="keep the newest"):
        pcb.plan(Bench([w, r], [Cable("w.out", "r.in")]))
    f = pcb.plan(Bench([w, r], [Cable("w.out", "r.in", keep=4)])).fifos[0]
    assert f.keep == 4 and f.legend().startswith("NEWEST 4")


def test_a_reader_frame_must_be_whole_packets():
    w = _one([Chip("w", "sympy", (Pin("o", "out", A),))], [], [Connector("out", "w.o")], name="w")
    r = _one([Chip("r", "sympy", (Pin("i", "in", Signal("f64", 1, 100, 48000.0)),))], [], [Connector("in", "r.i")],
             name="r")
    with pytest.raises(ValueError, match="whole number"):
        pcb.plan(Bench([w, r], [Cable("w.out", "r.in")]))


def test_a_circuit_cable_joins_its_machines_into_one_table():
    tone = Chip("src", "sympy", (Pin("o", "out", A),))
    load = Chip("load", "sympy", (Pin("i", "in", A),))
    src = _one([tone], [], [Connector("out", "src.o")], "realtime", "amp")
    spk = _one([load], [], [Connector("in", "load.i")], "realtime", "speaker")
    p = pcb.plan(Bench([src, spk], [Cable("amp.out", "speaker.in", circuit=True)]))
    assert [s.machine for s in p.schedules] == ["amp+speaker"] and p.fifos == ()
    assert p.schedules[0].rows == ("amp/src", "speaker/load")


def test_the_studio_set_reads_its_boards_off_its_meshes():
    import pcb_studio
    bench, (dist, lights) = pcb_studio.bench()
    p = pcb.plan(bench)
    radio = [f for f in p.fifos if f.radio_channel]
    assert sorted((f.writer, f.reader, f.radio_channel) for f in radio) == [
        ("dist.radio_1", "light0.radio", 1), ("dist.radio_2", "light1.radio", 2), ("dist.radio_3", "light2.radio", 3)]
    assert all(f.keep == 1 and f.signal.element == "bool" for f in radio)
    # the DIP rockers drawn on each light are its board's channel
    for mesh, machine in zip(lights, bench.machines[2:]):
        dip = next(q for q in mesh.parts if q.attributes.get("control_role") == "channel")
        chan = next(c.channel for c in machine.connectors if c.kind == "radio")
        assert dip.attributes["control_value"] + 1 == chan


def test_photo_cabinet_sync_controls_resolve_to_installed_board_pins():
    from photo_cabinet import photo_cabinet

    graph = photo_cabinet(cabled=False).build_graph()
    board, = (node for node in graph["nodes"] if node.get("pcb_machine", {}).get("name") == "sync-distributor-rack")
    controls = pcb.placed_panel_controls(graph["nodes"])
    parts = {node["identity"]: node for node in graph["nodes"]}
    sync_controls = {part: binding for part, binding in controls.items() if binding["placement"] == board["identity"]}
    assert len(sync_controls) == 25
    for part, binding in sync_controls.items():
        assert binding["pin"] == parts[part]["law_column"]
        assert binding["firmware"] == "sync_rows.row_request(batch=8)"


def test_photo_cabinet_dimmer_manual_controls_reach_its_board():
    from photo_cabinet import photo_cabinet

    nodes = photo_cabinet(cabled=False).build_graph()["nodes"]
    board, = (node for node in nodes if node.get("pcb_machine", {}).get("name") == "dimmer-pack")
    machine = pcb.machine_from_record(board["pcb_machine"])
    chip = machine.chips()["dimmer"]
    assert chip.batch == 4 and pcb.schedule(machine).period_s == chip.settings["dt"]
    assert chip.source == "hot_light_rows.row_request('dimmer_row', batch=4)"
    controls = pcb.placed_panel_controls(nodes)
    parts = {node["identity"]: node for node in nodes}
    assert {binding["pin"] for part, binding in controls.items()
            if binding["placement"] == board["identity"] and binding["pin"] == parts[part]["law_column"]} == {
                f"ch_{channel}_{setting}" for channel in range(1, 5)
                for setting in ("level", "mode", "breaker_reset")}


def test_rack_inspection_reports_missing_controls_and_orphaned_contacts():
    from dataclasses import asdict
    from studio_property import rack_inspection

    signal = pcb.Signal("bool")
    machine = pcb.Machine("meter", [pcb.Board("main", [pcb.Chip(
        "meter", "nodus", (pcb.Pin("hold", "in", signal),), source="meter")])],
        [pcb.Connector("hold", "meter.hold", "hold_button", "panel-control")])
    nodes = [{"identity": "rack/meter/board", "pcb_machine": asdict(machine)},
             {"identity": "rack/meter/range", "part_role": "control-knob", "control_label": "Range"},
             {"identity": "rack/meter/sensitivity", "part_role": "control-dip", "control_label": "Sensitivity"},
             {"identity": "rack/power/earth_bus", "part_role": "circuit-board", "law": {"module": "ground_law"}},
             {"identity": "elsewhere/band", "part_role": "control-knob", "control_label": "Band"}]
    orphaned = []
    bindings = pcb.placed_panel_controls(nodes, orphaned=orphaned)
    findings = rack_inspection("rack", nodes, {"rack/meter": [{"id": "rack/meter/range"}]}, bindings, orphaned)
    assert {(row["part"], row["issue"]) for row in findings} == {
        ("Range", "No PCB contact declared"),
        ("Sensitivity", "No PCB contact declared / No 3D hit region"),
        ("meter.hold", "PCB contact has no panel part"),
    }


def test_the_distributor_panel_signals_reach_the_main_boards_io_header():
    import board_from_pcb
    import pcb_studio

    bench, _ = pcb_studio.bench()
    distributor = next(machine for machine in bench.machines if machine.name == "dist")
    design = board_from_pcb.design(distributor, "main")
    for signal in {connector.pin for connector in distributor.connectors}:
        assert {ref for ref, _ in design.nets[signal]} == {"U1", "J_IO"}


def test_the_splitters_coefficients_are_compiled_rows_on_their_boards():
    """Every coefficient the band rows read comes from a compiled coefficient row on the machine's board (a nodus
    chip), not a python chip: the band splitter's edges, the FFT splitter's bin weights, the linear-phase
    splitter's taps (a row a crossover). Only MODE MUSICAL's constant-Q transform is still a python chip."""
    expect = {"band_split": ["coefficients"], "fft_split": ["weights"],
              "fir_split": [f"taps_{j}" for j in range(9)]}
    for name, machine in (("band_split", pcb_synth.band_split()), ("fft_split", pcb_synth.fft_split()),
                          ("fir_split", pcb_synth.fir_split())):
        pcb.plan(Bench([machine], []))
        chips = machine.chips()
        assert [c.name for c in chips.values() if c.kind == "python"] == (["musical"] if name == "fft_split" else [])
        for c in expect[name]:
            assert chips[c].kind == "nodus" and "row_request(" in chips[c].source


def test_every_band_has_its_own_jack_carrying_one_band():
    """A band of a batched row comes out on its own jack (Connector.lane): a cable from it carries one lane."""
    from pcb import Connector, Machine, Board, Chip, Pin, Signal
    audio = Signal("f64", 1, 64, 48000.0, "voltage")
    for machine in (pcb_synth.band_split(), pcb_synth.fft_split(), pcb_synth.fir_split()):
        jacks = [c.name for c in machine.connectors if c.name.startswith("band_")]
        assert jacks == [f"band_{k + 1}" for k in range(10)]
    amp = Machine("amp", [Board("main", [Chip("gain", "nodus", (Pin("input", "in", audio),), source="x")])],
                  [Connector("input", "gain.input")])
    for split, frame in ((pcb_synth.band_split(), 64), (pcb_synth.fir_split(), 64)):
        f = pcb.plan(Bench([split, amp], [Cable(f"{split.name}.band_3", "amp.input")])).fifos[0]
        assert f.signal.lanes == 1 and f.stride == frame


def test_past_sixteen_bands_the_fft_splitter_is_serial_and_network_only():
    """A third-octave FFT splitter (30 bands) has no band jacks or faders: its bands leave by SERIAL (one DE-9,
    every lane) and LINK, whose REST chip serves the history window kept in its DRAM."""
    import synth_rack_parts
    octave, third = pcb_synth.fft_split(), pcb_synth.fft_split(bands_per_octave=3)
    assert len([c for c in octave.connectors if c.name.startswith("band_")]) == 10
    assert [c.name for c in third.connectors] == ["input", "serial"]
    assert next(c for c in third.connectors if c.name == "serial").kind == "de9"
    for m in (octave, third):
        pcb.check_memory(m)
        pcb.plan(Bench([m], []))
        assert "network" in [b.name for b in m.boards] and m.chips()["history"].kind == "memory"
    mesh = synth_rack_parts.fft_split(bands_per_octave=3)
    eps = {e["path"]: e for e in mesh.attributes["rest_manifest"]["endpoints"]}
    assert eps["/history"]["bands"] == 30 and eps["/history"]["frames"] == synth_rack_parts.HISTORY_FRAMES
    nodes = mesh.build_graph()["nodes"]
    assert not [n for n in nodes if str(n.get("control_role", "")).startswith("band_")]
    assert [n.get("part_role") for n in nodes if n.get("part_role") == "bnc-jack"] == ["bnc-jack"]   # IN alone


def test_the_fft_splitters_musical_mode_is_spectral_analyzers_constant_q_chip():
    """MODE MUSICAL: torch_nsgt.CQ_NSGT as a python chip beside the fftfree path, a mode row picking which reaches
    the jacks; its bands sum to the input exactly, MUSICAL_WINDOW / 2 frames late, and a tone lands in its band."""
    import numpy as np
    import band_rows as br
    m = pcb_synth.fft_split(size=256)
    chip = m.chips()["musical"]
    pcb.check_python_chips(m)
    size, frames = 256, 12
    x = np.random.default_rng(2).normal(size=frames * size)
    hist, outs = [0.0] * (br.MUSICAL_WINDOW * size), []
    for t in range(frames):
        res = pcb.run_python_chip(chip, {"input": x[t * size:(t + 1) * size].tolist(), "history": hist})
        hist = res["history"]
        outs.append(np.asarray(res["bands"]).reshape(10, size))
    y = np.concatenate(outs, axis=1)
    lat = (br.MUSICAL_WINDOW // 2) * size
    assert np.max(np.abs(y.sum(axis=0)[lat:] - x[:-lat])) < 1e-12
    assert [t.writer for t in m.boards[0].traces if "mode." in "".join(t.readers)] == \
        ["resynthesise.output", "musical.bands"]


def _ring_machine(**missing):
    """A racked machine converted to its rack's ring, less what `missing` names."""
    board = {"name": "main", "chips": [], "ring_header": {"address": "row", "data": "ring"}}
    if missing.get("header"):
        board["ring_header"] = {}
    nodes = [{"identity": "rack/m/m.front", "hull": "front-panel", "rack": {"origin_m": [0, 0, 0]}},
             {"identity": "rack/m/m.main", "part_role": "circuit-board", "pcb_machine": {"boards": [board]}}]
    if not missing.get("card"):
        nodes.append({"identity": "rack/m/m.stack_card", "stack_card": "m", "pcb_machine": {"boards": []}})
    if not missing.get("ports"):
        nodes += [{"identity": f"rack/m/m.stack_{end}", "part_role": "ibm-data-connector", "stack_port": end}
                  for end in ("in", "out")]
    if not missing.get("cut"):
        nodes.append({"identity": "rack/m/m.case", "stack_cut": "left"})
    return nodes


@pytest.mark.parametrize("missing, issue", [
    (None, None),
    ("card", "Ring: no stack card PCB"),
    ("ports", "Ring: no IBM Data Connectors in its case"),
    ("cut", "Ring: no cover cut for the stack ports"),
    ("header", "Ring: its header has no address and data circuit"),
])
def test_a_racked_machine_is_faulted_for_each_missing_piece_of_its_ring(missing, issue):
    from studio_property import machine_health
    health, = machine_health(_ring_machine(**({missing: True} if missing else {})), {}, {}, [])
    ring = [row["issue"] for row in health["findings"] if row["issue"].startswith("Ring")]
    assert ring == ([issue] if issue else [])

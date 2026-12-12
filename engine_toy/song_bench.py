"""The song bench: the rack's rhythm machines playing the triple oscillator into the A/V sampler's REC IN.

    clock      the master clock, 112 BPM; its CLOCK into the sequencer's, the arpeggiator's and the beat machine's
    seq        the step sequencer, a bass line from C2: PITCH to oscillator 1's COARSE, GATE to gain 1 -> 1
    arp        the arpeggiator, A minor pentatonic from C4: PITCH to oscillator 2's COARSE, GATE to gain 2 -> 2
    beat       the beat machine: TRIG 1 (four on the floor) to gain 3 -> 1, TRIG 2 (the backbeat) to gain 3 -> 2
    osc        the triple oscillator: oscillator 3 a low triangle, the drum's body
    sampler    the A/V sampler recording: MIX 1 into REC IN L, MIX 2 into REC IN R

The CVs reach the oscillator through its CV OVERRIDE ports: a DB-25 breakout on each (cable_factory.db25_breakout),
its tails' BNC plugs in the sources' jacks. A plugged line sets its control at once (servo_chip, crt_tone_source):
COARSE at one volt an octave from C0, a gain over 0 .. 10 V; the knobs turn to follow.

This is the bench's assembly (meshes, placements, cables). It runs as Nodus tables, never in Python; the take is
the sampler's drive's TAKE L and R, written out by the host (hosts/record_bench.cpp).
"""
import numpy as np

from crt_bench import stacked_bench

TEMPO = 112.0
#: the CV OVERRIDE pins each source drives (synth_rack_parts.OSC_CV and MATRIX_CV order, cv_override.PINS)
OSC_TAILS = [(1, "seq", "step-sequencer.pitch_out"), (6, "arp", "arpeggiator.pitch_out")]
MATRIX_TAILS = [(1, "seq", "step-sequencer.gate_out"),          # gain 1 -> 1: the bass into L
                (5, "arp", "arpeggiator.gate_out"),             # gain 2 -> 2: the arpeggio into R
                (7, "beat", "beat-pattern.trig_1_out"),          # gain 3 -> 1: the kick into L
                (8, "beat", "beat-pattern.trig_2_out")]          # gain 3 -> 2: the backbeat into R

PATCHES = [("clock_to_seq", "clock/master-clock.clock_out.centre", "seq/step-sequencer.clock_in.centre", 0.30),
           ("clock_to_arp", "clock/master-clock.clock_1.centre", "arp/arpeggiator.clock_in.centre", 0.30),
           ("clock_to_beat", "clock/master-clock.clock_2.centre", "beat/beat-pattern.clock_in.centre", 0.30),
           ("mix_1_to_rec", "osc/matrix/matrix-cell.output_1.centre", "sampler/stereo-sampler.rec_left_input.centre",
            0.35),
           ("mix_2_to_rec", "osc/matrix/matrix-cell.output_2.centre",
            "sampler/stereo-sampler.rec_right_input.centre", 0.35)]

#: the bass line: sixteen steps of knob travel (the sequencer's scale degrees) and gates
BASS = [0.0, 0.0, 0.47, 0.0, 0.27, 0.0, 0.47, 0.6, 0.0, 0.0, 0.47, 0.0, 0.73, 0.6, 0.47, 0.27]
BASS_GATES = [True, False, True, True, True, False, True, True, True, False, True, True, True, True, True, False]


def bench(cabled=True):
    import beat_parts
    import clock_parts
    import half_width_parts
    import sequencer_parts
    import synth_rack_parts
    import arp_parts
    osc = synth_rack_parts.triple_oscillator(frequencies=(65.4, 261.6, 49.0), rack=False)
    stack = [("osc", osc),
             ("seq", sequencer_parts.step_sequencer(pitches=BASS, gates=BASS_GATES, root=9, scale="aeolian",
                                                    octaves=1, div=16, gate_length=0.6, base_octave=2, rack=False)),
             ("beat", beat_parts.beat_pattern(div=16, rack=False)),
             ("arp", arp_parts.arpeggiator(root=9, scale="pentatonic_minor", pattern="UP-DOWN", octaves=2, div=16,
                                           legato=0.5, base_octave=4, rack=False)),
             ("clock", clock_parts.master_clock(tempo=TEMPO, swing=0.08, rack=False)),
             ("sampler", half_width_parts.stereo_sampler(recording=True))]
    b = stacked_bench(
        "song-bench", "Song bench",
        "The master clock driving the step sequencer, arpeggiator and beat machine; their CVs into the triple "
        "oscillator's CV OVERRIDE ports over DB-25 breakouts; its mixes recorded by the A/V sampler.",
        stack, PATCHES, cabled=cabled, extras=breakouts)
    return b


def _node(doc, identity):
    return next(n for n in doc["nodes"] if n["identity"] == identity)


def _cv_port(doc, name):
    """(mouth, outward axis, identity) of the triple oscillator's CV OVERRIDE port `name`."""
    n = next(n for n in doc["nodes"] if n.get("part_role") == "cv-override-port" and n["identity"].startswith("osc/")
             and n["identity"].endswith(f".{name}"))
    a = np.asarray(n["sheet_axis"], float)
    return np.asarray(n["reference_position"], float) - a * float(n["sheet_half_length_m"]), -a, n["identity"]


def _jack(doc, identity):
    """(mouth, outward axis) of a BNC jack on the bench."""
    n = _node(doc, identity)
    axis = np.asarray(n.get("drum_axis") or (0.0, 0.0, 1.0), float)
    return np.asarray(n["reference_position"], float) + axis * 0.5 * float(n.get("drum_length_m", 0.01)), axis


def breakouts(doc):
    """The two DB-25 breakouts into the oscillator's CV OVERRIDE ports, run down behind the stack."""
    import cable_factory as cf
    from light_table_scene import Placement
    out = []
    for port_name, tails in (("cv_oscillators", OSC_TAILS), ("cv_matrix", MATRIX_TAILS)):
        at, toward, ident = _cv_port(doc, port_name)
        split = at + toward * 0.12 + np.array([0.0, 0.0, -0.05])
        tail_specs = []
        for pin, placement, jack in tails:
            j_at, j_out = _jack(doc, f"{placement}/{jack}")
            tail_specs.append((pin, tuple(j_at), tuple(j_out), f"{placement}/{jack}"))
        name = f"breakout_{port_name}"
        h = cf.db25_breakout(name, tuple(at), tuple(toward), tuple(split), tail_specs, plug_port=ident)
        out.append(Placement(name, h.machine(f"DB-25 breakout, {port_name}"), (0.0, 0.0, 0.0)))
    return out


SONG_BENCH_PARTS = {"song-bench": bench, "song-bench/uncabled": lambda: bench(cabled=False)}

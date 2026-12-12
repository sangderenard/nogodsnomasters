"""The hot lights' laws as boards for Turing's law-to-Nodus-row compiler.

    python hot_light_boards.py <out dir>      (both rows, through build_law_nodus_row.build)

The SymPy here is source: what runs is the compiled Nodus CPU law row
(nodus.cpu-law-row.v1), a dimmer pack's four channels one batch of four,
a fresnel's filament and beam one row of one.
"""
import dimmer_law
import tungsten_head_law


class _Board:
    def __init__(self, key, laws, state, signal_input, parameters):
        self.key, self._laws = key, laws
        self.state, self.signal_input, self.parameters = state, signal_input, parameters

    def law(self):
        return [eq for stage in self._laws().values() for eq in stage]


def _channel_params():
    p = dimmer_law.params(1)
    return {k: v for k, v in p.items() if k not in ("ch_1_level", "ch_1_load_ohm",
                                                      "ch_1_breaker_heat", "ch_1_tripped")}


DIMMER = _Board("dimmer_channel", lambda: dimmer_law.stage_laws(1),
                state={"ch_1_breaker_heat": "ch_1_breaker_heat_next", "ch_1_tripped": "ch_1_tripped_next"},
                signal_input=["ch_1_level", "ch_1_load_ohm"],
                parameters={**_channel_params(), "ch_1_breaker_heat": 0.0, "ch_1_tripped": 0.0})

TUNGSTEN_HEAD = _Board("tungsten_head",
                       lambda: {k: v for k, v in tungsten_head_law.stage_laws().items() if k != "lamp_port"},
                       state={"filament_temperature_k": "filament_temperature_k_next"},
                       signal_input=["lamp_voltage_v"],
                       parameters={k: v for k, v in tungsten_head_law.PARAMS.items()
                                   if k != "lamp_voltage_v"})


def build_rows(out_dir):
    """Compile both boards to Nodus CPU law rows in `out_dir`/<key>."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Turing" / "tools"))
    from build_law_nodus_row import build
    receipts = {}
    for board, batch in ((TUNGSTEN_HEAD, 1), (DIMMER, CHANNELS)):
        receipts[board.key] = build(board.key, board.law(), dict(board.state), tuple(board.signal_input),
                                    dict(board.parameters), Path(out_dir) / board.key, batch)
    return receipts


CHANNELS = dimmer_law.CHANNELS

if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(build_rows(sys.argv[1]), indent=1, default=str))

"""The hot lights' laws as boards for Turing's law-to-Nodus-row compiler.

    python Turing/tools/build_law_nodus_row.py --board hot_light_boards.py:DIMMER --batch 4 --output <dir>
    python Turing/tools/build_law_nodus_row.py --board hot_light_boards.py:TUNGSTEN_HEAD --output <dir>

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

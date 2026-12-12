"""The lfo module's law (modular_laws: its docstring says what it does)."""
import modular_laws

STAGES = modular_laws.STAGES["lfo"]
PARAMS = modular_laws.PARAMS["lfo"]
PREVIOUS = modular_laws.PREVIOUS.get("lfo", {})


def stage_laws():
    return modular_laws.stage_laws("lfo")

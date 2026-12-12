"""The quantizer module's law (modular_laws: its docstring says what it does)."""
import modular_laws

STAGES = modular_laws.STAGES["quantizer"]
PARAMS = modular_laws.PARAMS["quantizer"]
PREVIOUS = modular_laws.PREVIOUS.get("quantizer", {})


def stage_laws():
    return modular_laws.stage_laws("quantizer")

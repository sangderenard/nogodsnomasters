"""The panner module's law (modular_laws: its docstring says what it does)."""
import modular_laws

STAGES = modular_laws.STAGES["panner"]
PARAMS = modular_laws.PARAMS["panner"]
PREVIOUS = modular_laws.PREVIOUS.get("panner", {})


def stage_laws():
    return modular_laws.stage_laws("panner")

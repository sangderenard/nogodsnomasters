"""The synth bench's automation link: a DE-9 cable from the automator's AUTOMATION OUT to the oscillator's port."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import synth_bench  # noqa: E402


def test_the_automator_is_cabled_to_the_oscillator_by_a_de9():
    doc = synth_bench.bench().build_graph()
    link = [n for n in doc["nodes"] if n["identity"].startswith("automation_link")]
    plugs = [n for n in link if n.get("connector") == "DE-9"]
    assert len(plugs) == 2
    for placement, plug in zip(("automator", "osc"), sorted(plugs, key=lambda n: n["identity"])):
        mouth, out, panel_gender = synth_bench._dsub_mouth(doc, placement)
        assert plug["connector_gender"] != panel_gender                 # it mates with the panel's
        # its mating face on the panel connector's mouth
        a = np.asarray(plug["sheet_axis"], float)
        face = np.asarray(plug["reference_position"], float) - a * float(plug["sheet_half_length_m"])
        assert np.linalg.norm(face - mouth) < 1e-6
    schema = next(n["harness_schema"] for n in link if n.get("harness_schema"))["cables"][0]
    assert [e["kind"] for e in schema["ends"]] == ["de9-plug", "de9-plug"] and 0.1 < schema["length_m"] < 1.0
    assert not [n for n in synth_bench.bench(cabled=False).build_graph()["nodes"]
                if n["identity"].startswith("automation_link")]

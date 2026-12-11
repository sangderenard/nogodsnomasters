"""The rack-mount catalogue: every machine the studio rack hangs is in it,
read from the machine itself, and searchable."""
import crt_bench
import rack_catalogue as rc


def test_every_racked_machine_is_catalogued_as_the_rack_hangs_it():
    entries = {e["identity"]: e for e in rc.catalogue()}
    for row in crt_bench._rack_rows():
        for _name, machine in row:
            entry = entries[machine.build_graph()["identity"]]
            assert entry["units"] == crt_bench.machine_front_units(machine)
            assert entry["width"] == ("half" if len(row) == 2 else "full")


def test_entries_are_read_from_the_machine():
    tone = next(e for e in rc.catalogue() if e["key"] == "tone-generator")
    assert tone["label"] == "Tone generator" and tone["units"] == 2
    assert {"WAVE", "COARSE"} <= {c["label"] for c in tone["controls"]}
    assert {"crt_tone_source", "mains_inlet_law"} == set(tone["laws"])
    assert any(s["connector"] == "IEC-60320-C14" and s["face"] == "back" for s in tone["sockets"])
    assert any(s["connector"] == "BNC" and s["flow"] == "in" and s["face"] == "front" for s in tone["sockets"])


def test_search():
    assert [e["key"] for e in rc.search("floppy")] == ["av-sampler"]
    assert {e["key"] for e in rc.search(width="half")} == {"ab-switch", "av-sampler"}
    assert "lab-oscilloscope" in [e["key"] for e in rc.search(units=6)]
    assert all(any("BNC" in s["connector"] for s in e["sockets"]) for e in rc.search(connector="bnc"))
    assert rc.search("no such machine anywhere") == []

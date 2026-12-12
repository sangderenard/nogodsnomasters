"""The LiFePO4 packs are drawn wired as declared (series groups of parallel cells, each group turned from the last),
and every pack's DC breaker protects the SB50 connectors behind it."""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import battery_pack as bp  # noqa: E402
import ups_parts as up  # noqa: E402

SB50_A = 50.0


def _cells(machine):
    return [n["battery"] for n in machine.build_graph()["nodes"] if n.get("part_role") == "battery"
            and "group" in n.get("battery", {})]


def test_lfp_packs_are_drawn_as_their_series_and_parallel():
    for machine, pack in ((bp.battery_pack("pack-51-lfp"), bp.PACKS["pack-51-lfp"]["pack"]),
                          (up.ups("ups-1000-lfp"), up.MODELS["ups-1000-lfp"]["pack"])):
        cells = _cells(machine)
        groups = Counter(c["group"] for c in cells)
        assert len(groups) == pack["series"] and set(groups.values()) == {pack["parallel"]}
        ends = {c["group"]: c["positive_end"] for c in cells}
        assert all(ends[g] == -ends[g + 1] for g in range(pack["series"] - 1))


def test_every_pack_breaker_protects_its_connectors():
    for name, spec in bp.PACKS.items():
        assert spec["breaker"] <= SB50_A, name

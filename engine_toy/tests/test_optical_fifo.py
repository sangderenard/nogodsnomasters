"""Optical markings follow the FIFO contract and never use the power neutral band."""
import cable_factory


def test_duplex_fiber_snapshot_cuffs():
    for latest in (True, False):
        fifo = cable_factory.optical_fifo(latest=latest)
        assert fifo == ({"slots": 1, "keep": 1} if latest else {"slots": 4, "keep": 0})
        for side, axis in (("tx", (0, 0, 1)), ("rx", (0, 0, -1))):
            parts = cable_factory.optical_plug(side, (0, 0, 0), axis, (0, 1, 0), fifo)
            bands = {p.identity: p.material for p in parts if p.identity.endswith(".fifo_band")}
            assert bands == ({side + suffix + ".fifo_band": "cable-band-violet"
                              for suffix in ("", ".b")} if latest else {})
            assert all(p.material != "cable-band-white" for p in parts)

"""The connector classes: every declared connector draws, mating is by
family, gender and layout, leads are composed from mating parts, and the
parametric D-sub and optical parts keep their standard dimensions."""
import numpy as np
import pytest

import connector_bin as cbin
import connectors as C


def test_every_family_has_a_plug_and_a_socket_and_every_spec_draws():
    for fam in C.families():
        genders = {s.gender for s in C.REGISTRY if s.family == fam}
        assert genders == {"male", "female"}, fam
    for s in C.REGISTRY:
        assert s.mount in C.MOUNTS
        assert s.parts("t.x", (0, 0, 0), (0, 0, 1), (0, 1, 0)), s.key


def test_mating_is_family_gender_and_layout():
    bm, bf = C.find("BNC", "male", "cable"), C.find("BNC", "female", "panel")
    assert C.mates(bm, bf) and not C.mates(bm, bm)
    assert not C.mates(bm, C.find("RCA", "female", "panel"))
    de9m, db25f = C.find("D-sub", "male", "cable", "DE-9"), C.find("D-sub", "female", "panel", "DB-25")
    assert not C.mates(de9m, db25f)
    assert C.mates(de9m, C.find("D-sub", "female", "inline", "DE-9"))
    # a TS plug still goes in a TRS jack
    assert C.mates(C.find("phone-1/4", "male", "cable", "TS"), C.find("phone-1/4", "female", "panel", "TRS"))


def test_leads_are_made_of_mating_ends():
    ext = C.extension("BNC")
    assert [e.mount for e in ext["ends"]] == ["cable", "inline"]
    y = C.y_lead("RCA")
    assert [e.gender for e in y["ends"]] == ["male", "female", "female"]
    assert all(C.mates(y["ends"][0], e) for e in y["ends"][1:])


def test_dsub_contact_counts_and_pitches_are_standard():
    names = {cbin.dsub_name(s, d) for s in cbin.DSUB_SHELLS for d in ("standard", "high")}
    assert {"DE-9", "DA-15", "DB-25", "DC-37", "DD-50", "DE-15 HD", "DD-78 HD"} <= names
    pts = cbin.dsub_contacts("E")
    assert len(pts) == 9 and pts[0][0] == 1
    xs = sorted(x for _k, x, y in pts if y > 0)
    assert np.allclose(np.diff(xs), 0.00277)
    parts = cbin.dsub("t", (0, 0, 0), (0, 0, -1), (0, 1, 0), shell="E", gender="male", mount="panel")
    assert sum(".pin_" in p.identity for p in parts) == 9
    with pytest.raises(ValueError):
        cbin.dsub("t", (0, 0, 0), (0, 0, 1), (0, 1, 0), shell="Z")


def test_toslink_lens_is_lit_or_dark_and_fibre_is_coloured_by_kind():
    lit = {p.identity: p.material for p in cbin.toslink_jack("j", (0, 0, 0), (0, 0, 1), (0, 1, 0), lit=True)}
    dark = {p.identity: p.material for p in cbin.toslink_jack("j", (0, 0, 0), (0, 0, 1), (0, 1, 0), lit=False)}
    assert lit["j.lens"] == "led-lens-red" and dark["j.lens"] == "led-lens-red-off"
    lc = cbin.lc_plug("p", (0, 0, 0), (1, 0, 0), (0, 1, 0), fibre="om3")
    assert lc[0].material == "fibre-aqua"
    assert C.find("LC", "female", "panel").medium == "optical"

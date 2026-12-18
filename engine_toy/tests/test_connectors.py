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
        # an adapter or a cable's choke is a family of its own, one part; a hermaphroditic family is its own mate
        assert genders == {"male", "female"} or genders <= {"adapter", "clamp"} or genders == {"hermaphroditic"}, fam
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
    # any two IBM Data Connectors mate, and with nothing else
    ibm_c, ibm_p = C.find("IBM-DC", "hermaphroditic", "cable"), C.find("IBM-DC", "hermaphroditic", "panel")
    assert C.mates(ibm_c, ibm_p) and C.mates(ibm_c, ibm_c) and not C.mates(ibm_c, bf)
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


def test_every_connector_has_a_simple_version_lighter_than_its_full_one():
    for s in C.REGISTRY:
        full = s.parts("t.x", (0, 0, 0), (0, 0, 1), (0, 1, 0))
        simple = s.parts("t.x", (0, 0, 0), (0, 0, 1), (0, 1, 0), detail="simple")
        assert simple and len(simple) <= len(full), s.key
        assert simple[0].identity == full[0].identity          # the head that carries its ports stays
    with pytest.raises(ValueError):
        C.find("BNC", "male", "cable").parts("t", (0, 0, 0), (0, 0, 1), detail="medium")


def test_a_simple_jack_keeps_its_mouth():
    prof = C._envelope([[0.0, 0.0034], [0.0, 0.0042], [0.0080, 0.0042], [0.0085, 0.0038], [0.0085, 0.0034]])
    assert any(abs(z - 0.0085) < 1e-9 and abs(r - 0.0034) < 1e-9 for z, r in prof)


def test_every_bnc_female_shares_the_panel_jacks_front():
    import lab_instrument as lab
    for mount in ("panel", "inline", "pcb"):
        head = C.find("BNC", "female", mount).parts("t.j", (0, 0, 0), (0, 0, 1), (0, 1, 0))[0]
        assert max(r for _z, r in head.attributes["lathe_profile_m"]) == lab.BNC_SLEEVE_R


def test_the_catalogue_shows_every_declared_connector():
    m = C.catalogue("full")
    heads = [p for p in m.parts if p.identity.count(".") == 1 and "_plate" not in p.identity
             and not p.identity.endswith(".tray")]
    assert len(heads) == len(C.REGISTRY)

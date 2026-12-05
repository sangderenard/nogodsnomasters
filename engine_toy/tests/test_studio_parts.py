"""The Studio's optics station places exactly engine_toy's light-table machines."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import light_table_parts as ltp  # noqa: E402
import studio_materials  # noqa: E402
import studio_parts  # noqa: E402


@pytest.fixture(scope="module")
def catalog():
    return studio_parts.studio_part_catalog()


def test_catalog_lists_every_part_and_variant(catalog):
    keys = [p["key"] for p in catalog["parts"]]
    assert catalog["schema"] == studio_parts.SCHEMA and catalog["unit"] == "m"
    assert keys == [*ltp.LIGHT_TABLE_PARTS, *studio_parts.VARIANTS]


def test_every_triangle_belongs_to_a_bridged_body(catalog):
    for part in catalog["parts"]:
        t = part["triangles"]
        n = len(t["body"])
        assert len(t["vertices_m"]) == len(t["normals"]) == 9 * n, part["key"]
        drawn = set(t["body"])
        assert drawn <= set(range(len(part["bodies"]))), part["key"]
        for i, body in enumerate(part["bodies"]):
            if i in drawn:
                # the Studio draws it in the catalogue record the bridge declares
                assert body["studio_material"] == studio_materials.entry(body["material"])["studio"]
                assert body["studio_material"] is not None, (part["key"], body["identity"])
        if n == 0:
            # a bare optic: only its declared prescription
            assert all(b.get("drawn_by") == "studio-optic" for b in part["bodies"]), part["key"]


def test_lasers_carry_their_profile_on_a_drawn_emitting_body(catalog):
    by_key = {p["key"]: p for p in catalog["parts"]}
    for profile in ("laser_633nm_HeNe", "laser_532nm_green", "laser_405nm_violet"):
        part = by_key[f"laser-module/{profile}"]
        (index, body), = [(i, b) for i, b in enumerate(part["bodies"]) if "emitter" in b]
        assert body["emitter"]["profile"] == profile and body["emitter"]["coherent"]
        assert index in part["triangles"]["body"]


def test_every_part_stands_on_one_ground_anchor_and_mounts_by_one_port(catalog):
    for part in catalog["parts"]:
        roles = [p["port_role"] for p in part["ports"]]
        assert roles.count("ground-anchor") >= 1, part["key"]
        # the station lands a part on its support's single mount port
        assert roles.count("fixture-mount") + roles.count("deck") <= 1, part["key"]

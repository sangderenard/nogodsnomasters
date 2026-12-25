"""The lot's ground by depth: the strata the ground machine's cells are made of."""
import pytest

from house_terrain import GROUND_STRATA, TOPSOIL_DEPTH_M, ground_materials, ground_strata


def test_the_lot_is_topsoil_over_stone():
    assert ground_materials() == ("topsoil", "stone")
    assert ground_strata() == ((0., 0, 0, 0.), (TOPSOIL_DEPTH_M, 1, 1, 0.))


def test_a_vein_is_a_material_of_its_own_with_a_share():
    strata = (*GROUND_STRATA, {"material": "stone", "depth_m": 6., "vein": "ore", "vein_fraction": .04})
    assert ground_materials(strata) == ("topsoil", "stone", "ore")
    assert ground_strata(strata)[-1] == (6., 1, 2, .04)


def test_strata_go_down_from_the_grade():
    with pytest.raises(ValueError):
        ground_strata(({"material": "stone", "depth_m": .5},))
    with pytest.raises(ValueError):
        ground_strata((*GROUND_STRATA, {"material": "clay", "depth_m": .3}))
    with pytest.raises(ValueError):
        ground_strata(({"material": "stone", "depth_m": 0., "vein": "ore"},))

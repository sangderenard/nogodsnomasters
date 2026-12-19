"""The woodshop's lumber recipes (woodshop_stock.py): its stock constants are woodshop.py's, and a cut list packs."""
import re
from pathlib import Path

import manufacture
import woodshop_stock as ws

SOURCE = (Path(__file__).resolve().parents[1] / "woodshop.py").read_text(encoding="utf-8")


def test_constants_are_the_woodshops_own():
    assert "NOMINAL_STUD_LENGTH_M = 8.0 * FOOT_M" in SOURCE and "FOOT_M = 0.3048" in SOURCE and "INCH_M = 0.0254" in SOURCE
    assert re.search(r'"feed_per_stroke_m": %s,' % re.escape("0.00030"), SOURCE)
    assert re.search(r'"stroke_frequency_hz": %s,' % re.escape("1.2"), SOURCE)
    assert "thickness_m=0.0009," in SOURCE
    assert "STUD_THICKNESS_M = 1.5 * INCH_M" in SOURCE and abs(ws.SECTIONS["2x4"][0] - 1.5 * ws.INCH_M) < 1e-3


def test_boards_pack_with_a_kerf():
    assert ws.boards_needed([]) == 0
    assert ws.boards_needed([ws.BOARD_LENGTH_M]) == 1
    assert ws.boards_needed([ws.BOARD_LENGTH_M / 2, ws.BOARD_LENGTH_M / 2]) == 2      # the kerf leaves no room for the second
    assert ws.boards_needed([1.2, 1.2]) == 1


def test_every_woodshop_product_has_a_recipe_and_its_lanes_are_stocked():
    manufacture.load_products()
    keys = {p.key for p in manufacture.PRODUCTS.values() if p.made_by == manufacture.FABRICATOR["woodshop"]}
    recipes = manufacture.RECIPES["woodshop"]
    assert keys == set(recipes)
    stock = manufacture.STOCK["woodshop"]
    for key, recipe in recipes.items():
        assert recipe["seconds"] >= 0.0
        for lane, count in recipe["requires"]:
            assert stock[lane] >= count > 0, (key, lane)

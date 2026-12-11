"""A bench page's views are cut from one photograph per side: the whole
picture, and each frame the machine declares (a rack's cabinet, its interior
scrolled), with the regions each holds, moved into its pixels."""
from PIL import Image

import build_bench_page
import crt_bench


def test_views_are_cut_from_one_photograph():
    image = Image.new("RGB", (4000, 3000))
    regions = [{"id": "view/cabinet", "role": "view", "name": "cabinet", "scroll": False,
                "box_px": [1000, 100, 3000, 2900]},
               {"id": "view/interior", "role": "view", "name": "interior", "scroll": True,
                "box_px": [1500, 200, 2500, 2800]},
               {"id": "knob", "role": "control", "box_px": [1900, 1000, 2000, 1100]},
               {"id": "speaker", "role": "driver", "box_px": [100, 2000, 600, 2800]}]
    views = {name: (img, held, scroll) for name, img, held, scroll in build_bench_page.cut_views("front", image, regions)}
    assert list(views) == ["front", "front cabinet", "front interior"]
    wide, held, scroll = views["front"]
    assert wide.size == (build_bench_page.VIEW_WIDTH, 1200) and not scroll
    assert {r["id"] for r in held} == {"knob", "speaker"}
    assert next(r for r in held if r["id"] == "knob")["box_px"] == [760.0, 400.0, 800.0, 440.0]
    interior, held, scroll = views["front interior"]
    assert scroll and interior.size[0] < interior.size[1]          # kept at the photograph's pixels
    assert [r["id"] for r in held] == ["knob"]                      # the speaker is outside it
    x0 = 1500 - round(0.02 * 2600)
    assert held[0]["box_px"][0] == 1900 - x0


def test_the_cabinet_bench_declares_its_cabinet_and_interior():
    graph = crt_bench.cabinet_bench(cabled=False).build_graph()
    views = {v["name"]: v for v in graph["views"]}
    assert set(views) == {"cabinet", "interior"} and views["interior"]["scroll"]
    (clo, chi), (ilo, ihi) = views["cabinet"]["box_m"], views["interior"]["box_m"]
    assert all(c <= i for c, i in zip(clo, ilo)) and all(i <= c for i, c in zip(ihi, chi))

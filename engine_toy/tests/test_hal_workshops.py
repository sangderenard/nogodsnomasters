from collections import Counter
import hal_panel
from house_electrical import distribution
import learning_rack
import yard_workshops


def test_carriers_share_a_single_edge_and_api():
    adapter=hal_panel.chip_carrier()
    full=learning_rack.carrier().chips()["carrier"]
    assert set(adapter.chips())=={"nn"}
    chip=adapter.chips()["nn"]
    assert chip.settings["edge"]==full.settings["edge"]
    assert tuple(hal_panel.PINOUT.values())[:20]==full.settings["edge"]
    assert set(hal_panel.PINOUT)==set(range(1,26))
    assert list(chip.pins)==[pin for pin in full.pins if pin.name in {x.name for x in chip.pins}]


def test_panel_is_open_and_each_led_has_three_driven_pins():
    panel=hal_panel.panel()
    attrs=[part.attributes for part in panel.parts]
    assert sum(bool(a.get("caseless")) for a in attrs)==1
    assert not any(a.get("hull") in ("wrapper","back-panel") for a in attrs)
    assert sum("exposed_chip_socket" in a for a in attrs)==1
    assert Counter(a["edge_signal"] for a in attrs if "edge_signal" in a)==Counter(learning_rack.CARRIER_EDGE)
    design=hal_panel.panel_board(panel.attributes["rest_manifest"])
    for key in (*hal_panel.SOURCES,"clear"):
        lamp=design.chips()["led_"+key]
        assert "".join(pin.name for pin in lamp.pins)==lamp.settings["mode"]
    assert len(design.boards[0].traces)==19


def test_detached_buildings_have_real_hinges_and_dedicated_feeds():
    for key in ("woodshop","barn"):
        shell,clear=yard_workshops.outbuilding(key,5.,4.)
        assert clear>1
        nodes=shell.build_graph()["nodes"]
        assert any(n.get("joint",{}).get("action")=="open" for n in nodes)
        assert any(n.get("garden_zone")==key for n in nodes)
        if key=="woodshop":
            assert {n["shop_action"] for n in nodes if "shop_action" in n}=={"frame","clamp","glue","bake"}
    circuits=distribution(["woodshop","barn"])
    assert {(r["id"],r["panel"],r["amps"]) for r in circuits if r["room"] in ("barn","woodshop")}=={
        ("barn-receptacles","barn-panel",15),("woodshop-receptacles","woodshop-panel",15)}


def test_raw_pine_is_pickable_in_complete_bundles():
    from construction_sheet import stock_inventory

    shell,_=yard_workshops.outbuilding("woodshop",5.,4.)
    nodes={n["identity"]:n for n in shell.build_graph()["nodes"]}
    stock=stock_inventory(nodes)
    assert len(stock)==8
    lengths=set()
    for bundle in stock:
        assert bundle["construction_material"]=="raw-pine"
        assert bundle["construction_quantity"]==len(bundle["members"])==3
        for key in bundle["members"]:
            assert key not in lengths and nodes[key]["part_role"]=="raw-lumber"
            assert abs(nodes[key]["body_half_extent_m"][2]-1.2)<1.e-8
            lengths.add(key)

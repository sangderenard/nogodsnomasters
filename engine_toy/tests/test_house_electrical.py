import ctypes
from importlib.util import find_spec

import pytest

from house_electrical import compile_service, distribution, panel_feeders, rack_connections


def test_each_room_has_its_own_breaker_but_supply_selection_is_per_panel():
    rooms = ["master_bedroom", "photo_studio", "generator", "clinical_lab", "cellar"]
    branches = distribution(rooms)
    assert {row["room"] for row in branches if row["card"]} == {*rooms, "exterior"}
    assert len({row["card"] for row in branches if row["card"]}) == len(rooms)+1
    by_room = {row["room"]: row for row in branches if row["room"]}
    assert by_room["master_bedroom"]["panel"] == by_room["photo_studio"]["panel"] == "studio-panel"
    assert by_room["clinical_lab"]["panel"] == "clinical-panel"
    assert by_room["generator"]["panel"] == by_room["cellar"]["panel"] == "house-branch-panel"
    assert next(b for b in branches if b["id"]=="studio-lighting")["panel"]=="studio-panel"
    assert all("feed" not in b for b in branches)
    yard = distribution(rooms+["barn","woodshop"])
    feeders = panel_feeders(yard)
    # one supply per panel in use; outbuildings take theirs from their own transformer
    assert sorted(f["panel"] for f in feeders) == sorted({b["panel"] for b in yard} - {"clinical-panel"})
    assert all(f["feed"] in ("transfer","utility","service") for f in feeders)
    assert {f["panel"] for f in feeders if f["feed"]=="service"} == {"barn-panel","woodshop-panel"}


def test_meter_board_routes_all_pins():
    from board_from_pcb import lay_out
    from gaussian_current import detector
    board=detector()
    job=lay_out(board,"sensor")
    assert not job.unrouted
    assert {c.pin for c in board.connectors}=={"pickup."+p.name for p in board.chips()["pickup"].pins}


def test_wet_feeder_rating_and_copper_loop():
    from underground_feeder import underground_run
    route=[(0.,1.,0.),(0.,-1.,0.),(5.,-1.,0.),(5.,1.,0.)]
    parts, spec = underground_run("test",route,175.)
    assert spec["ampacity_a"] == 175 and spec["wet_location"] and spec["gauge"]=="2/0"
    assert spec["insulation"] == "THWN-2" and spec["conduit"] == parts[0].identity
    assert {c["service_role"] for c in spec["conductors"]}=={"line","neutral","protective-earth"}
    assert all(c["resistance_ohm"]>0 for c in spec["conductors"])
    with pytest.raises(ValueError,match="ampacity"):
        underground_run("test",route,176.)


def test_equipment_synth_cords_reach_all_inlets_across_two_strips():
    from light_table_scene import Placement, compose
    from synth_rack_parts import synth_rack

    graph = compose([Placement("synth_rack",synth_rack(cabled=True,remote_wall=True),(0.,0.,0.))])
    for node in graph["nodes"]:
        node["room_id"] = "equipment"
    strips = rack_connections(graph)
    inlets = {node["identity"].rsplit("/",1)[0] for node in graph["nodes"]
              if (node.get("law") or {}).get("module")=="mains_inlet_law"}
    owners = [outlet["owner"] for strip in strips for outlet in strip["outlets"]]
    assert len(strips)==2 and {strip["branch"] for strip in strips}=={"equipment-receptacles"}
    assert set(owners)==inlets and len(owners)==len(inlets)==11


@pytest.mark.skipif(find_spec("ziglang") is None, reason="the standalone kernel compiler needs Zig")
def test_native_feeder_and_room_card_keep_supply_and_breaker_limits(tmp_path):
    kernels = compile_service(tmp_path)

    def call(role, **values):
        spec = kernels[role]
        entry = getattr(ctypes.CDLL(str(tmp_path/spec["library"])), spec["entry"])
        entry.argtypes = (ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double))
        entry.restype = None
        inputs = (ctypes.c_double*len(spec["inputs"]))(
            *(values.get(key, default) for key,default in spec["inputs"].items())
        )
        outputs = (ctypes.c_double*len(spec["outputs"]))()
        entry(inputs,outputs)
        return dict(zip(spec["outputs"],outputs))

    def measure(**options):
        return call("gaussian-current-detector",sense_v=120.,active_a=3.,quadrature_a=4.,**options)
    sample=measure(line_a=1.,return_a=.996)
    assert sample["detected_a"]==5. and sample["detected_w"]==360.
    assert sample["inductive_var"]==480. and sample["resistive_ohm"]==40.
    assert sample["ground_trip"]==0.
    assert measure(line_a=1.,return_a=.994)["ground_trip"]==1.
    assert measure(offset_sigma=1.)["detected_a"]==pytest.approx(3.03265329856)
    assert measure(offset_sigma=-1.)==measure(offset_sigma=1.)
    def account(**changes):
        inputs=dict(mains_v=120.,source=0.,source_w=300.,actual_utility_branch_w=200.,
                    pv_available_a=40.,pv_charge_a=10.,bank_ocv=50.,inverter_eff=.9,
                    contract_active=1.,contract_rate=.10,contract_limit_a=200.,dt=3600.)
        return call("meter",**dict(inputs,**changes))
    assert account()["export_kwh_next"]==pytest.approx(.85)
    assert account()["credit_next"]==pytest.approx(.085)
    assert account()["utility_w"]==0.
    assert account(contract_active=0.)["utility_w"]==500.
    assert account(contract_active=0.)["export_w"]==0.
    assert account(pv_charge_a=40.)["export_w"]==0.
    assert account(mains_v=0.)["export_w"]==0.
    assert account(source=1.)["export_w"]==0.
    assert account(merchant_generator_w=1000.)["export_w"]==pytest.approx(1850.)
    assert account(contract_limit_a=5.)["export_w"]==600.
    normal = call("feeder", source_next=0., utility_load_w=600.,load_w=1200.)
    assert 110. < normal["mains_v"] < 120.
    for source, rating in ((1.,5500.),(2.,3000.)):
        valid = call("feeder",source_next=source,utility_v=0.,utility_load_w=600.,load_w=rating)
        assert valid["mains_v"] == 0.
        assert valid["selected_source"] == source
        assert call("feeder",source_next=source,utility_v=0.,load_w=rating+1)["selected_source"] == 3.
    assert call("room",room_v=90.,room_meter_w=1200.,room_limit_a=15.)["room_amps"] == pytest.approx(7.5)
    assert call("room",room_v=90.,room_card=1.,room_card_w=1200.,room_limit_a=15.)["room_amps"] == 0.
    assert call("room",room_v=118.,room_card=1.,room_card_w=2000.,room_limit_a=15.)["room_trip"] == 1.
    only_bypass = call("meter", source=2., source_w=1500.,actual_utility_branch_w=240.,dt=15.)
    assert only_bypass["utility_kwh_next"] == pytest.approx(.001)

    transformer = dict(primary_v=120.,secondary_nominal_v=12.,secondary_limit_a=2.,
                       efficiency=.86,analog_amps=.12)
    idle = call("transformer",**transformer)
    working = call("transformer",**transformer,work_fraction=.5,field_bytes=33_554_432)
    detailed = call("transformer",**transformer,work_fraction=.5,field_bytes=33_554_432,winding_card=1.)
    assert 11. < idle["secondary_v"] < 12.
    assert working["secondary_a"] > idle["secondary_a"]
    assert working["secondary_load_ohm"] < idle["secondary_load_ohm"]
    assert detailed["secondary_v"] < working["secondary_v"]
    assert detailed["primary_w"] >= detailed["secondary_v"]*detailed["secondary_a"]
    overloaded = call("transformer",**(transformer | {"analog_amps":4.}))
    assert overloaded["secondary_a"] <= 2.
    assert overloaded["secondary_v"] < 8.
    off = call("transformer",**(transformer | {"primary_v":0.}))
    assert off["secondary_v"] == off["secondary_a"] == off["primary_w"] == 0.

"""Room grids, physical ports, and independent chamber inventory."""
import numpy as np
import pytest

from aquarium_parts import AquariumSection, AquariumStack, aquarium_section
from blueprint_rooms import CAPACITY, room_plans, underground
from excavation_water import PORT_INPUTS, permeable_port
from house_garden import _street_front
from light_table_parts import _machine


def test_chunks_keep_old_voxel_positions_and_assembly_materials():
    center=np.array([43.18,2.743,.95])
    region=underground(center)
    leaves=region["quadrants"]
    occupied=[(x,y,z) for q in leaves for x in range(q["x"],q["x"]+q["size"])
              for z in range(q["z"],q["z"]+q["size"]) for y in range(region["dimensions"][1])]
    assert len(occupied)==len(set(occupied))==CAPACITY
    assert len({q["key"] for q in leaves})==16
    for old in ((0,0,0),(7,7,7),(1,3,5)):
        old_at=center+.6*(np.asarray(old)+.5-[4,8,4])
        new=np.asarray(old)+[6,4,8]
        assert tuple(new) in occupied
        assert region["origin"]+.6*(new+.5)==pytest.approx(old_at)
    grotto,lab=room_plans(region)
    assert lab["high"][1]<grotto["low"][1]
    for room in (grotto,lab):
        assert [j["count"] for j in room["jobs"]]==[18,3,3]
        for piece in room["boxes"]:
            assert np.all(np.array(piece["center"])-piece["half"]>=np.array(room["low"])-1e-8)
            assert np.all(np.array(piece["center"])+piece["half"]<=np.array(room["high"])+1e-8)


def test_two_hinged_ports_and_grate_open_area():
    spec=AquariumSection(radius_m=1.52)
    stack=AquariumStack()
    graph=aquarium_section(spec,stack=stack).build_graph()
    nodes=graph["nodes"]
    assert {n["port_member"] for n in nodes if n.get("port_window")}=={"top","bottom"}
    assert all(n["water_permeability"]==0. for n in nodes if n.get("port_lid"))
    assert {n["aquarium_motion"] for n in nodes if "aquarium_motion" in n}=={"plunger","column","lock"}
    assert len([n for n in nodes if n.get("part_role")=="tank-glass"])==stack.storeys
    assert stack.grate==pytest.approx(.64)
    assert stack.radius>spec.radius_m
    assert stack.stroke<stack.pitch*stack.storeys


def test_aperture_and_backing_are_separate_water_restrictions():
    law=permeable_port()
    def flow(opened,seal,grate,room=1.e4):
        values=dict(zip(PORT_INPUTS,[1.e4,room,1.,1.,.1,opened,seal,grate],strict=True))
        return [float(eq.rhs.subs({s:values[s.name] for s in eq.rhs.free_symbols})) for eq in law]
    assert flow(0,0,1)==[0.,0.]
    free=flow(1,0,1)
    assert free[1]==1.
    assert flow(1,.3,.64)==pytest.approx([free[0]*.64,1.])
    assert flow(.5,.2,1)==pytest.approx([free[0]*.6,.6])
    assert flow(1,0,1,room=2)==[2.,1.]


def test_street_gates_are_independent_moving_assemblies():
    garden=_machine("street","Street","Gate connections")
    gates=_street_front(garden,0,30,15,6,24,3.2)
    assert {g["id"] for g in gates}=={"mail_entry","vehicle_entry"}
    assert all(g["to_zone"]=="street_verge" for g in gates)
    parts=garden.parts
    assert len([p for p in parts if p.part_role=="welded-gate-tube"])==3
    assert all(p.attributes["gate_leaf"]=="garden.vehicle_entry.leaf" for p in parts if p.part_role=="welded-gate-tube")
    assert any(p.attributes.get("gate_leaf")=="garden.mail_entry.leaf" for p in parts if p.part_role=="picket")

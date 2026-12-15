"""Wet-rated stranded copper feeder sets in hollow PVC for the house model."""
import math
import numpy as np

import connector_bin as cbin
from electrical_distribution import BuildingCable, ElectricalService
from light_table_parts import _port
from pvc_parts import pipe_route


# 2/0 THWN-2 copper, Southwire SPEC 10000, nominal diameters in metres.
FEEDER_AWG = -1
INSULATED_OD = .0133
STRANDED_OD = .0103
SERVICE = ElectricalService("house-ac", "single-phase", 120., 60.)
COLOURS = {"line":"cable-band-black","neutral":"cable-band-white","protective-earth":"cable-band-green"}


def underground_run(identity, waypoints, rating_a):
    """Route all three insulated conductors on the same bends as their raceway."""
    bore=.046
    pipes,path=pipe_route(identity+".conduit",waypoints,bore_m=bore,wall_m=.003,
                          bend_radius_m=.16,finish="power",circuit=identity)
    run=pipes[0].attributes["pipe_run"]
    cable=BuildingCable(identity,SERVICE,FEEDER_AWG,run["length_m"],solid_copper=False,
                        in_conduit=True,termination_rating_c=75)
    if not 0 < rating_a <= cable.ampacity_a:
        raise ValueError(f"{identity}: panel exceeds installed feeder ampacity")
    spec=cable.graph_attributes()
    spec.update(insulation="THWN-2",wet_location=True,gauge="2/0",ampacity_a=cable.ampacity_a,
                conduit=pipes[0].identity,underground=True,insulated_od_m=INSULATED_OD)
    run.update(contains=identity,fill_fraction=len(cable.conductors)*(INSULATED_OD/bore)**2)
    # Parallel-transport a cross section so that the insulated cores remain
    # separated, including where the run turns up into a destination box.
    spans=np.diff(path,axis=0)
    spans/=np.linalg.norm(spans,axis=1)[:,None]
    axes=[]
    axis=np.eye(3)[np.argmin(abs(spans[0]))]
    for tangent in (spans[0],*(spans[:-1]+spans[1:]),spans[-1]):
        tangent=tangent/np.linalg.norm(tangent)
        axis=axis-tangent*np.dot(axis,tangent)
        axis=axis/np.linalg.norm(axis)
        axes.append((axis,np.cross(tangent,axis)))
    u,v=np.asarray(axes).transpose(1,0,2)
    for index,wire in enumerate(spec["conductors"]):
        role=wire["role"]
        angle=index*math.tau/3
        route=path+.0085*(math.cos(angle)*u+math.sin(angle)*v)
        name=identity+"."+role
        core=cbin._tube(name,route,STRANDED_OD/2,"copper",role="feeder-conductor",
                        conductor=wire,service_cable=identity)
        for label,at,direction in (("source",route[0],-spans[0]),("load",route[-1],spans[-1])):
            _port(core,label,"electrical",at,direction,STRANDED_OD/2,role=role)
        sleeve=cbin._tube(name+".insulation",route,INSULATED_OD/2,COLOURS[role],
                          role="feeder-insulation",sweep_inner_radius_m=STRANDED_OD/2,
                          insulation="THWN-2",service_cable=identity)
        pipes.extend((core,sleeve))
    return pipes,spec

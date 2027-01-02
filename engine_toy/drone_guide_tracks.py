"""Hairline-free optical lane references on the four inside quadrants of a transit tube."""
import numpy as np
from cable_bake import cable_mesh,frames
from light_table_parts import _contact
from machines import MachinePart

# One continuous band per quadrant. The two flanks widen together once per pitch.
# A design target for a broadband diffuse laminate, not a measured generic PTFE value.
# Reference class: Labsphere Spectralon diffuse reflectance material technical guide, p. 1.
PITCH_M=.60
THICKNESS_M=.0008
WIDE_FRACTION={"left":.2,"ceiling":.4,"right":.6,"floor":.8}
REFLECTANCE=.95
BAND_NM=(365.,850.)
# Microprism overlay specification for the 850 nm guide channel. These are
# design parameters, not a measured product BSDF. Other bands retain the base.
RETRO_IR=dict(band_nm=(830.,870.),diffuse=.02,retro=.20,sigma_deg=1.)


def tape_brdf(cos_observation,spec):
    """Reciprocal lobe around the source direction, in inverse steradians.

    A spherical exponential integrates to one over 4 pi. The projected
    hemisphere integral is never greater. No gain normalization at the eye.
    """
    if not (0<=spec["retro"] and 0<=spec["diffuse"] and
            spec["retro"]+spec["diffuse"]<=1 and spec["sigma_deg"]>0):
        raise ValueError("Invalid guide tape response")
    k=np.radians(spec["sigma_deg"])**-2
    weight=k*np.exp(k*(np.clip(cos_observation,-1,1)-1))/(2*np.pi*(-np.expm1(-2*k)))
    return spec["diffuse"]/np.pi+spec["retro"]*weight


def line_tape(machine,wall,path,up):
    """Follow the same parallel-transport frame and the actual inner wall facets."""
    sides=wall.attributes["sweep_sides"]
    if sides%4 or sides<24:
        raise ValueError("Quarter turns must land on distinct guide facets")
    r=wall.attributes["sweep_inner_radius_m"]
    tangent,normals=frames(path)
    across=np.cross(up,tangent[0])
    across/=np.linalg.norm(across)
    top=np.cross(tangent[0],across)
    transverse=np.cross(tangent[0],normals[0])
    travel=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    if np.any(np.diff(travel)<=0):
        raise ValueError("A track segment needs nonzero travel")
    mesh,_=cable_mesh(path,r-THICKNESS_M/2,sides)
    strips=mesh.reshape(len(path)-1,sides,6,3)
    for cardinal,direction in (("left",-across),("right",across),("ceiling",top),("floor",-top)):
        angle=np.arctan2(direction@transverse,direction@normals[0])
        center=round(angle*sides/(2*np.pi))
        root=wall.identity+"."+cardinal
        def attach(i,j,lo,hi,index):
            # Extract the wall's actual four corners. Both triangles stay on the bore on bends.
            a,d,b,_,c,_=strips[i,(center+j)%sides]
            quad=np.array([a+lo*(b-a),a+hi*(b-a),c+hi*(d-c),c+lo*(d-c)])
            for k,q in enumerate((quad[[0,2,1]],quad[[0,3,2]])):
                key=f"{root}.{i}.{j+2}.{index}.{k}"
                mid=q.mean(0)
                corners=q-mid
                part=MachinePart(key,"structural-member",tuple(mid),
                    tuple(np.max(abs(corners),axis=0)+THICKNESS_M/2),
                    mass_kg=0.,material="ptfe",part_role="guide-stripe",
                    attributes=dict(shape="panel",panel_corners_m=corners.tolist(),panel_thickness_m=THICKNESS_M,
                        track=cardinal,track_pitch_m=PITCH_M,diffuse_band_nm=BAND_NM,
                        diffuse_fraction=REFLECTANCE,retroreflective_ir=dict(RETRO_IR)))
                machine.parts.append(part)
                machine.lines.append(_contact(key+".bond",wall.identity,key))
        for i,(u,v) in enumerate(zip(travel,travel[1:])):
            for j in (-1,0):
                attach(i,j,0.,1.,0)
            for tick in range(int(np.floor(u/PITCH_M)),int(np.ceil(v/PITCH_M))):
                a=max(u,tick*PITCH_M)
                b=min(v,(tick+WIDE_FRACTION[cardinal])*PITCH_M)
                if b-a<1.e-10:continue
                for j in (-2,1):
                    attach(i,j,(a-u)/(v-u),(b-u)/(v-u),tick+1)


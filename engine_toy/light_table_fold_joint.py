"""Passive half-angle joint for the low-power optical bench."""
from dataclasses import dataclass, replace
from math import isfinite, sqrt

import numpy as np

from connector_bin import _box, _lathe, _tube
from drone_thruster_pack import _turn
from light_table_parts import _contact, _machine, _port
from light_table_scene import Placement, _placed
from modular_assembly import AssembledMachine
from optical_bench_parts import kinematic_mirror_mount
from scatter_cluster import X, Y, Z

BEND_LIMITS = (45., 120.)
CATCH_TRAVEL_M = .008
KEY = "optical-fold-joint"
ARM_M = .057
LINK_M = .061


@dataclass(frozen=True)
class Collar:
    roll_deg: float = 0.
    catch_deg: float | None = None

    def at(self):
        """An engaged catch holds the mechanically captured orientation."""
        angle = self.roll_deg if self.catch_deg is None else self.catch_deg
        if not isfinite(angle):
            raise ValueError("A collar angle must be finite")
        return angle % 360.


def frames(bend_deg, inlet=Collar(), outlet=Collar()):
    """A fixed inlet beam and rolling bend plane, with an independent outlet clocking.

    The equal-arm linkage puts the mirror carrier on the bisector of the
    two outward-facing optical axes. Collar clocking leaves its own axis fixed.
    """
    if not isfinite(bend_deg) or not 0. < bend_deg < 180.:
        raise ValueError("A single fold requires a nonzero, non-returning bend")
    roll = _turn(Z,inlet.at())
    hinge = roll @ _turn(Y,bend_deg)
    mirror = roll @ _turn(Y,90.+bend_deg*.5)
    return roll,hinge @ _turn(Z,outlet.at()),mirror


def linkage(in_frame, out_frame, mirror_frame):
    """Draw the positive branch of the equal-link triangle below the beam."""
    down = -.032*in_frame[:,1]
    a = down-ARM_M*in_frame[:,2]
    b = down+ARM_M*out_frame[:,2]
    half_chord = .5*np.linalg.norm(b-a)
    along = sqrt(LINK_M**2-half_chord**2)
    pin = .5*(a+b)+along*mirror_frame[:,2]
    return a,b,pin,down


def part(bend_deg=90., inlet=Collar(), outlet=Collar()):
    """A Light Table machine with its rigid linkage already posed at the supplied coordinates."""
    if not BEND_LIMITS[0] <= bend_deg <= BEND_LIMITS[1]:
        raise ValueError("The optical fold joint bends from 45 to 120 degrees")
    in_frame,out_frame,mirror_frame = frames(bend_deg,inlet,outlet)
    mount = kinematic_mirror_mount()
    optic, = (p for p in mount.parts if p.part_role=="optic")
    # The stock front surface stays at the intersection of the two beam axes.
    pivot = np.asarray(optic.attributes["optic"]["face_center_m"])
    mirror = _machine("fold-mirror-carrier","Half-angle mirror carrier","")
    mirror.parts.append(optic)

    def barrel(name, direction, catch):
        unit = _machine(name,name.replace('-',' ').capitalize(),"")
        back,end_z = sorted((direction*.049,direction*.078))
        lip,tail = sorted((direction*.054,direction*.073))
        tube = _lathe(name+".journal",(0.,0.,0.),Z,
                      [(back,.014),(back,.020),(end_z,.020),(end_z,.014),(back,.014)],
                      "aluminium",role="fold-journal")
        collar = _lathe(name+".collar",(0.,0.,0.),Z,
                        [(lip,.020),(lip,.024),(tail,.024),(tail,.020),(lip,.020)],
                        "black_anodize",role="roll-collar")
        # End collars have local axial roll and hold their captured angle on engagement.
        collar.attributes["joint"] = dict(type="continuous",axis=Z.tolist(),origin_offset=[0.,0.,0.],
            limit_deg=[0.,360.],value_deg=catch.at(),continuous_rotation=True,action=name+"-roll")
        end = direction*.068*Z + (0. if catch.catch_deg is not None else CATCH_TRAVEL_M)*X
        pin = _lathe(name+".catch-pin",end,X,
                     [(.017,.002),(.017,.003),(.031,.003),(.031,0.),(.017,0.),(.017,.002)],
                     "brass",role="roll-catch-pin",engaged=catch.catch_deg is not None)
        pin.attributes["joint"] = dict(type="prismatic",axis=X.tolist(),origin_offset=[0.,0.,0.],
            limit_m=[0.,CATCH_TRAVEL_M],value_m=0. if catch.catch_deg is not None else CATCH_TRAVEL_M,
            action=name+"-catch")
        _port(tube,"beam","optical-aperture",direction*.078*Z,direction*Z,.014,
              mating=False,role=name+"-beam")
        unit.parts.extend((tube,collar,pin))
        unit.lines.extend((_contact(name+".bearing",tube.identity,collar.identity),
                           _contact(name+".catch",collar.identity,pin.identity)))
        unit.lines[0].constraint = "revolute" if catch.catch_deg is None else "rigid-mount"
        unit.lines[0].attributes.update(axis=Z.tolist(),continuous_rotation=catch.catch_deg is None)
        return unit

    cradle = _machine(KEY,"Optical fold joint","Passive half-angle fold with two roll catches")
    base = _lathe("post",(0.,0.,0.),Y,[(-.055,0.),(-.055,.013),(-.016,.006),(-.016,0.)],
                  "black_anodize",role="joint-post")
    _port(base,"ground","structural-mount",-.055*Y,-Y,.013,role="ground-anchor")
    cradle.parts.append(base)
    outlet_hinge = barrel("outlet",1.,outlet)
    outlet_hinge.parts[0].attributes["joint"] = dict(type="revolute",axis=(out_frame.T@in_frame@Y).tolist(),
        origin_offset=[0.,0.,0.],limit_deg=list(BEND_LIMITS),value_deg=bend_deg,action="bend")
    for unit,turn,origin in ((barrel("inlet",-1.,inlet),in_frame,np.zeros(3)),
                              (outlet_hinge,out_frame,np.zeros(3)),
                              (mirror,mirror_frame,-mirror_frame@pivot)):
        for p in unit.parts:
            at = tuple(turn@p.position+origin)
            ports = [replace(q,position=tuple(turn@q.position+origin),direction=tuple(turn@q.direction))
                     for q in p.ports]
            cradle.parts.append(replace(p,position=at,base_position=at,ports=ports,
                                        attributes=_placed(p.attributes,turn,origin)))
        cradle.lines.extend(replace(line,attributes=_placed(line.attributes,turn,np.zeros(3))) for line in unit.lines)
    hinge = _contact("bend-hinge",base.identity,outlet_hinge.parts[0].identity)
    hinge.constraint = "revolute"
    hinge.attributes.update(axis=(in_frame@Y).tolist(),pivot_m=[0.,0.,0.],limit_deg=list(BEND_LIMITS))
    cradle.lines.extend((hinge,_contact("inlet-shoe",base.identity,"inlet.journal")))
    a,b,pin,down = linkage(in_frame,out_frame,mirror_frame)
    axis = in_frame[:,1]
    along = mirror_frame[:,2]
    cross = np.cross(axis,along)
    cradle.parts.append(_lathe("mirror.trunnion",np.zeros(3),axis,
        [(-.032,0.),(-.032,.003),(-.0125,.003),(-.0125,0.)],"stainless-steel",role="mirror-trunnion"))
    carrier = _contact("mirror.trunnion-bearing",base.identity,"mirror.trunnion")
    carrier.constraint = "revolute"
    carrier.attributes.update(axis=axis.tolist(),pivot_m=[0.,0.,0.])
    cradle.lines.append(carrier)
    cradle.lines.append(_contact("mirror.retainer", "mirror.trunnion",optic.identity))
    rails = []
    for side in (-1,1):
        rail = _box(f"mirror.rail-{side:+d}",down+.061*along+side*.003*cross,(.0014,.0015,.049),
                    np.stack((cross,axis,along)),"aluminium",role="mirror-yoke-rail")
        rails.append(rail)
        cradle.parts.append(rail)
        cradle.lines.append(_contact(rail.identity+".seat","mirror.trunnion",rail.identity))
    shuttle = _box("mirror.shuttle",pin,(.002,.0015,.003),np.stack((cross,axis,along)),
                   "brass",role="mirror-yoke-slide")
    cradle.parts.append(shuttle)
    slide = _contact("mirror.shuttle-guide",rails[0].identity,shuttle.identity)
    slide.constraint = "prismatic"
    slide.attributes.update(axis=along.tolist(),position_m=float((pin-down)@along))
    cradle.lines.append(slide)
    for label,point in (("inlet",a),("outlet",b)):
        upright = _tube(f"{label}.link-seating-pin",[point,point-down-.0195*axis],.0025,
                        "stainless-steel",role="link-pin")
        link = _tube(f"{label}.equal-link",[point,pin],.0014,"stainless-steel",role="rigid-fold-link")
        cradle.parts.extend((upright,link))
        cradle.lines.append(_contact(upright.identity+".seat",label+".journal",upright.identity))
        for side,owner,location in (("arm",upright.identity,point),("slider",shuttle.identity,pin)):
            bearing = _contact(link.identity+"."+side,owner,link.identity)
            bearing.constraint = "revolute"
            bearing.attributes.update(axis=axis.tolist(),pivot_m=location.tolist())
            cradle.lines.append(bearing)
    return cradle


def from_controls(values):
    def collar(name):
        roll = values.get(name+"-roll",0.)
        return Collar(roll,roll if values.get(name+"-catch",CATCH_TRAVEL_M)==0. else None)
    return part(values.get("bend",90.),collar("inlet"),collar("outlet"))


def assembly(bend_deg=90., inlet=Collar(), outlet=Collar()):
    doc = part(bend_deg,inlet,outlet).build_graph()
    doc.update(identity="passive-fold-joint",bend_deg=bend_deg,
               inlet_roll_deg=inlet.at(),outlet_roll_deg=outlet.at())
    return doc


def light_shield(bend_deg):
    """Fixed shell for an installed angle; open only at the two optical collars."""
    from scipy.spatial import ConvexHull
    from vehicle_mesh import _node_solid_geometry

    pin_frame,out_frame,_ = frames(bend_deg)
    axes = (-pin_frame[:,2],out_frame[:,2])
    machine = part(bend_deg)
    shell = _machine("fold-light-shield","Fold adapter light shield","Fixed-angle opaque guard")
    glass, = (n for n in machine.build_graph()["nodes"] if n.get("optic"))
    # Enclose the mirror chamber. Keep the lower sliding linkage serviceable
    # and join the chamber to the existing opaque journals with two necks.
    neck_start = .035
    neck_radius = .014
    shoulders = [np.stack((neck_start*w-neck_radius*np.cross(Y,w),
                          neck_start*w+neck_radius*np.cross(Y,w))) for w in axes]
    vertices = np.concatenate([_node_solid_geometry(glass)[0].reshape(-1,3),*shoulders])
    hull = ConvexHull(vertices[:,[0,2]])
    rim = vertices[hull.vertices][:,[0,2]]
    # Expand each edge straight outward. The resulting corner intersections
    # keep a uniform wall clearance around the mirror chamber.
    following = np.roll(rim,-1,axis=0)
    edge = following-rim
    unit = edge/np.linalg.norm(edge,axis=1,keepdims=True)
    normal = np.column_stack((unit[:,1],-unit[:,0]))
    back = np.roll(normal,1,axis=0)
    clearance = .0015
    rim += clearance*(normal+back)/(1.+np.sum(normal*back,axis=1,keepdims=True))
    low = float(vertices[:,1].min())-clearance
    high = float(vertices[:,1].max())+clearance
    thickness = .001

    for name,yu in (("lower",low),("upper",high)):
        plate = _box(name,(0.,yu,0.),(.1,thickness/2,.1),np.eye(3),"black_anodize",role="fold-shield-panel")
        plate.attributes.update(shape="panel",panel_thickness_m=thickness,
            panel_corners_m=np.column_stack((rim[:,0],np.zeros(len(rim)),rim[:,1])).tolist())
        shell.parts.append(plate)
    for i,(a,b) in enumerate(zip(rim,np.roll(rim,-1,axis=0),strict=True)):
        direction=unit[i]
        mid=(a+b)/2
        # A collar's clear opening and its coupling lip stay unobstructed.
        if any(mid@w[[0,2]]>.034 and abs(mid@np.array([-w[2],w[0]]))<.014 for w in axes):
            continue
        axes_box=np.array([[direction[0],0.,direction[1]],[0.,1.,0.],[normal[i,0],0.,normal[i,1]]])
        stave=_box(f"wall-{i:02}",(mid[0],(low+high)/2,mid[1]),
                   (np.linalg.norm(b-a)/2,(high-low)/2,thickness/2),axes_box,
                   "black_anodize",role="fold-shield-panel")
        shell.parts.append(stave)
        shell.lines.append(_contact(stave.identity+".join","lower",stave.identity))
    for name,w in zip(("inlet","outlet"),axes,strict=True):
        neck = _lathe(name+".neck",(0.,0.,0.),w,
            [(neck_start,.012),(neck_start,neck_radius),(.049,neck_radius),(.049,.012),(neck_start,.012)],
            "black_anodize",role="fold-shield-panel",segments=64)
        shell.parts.append(neck)
        shell.lines.append(_contact(neck.identity+".join","lower",neck.identity))
    return shell


def bench(bend_deg=90., inlet=Collar(), outlet=Collar()):
    """Seat the joint on the stock wired green channel's bench beam axis."""
    from dark_studio_bench import _aim_plus_z, dark_studio_bench_placements
    from light_table_scene import compose_programmed_lasers

    stock,floor,_,_ = dark_studio_bench_placements()
    chosen = {p.name:p for p in stock}
    laser = chosen["laser_green"]
    emitter, = (n["emitter"] for n in laser.machine.build_graph()["nodes"] if "emitter" in n)
    source_axis = laser.matrix()@emitter["direction"]
    pivot = laser.matrix()@emitter["face_center_m"]+laser.at_m+.15*source_axis
    rotation = _aim_plus_z(np.zeros(3),source_axis)
    doc = assembly(bend_deg,inlet,outlet)
    joint = AssembledMachine(doc["identity"],"Passive optical fold joint","",doc)
    placement = Placement("fold-joint",joint,tuple(pivot),rotation)
    return compose_programmed_lasers([*(chosen[name] for name in
        ("product_stage","breadboard","supply","programmer","laser_green","pot_green")),placement],
        laser_channels={0:"laser_green"},pot_channels={0:"pot_green"},floor_y_m=floor+.002)

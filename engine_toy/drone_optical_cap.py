"""Interchangeable optical covers for the rotating mirror block.

The thread is drawn in the same crest/root sections as other Machine Sim
fasteners. It is not a helical contact or a torque simulation. The paired
optical test uses recorded exit flights and exact polished surfaces.
"""
from dataclasses import dataclass
import numpy as np
from connector_bin import _lathe
from drone_optical_pod import MM,SKIN,SS
from fasteners import spec,thread_profile
from scatter_cluster import _seat,X

THREAD="M48x0.75"
GLASS="FUSED-SILICA"
CAPS=("bare","flat","dome")
CLEAR=.020
RIM=.0216
THICK=.0015
BED=.0464
CURVE=.065


@dataclass(frozen=True)
class Cover:
    form: str

    def __post_init__(self):
        if self.form not in CAPS[1:]:
            raise ValueError("Select the flat or domed optical cover")

    def section(self,r):
        if self.form=="flat":
            return np.full_like(r,BED),np.full_like(r,BED+THICK)
        # Common centre of curvature. Both covers seat at the same rear rim.
        pivot=BED-np.sqrt(CURVE**2-RIM**2)
        return tuple(pivot+np.sqrt(radius**2-r*r) for radius in (CURVE,CURVE+THICK))

    def surfaces(self):
        from camera_designer.parametric_surfaces import FlatSurface,SphericalSurface
        poles=self.section(np.array(0.))
        if self.form=="flat":
            return [(0.,FlatSurface(z_pos=p,r_max=CLEAR)) for p in poles]
        return [(x,SphericalSurface(R=-r,r_max=CLEAR)) for x,r in zip(poles,(CURVE,CURVE+THICK))]


def mount(m,shell,form):
    if form not in CAPS:
        raise ValueError("Unknown front accessory")
    major,pitch=spec(THREAD)
    def turn(key,section,material,role,parent,**attrs):
        return _seat(m,_lathe("cap."+key,np.zeros(3),X,section,material,segments=192,
                             role=role,**attrs),parent)
    # Discard the closed fastener core. The accessory seat is hollow.
    flank=[(x+.0444,r) for x,r in thread_profile(THREAD,.0045) if r>.0225]
    a,b=flank[0][0],flank[-1][0]
    land=turn("thread",[(a,.0225),*flank,(b,.0225),(a,.0225)],SS,
              "accessory-register",shell,mount="threaded",thread_pitch_m=pitch,
              thread_diameter_m=major,thread=THREAD,selected=form)
    if form=="bare":
        return
    cover=Cover(form)
    r=np.linspace(0.,RIM,97)
    rear,front=cover.section(r)
    slip=.00005
    female=[(x,radius+slip) for x,radius in flank]
    wall=turn("body",[(a,.0253),(.0461,.0253),(.0464,.025),(.0464,.02165),
              (.0457,.02165),(.0457,.02325),(b,.02325),*female[::-1],(a,.0253)],
              SKIN,"accessory-barrel",land,thread=THREAD,thread_pitch_m=pitch,
              thread_diameter_m=major,mount="threaded",thread_clearance_m=slip)
    # The metal shoulder above the rotating lip supports a compliant annulus.
    seat=np.linspace(CLEAR,RIM,12)
    inner,outer=cover.section(seat)
    turn("pad",[(.0457,CLEAR),(.0457,.02165),(BED,.02165),*zip(inner[::-1],seat[::-1]),
                (.0457,CLEAR)],"elastomer","window-gasket",wall)
    turn("window",[*zip(rear,r),*zip(front[::-1],r[::-1])],GLASS,"accessory-window",wall,
         optic=dict(form=form,glass=GLASS,clear_m=CLEAR,thickness_m=THICK,
                    inner_radius_m=CURVE if form=="dome" else None,axis=X.tolist(),
                    vertex_m=(rear[0]*X).tolist(),coating="bare"))
    top=outer[0]+.0006
    keeper=turn("keeper",[(BED,.02165),(BED,.025),(top-.00022,.025),(top,.02478),
           (top,CLEAR),*zip(outer,seat),(outer[-1],.02165),(BED,.02165)],SKIN,
           "window-retainer",wall)
    if form=="flat":
        loop=pickup(m,keeper,top,turn)
        collar_pair(m,shell,land,wall,loop)


def pickup(m,keeper,top,turn):
    """One electrically open turn under a dielectric wear face. No power source."""
    from connector_bin import _tube
    from drone_slip import _land
    from material_physics import substance
    from scatter_cluster import Y,Z
    radius=.0226
    wire=.00035
    face=top+.00160
    def annulus(key,a,b,r,R,mat,role,host):
        return turn(key,[(a,r),(a,R),(b,R),(b,r),(a,r)],mat,role,host)
    seat=annulus("insulator",top,face-wire,.0202,.0248,"fr4-laminate","loop-insulator",keeper)
    for i,(lo,hi) in enumerate(((.0202,.02220),(.02300,.0248))):
        annulus("groove"+str(i),face-wire,face+wire,lo,hi,"fr4-laminate","loop-land",seat)
    angles=np.linspace(.025,2*np.pi-.025,257)
    path=face*X+radius*(np.cos(angles[:,None])*Y+np.sin(angles[:,None])*Z)
    length=float(np.linalg.norm(np.diff(path,axis=0),axis=1).sum())
    rho=substance("copper")
    loop=_seat(m,_tube("cap.loop",path,wire,"copper",sides=16,role="inductive-loop",
          turns=1,length_m=length,dc_resistance_ohm=length/(rho.electrical_s_m*np.pi*wire**2),
          conductor_area_m2=np.pi*wire**2,terminal_gap_m=float(np.linalg.norm(path[0]-path[-1])-2*wire),
          insulated=True),seat)
    for pin,index in (("A",0),("B",-1)):
        _land(loop,pin,path[index],-X,"induction-"+pin)
    annulus("wear",face+wire,face+wire+.00020,.0202,.0248,"ptfe","loop-contact-face",seat)
    return loop


def collar_pair(m,shell,register,wall,loop):
    """Two insulated leads through the replaceable cap and continuous roll joint."""
    from connector_bin import _tube
    from drone_slip import rim,_land,_wire,_records
    from material_physics import substance
    from scatter_cluster import Y,Z
    bus,=(p for p in m.parts if p.identity=="drive.bus")
    stock,=(p for p in m.parts if p.identity=="armor.stock")
    nets=("induction-A","induction-B")
    first=len(m.parts)
    # Bearing shoulders leave 2.90 mm between races and 1.20 mm radially.
    contacts=rim(m,np.zeros(3),shell.identity,stock.identity,"cap.rotor","cap.fixed",
                 nets,.01815,.01510,.00115,.00072,inside=True,scale=1.20/5.60,frame=(Z,X,Y),
                 common_tail=False)
    for p in m.parts[first:]:
        p.attributes["stationary"]=p.identity.startswith("cap.fixed.")
    records=_records(contacts)
    copper=substance("copper")
    def lead(key,parent,a,b,route,net,fixed=False):
        path=np.vstack([a.position,*route,b.position])
        length=float(np.linalg.norm(np.diff(path,axis=0),axis=1).sum())
        radius=.00009
        resistance=length/(copper.electrical_s_m*np.pi*radius**2)
        part=_seat(m,_tube(key,path,radius,"copper",role="induction-lead",stationary=fixed,
                    insulated=True,routing="inlay",terminal=net,length_m=length,
                    dc_resistance_ohm=resistance),parent)
        _wire(m,key+".wire",a,b,net,conductor=part.identity,length_m=length,
              dc_resistance_ohm=resistance)
    for sign,net,pin in zip((1,-1),nets,loop.ports,strict=True):
        key="cap."+net
        dz=.00056*sign*Z
        seat=.0444*X+.0231*Y+dz
        plug=_land(wall,net,seat,-X,net)
        socket=_land(register,net,seat,X,net)
        lead(key+".plug",wall,pin,plug,[.046*X+.0226*Y+dz],net)
        _wire(m,key+".mate",plug,socket,net,removable_contact=True)
        tap=contacts[net]["tap"]
        lead(key+".drum",shell,socket,tap,
             [.0439*X+.02194*Y+dz,.0195*X+.02194*Y+dz,.0187*X+.01921*Y+dz,
              tap.position[0]*X+.0188*Y+dz],net)
        pad=_land(bus,net,.008*X+sign*.00395*Z,sign*Z,net)
        for j,(side,tail) in enumerate(zip((1,-1),contacts[net]["tails"],strict=True)):
            # Each brush returns separately. Follow the stock around the bore
            # on opposite semicircles so neither conductor crosses the optics.
            dx=(.008+.00042*sign)*X
            angle=np.linspace(0.,np.pi if side!=sign else 0.,25 if side!=sign else 1)
            arc=[dx+.007*(side*np.cos(t)*Z+sign*np.sin(t)*Y) for t in angle]
            lead(key+f".return{j}",stock,tail,pad,
                 [tail.position[0]*X+.0166*side*Z+.00045*sign*Y,
                  dx+.0166*side*Z+.00045*sign*Y,*arc],net,True)
        records[net].update(head=pin.identity,hull=pad.identity)
    shell.attributes["induction_contacts"]=records
    from drone_electrophorus import mount
    mount(m,shell,stock,bus)


def compare(record,form,*,paths=None):
    """Unpolarised single-pass transmission of identical recorded rays.

    Each accepted ray is followed to the same axial witness plane. Fresnel
    reflections leave the direct channel. This test does not infer the
    fraction those reflections return to the sensors or material absorption.
    """
    from camera_designer.volume_march import glass
    from camera_software.complex_optical_operators import dielectric_interface
    surfaces=Cover(form).surfaces()
    x=float(record["exit_x_m"])
    target=float(record["target_x_m"])
    if target<=surfaces[-1][0] or target<=BED+THICK:
        raise ValueError("Witness is inside the accessory")
    data=[]
    for i in np.flatnonzero(record["hit"]):
        p=np.r_[record["exit_yz_m"][i],x]
        v=np.roll(record["direction"][i],-1)
        n=glass(GLASS).index(record["wave_m"][i:i+1])[0]
        initial=v.copy()
        length=(target-x)/v[2]
        bare=p+length*v
        optical=0.
        power=1.
        # Rotate Jones bases between faces. A common eigenbasis only
        # holds when both incidence planes agree.
        previous=None
        jones=np.eye(2,dtype=complex)
        for (pole,surface),(n1,n2) in zip(surfaces,((1.,n),(n,1.)),strict=True):
            t,q,normal=surface.intersect(p-[0.,0.,pole],v)
            if not np.isfinite(t):
                break
            side=np.cross(v,normal)
            if np.linalg.norm(side)<1e-14:
                side=previous[0] if previous is not None else np.cross(v,[1.,0.,0.])
            side/=np.linalg.norm(side)
            basis=np.stack([side,np.cross(side,v)])
            if previous is not None:
                if paths is not None:
                    paths.append((i,np.roll(p,1),np.roll(p+t*v,1)))
                jones=basis@previous.T@jones
            boundary=dielectric_interface(v,normal,n1,n2)
            if boundary.transmitted_direction is None:
                break
            v=boundary.transmitted_direction
            jones=boundary.transmission.matrix@jones
            previous=np.stack([side,np.cross(side,v)])
            p=q+[0.,0.,pole]
            optical+=n1*t
        else:
            power=float(np.vdot(jones,jones).real/2)
            t=(target-p[2])/v[2]
            q=p+t*v
            data.append((i,power,np.linalg.norm(q-bare),optical+t-length,
                         np.arctan2(np.linalg.norm(np.cross(initial,v)),initial@v),*q[:2]))
    rows=np.array(data)
    if not len(rows):
        raise ValueError("No direct flights reached the witness")
    ix=rows[:,0].astype(int)
    w=record["fraction"][ix]
    hits=record["hit"]
    return dict(form=form,incident=int(hits.sum()),passed=len(rows),
        power_fraction=float(w@rows[:,1]/record["fraction"][hits].sum()),
        mean_shift_um=float(np.average(rows[:,2],weights=w)*1e6),
        max_shift_um=float(rows[:,2].max()*1e6),max_deflection_mrad=float(rows[:,4].max()*1e3),
        optical_delay_um=[float(f(rows[:,3])*1e6) for f in (np.min,np.max)]),rows


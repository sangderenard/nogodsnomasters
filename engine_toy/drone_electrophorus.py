"""A rotary electrophorus on the rear shoulder of the roll drum.

The metal sectors never bridge the two shoes. The rear electrode sets
the chassis reference, not an infinite earth. The effective surface
charge and lifted capacitance are calibration inputs, not PTFE constants.
"""
import numpy as np
from connector_bin import _box,_lathe,_tube
from drone_slip import _land,_wire
from scatter_cluster import X,Y,Z,_seat

MM=.001


def mount(m,shell,stock,bus):
    def ring(name,parent,a,b,inner,outer,mat,fixed):
        profile=MM*np.array([(a,inner),(a,outer),(b,outer),(b,inner),(a,inner)])
        return _seat(m,_lathe("electro."+name,np.zeros(3),X,profile,mat,
                     role="induction-"+name,segments=192,stationary=fixed),parent)
    frame=ring("backplane",stock,12.38,12.80,17.25,20.05,"fr4-laminate",True)
    disk=ring("dielectric",shell,13.22,13.65,18.45,20.05,"fr4-laminate",False)
    # The radial outside strip is a plain commutator. The inner strip
    # passes over a positively poled film during chassis contact.
    count=16
    for i in range(count):
        t=2*np.pi*i/count
        d=np.cos(t)*Y+np.sin(t)*Z
        tile=_seat(m,_box(f"electro.sector{i:02}",MM*(13.19*X+19.12*d),
              MM*np.array([.03,.60,2.60]),[X,d,np.cross(X,d)],"copper",
              role="charge-sector",stationary=False),disk)
        _land(tile,"wipe",MM*(13.16*X+19.58*d),-X,"isolated-sector")
    _seat(m,_box("electro.inducer",MM*(12.94*X+18.90*Y),MM*np.array([.14,.38,2.60]),
          [X,Y,Z],"ptfe",role="electret",stationary=True,polarity="positive",
          calibration="effective induced surface charge density"),frame)
    for sign,key in ((1,"chassis"),(-1,"collector")):
        shoe=_seat(m,_box("electro."+key,MM*(12.98*X+sign*19.58*Y),MM*np.array([.18,.09,.13]),
                  [X,Y,Z],"copper",role="charge-brush",stationary=True),frame)
        _land(shoe,"wipe",MM*(13.16*X+sign*19.58*Y),X,key)
        tail=_land(shoe,"tail",MM*(12.8*X+sign*19.58*Y),-X,key)
        if sign>0:
            end=_land(stock,"electron-source",MM*(12.59*X+17.25*Y),Y,key)
            route=[MM*(12.59*X+19.58*Y)]
        else:
            end=_land(bus,"charge",MM*(7.31*X-3.95*Y),-Y,key)
            route=[MM*(12.59*X-19.58*Y),MM*(12.59*X-16.3*Y),MM*(7.31*X-16.3*Y)]
        path=np.vstack([tail.position,*route,end.position])
        wire=_seat(m,_tube(shoe.identity+".lead",path,.000075,"copper",
              role="charge-lead",terminal=key,stationary=True,insulated=True),frame)
        _wire(m,shoe.identity+".feed",tail,end,key,conductor=wire.identity)
        _wire(m,shoe.identity+".finger",shoe.ports[0],tail,key)
    # Plug-in strap. The machine harness is absent. Leave B floating, and
    # remove this strap before connecting a two-terminal inductive driver.
    a,=(p for p in bus.ports if p.role=="induction-A")
    angles=np.linspace(np.pi,np.pi/2,25)
    path=np.array([x*X+.00406*(np.cos(t)*Y+np.sin(t)*Z)
                   for x,t in zip(np.linspace(end.position[0],a.position[0],25),angles)])
    strap=_seat(m,_tube("electro.link",np.vstack([end.position,path,a.position]),.00006,"copper",
          role="charge-link",stationary=True,removable=True,insulated=True),bus)
    _wire(m,"electro.strap",end,a,"collector",removable_contact=True,conductor=strap.identity)
    return disk


def contacts(m,roll_deg):
    """Return just the closed contacts at this encoder pose in head coordinates."""
    from drone_thruster_pack import _turn
    rotation=_turn(X,roll_deg)
    pads=[p for p in m.parts if p.part_role=="charge-sector"]
    if not pads:
        raise ValueError("No charge sectors installed")
    closed={}
    for shoe in (p for p in m.parts if p.part_role=="charge-brush"):
        point=rotation.T@shoe.ports[0].position
        for pad in pads:
            axes=np.asarray(pad.attributes["box_axes"])
            q=axes@(point-np.asarray(pad.position))
            half=np.asarray(pad.half_extent_m)
            if np.isclose(q[0],-half[0],rtol=0.,atol=1.e-12) and np.all(abs(q[1:])<=half[1:]):
                closed[shoe.ports[0].role]=pad.identity
    return closed


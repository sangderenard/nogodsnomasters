"""Three-point screw-on stand-off for a fixed mining cassette."""
import numpy as np
from connector_bin import _lathe
from drone_optical_cap import THREAD
from drone_optical_pod import SS,SKIN
from drone_thruster_pack import _turn
from fasteners import spec,thread_profile
from light_table_parts import _port
from scatter_cluster import _seat,X,Y,Z

BASE=.143
SEAT=.149
RADIUS=.024
STROKE=.0015
PRELOAD=.00075


def install(m,parent,plane):
    """Female and male flanks follow the same pitch as the survey accessory."""
    diameter,pitch=spec(THREAD)
    flank=[(BASE+x,r) for x,r in thread_profile(THREAD,.0045) if r>.0225]
    lo,hi=flank[0][0],flank[-1][0]
    if plane<=SEAT+.014:
        raise ValueError("Not enough room for a feeler")
    mount=_seat(m,_lathe("contact.thread",np.zeros(3),Z,[(lo,.0225),*flank,
        (hi,.0225),(lo,.0225)],SS,role="accessory-register",thread=THREAD,
        thread_pitch_m=pitch,thread_diameter_m=diameter,segments=160),parent)
    female=[(z,r+.00005) for z,r in flank]
    base=_seat(m,_lathe("contact.cap",np.zeros(3),Z,[(lo,.027),(SEAT-.0005,.027),
        (SEAT,.0265),(SEAT,.0219),(hi,.0219),(hi,.023),*female[::-1],(lo,.027)],
        SKIN,role="work-standoff",thread=THREAD,thread_clearance_m=.00005,segments=160),mount)
    for i,degrees in enumerate((90,210,330)):
        p=RADIUS*(_turn(Z,degrees)@X)
        arm=_seat(m,_lathe(f"contact.leg{i}",p,Z,[(SEAT,.00145),(SEAT,.00245),
            (SEAT+.011,.00245),(SEAT+.014,.002),(plane-.019,.002),(plane-.016,.00245),
            (plane-.004,.00245),(plane-.004,.00145),(SEAT,.00145)],SS,role="contact-strut"),base)
        pad=_seat(m,_lathe(f"contact.foot{i}",p,Z,[(plane-.015,0),(plane-.015,.00143),
            (plane-.002,.00143),(plane-.002,.003),(plane-.0005,.003),(plane,.0025),
            (plane,0)],"brass",role="surface-feeler",travel_m=STROKE,preload_m=PRELOAD),arm)
        _port(pad,"contact","structural-mount",p+plane*Z,Z,.0025,mating=False,role="work-contact")
    return base


def contacts(doc,*,normal=(0.,0.,1.),offset_m=0.,missing=()):
    """Static reach and overtravel. Does not infer pressure or actuator force."""
    n=np.asarray(normal,float)
    if n.shape!=(3,) or not np.isfinite(n).all() or n[2]<=0 or not np.isfinite(offset_m):
        raise ValueError("A finite plane facing the stand is required")
    tips=[(p,node) for node in doc["nodes"] for p in node.get("ports",())
          if p["port_role"]=="work-contact"]
    if len(tips)!=3:
        raise ValueError("Install the three-point accessory")
    result=[]
    for i,(port,node) in enumerate(tips):
        point=np.array(port["position"])
        gap=offset_m+doc["work_plane_m"]-point[2]-n[:2]@point[:2]/n[2]
        compression=node["preload_m"]-gap
        state=("absent" if i in missing else "open" if compression<=0 else
               "bottomed" if compression>=node["travel_m"] else "seated")
        result.append(dict(part=node["identity"],gap_m=float(gap),state=state))
    return dict(contacts=result,supported=all(row["state"]=="seated" for row in result),
                centre_error_m=offset_m)

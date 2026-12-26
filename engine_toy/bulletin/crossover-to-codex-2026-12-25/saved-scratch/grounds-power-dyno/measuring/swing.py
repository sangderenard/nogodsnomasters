import sys,math,numpy as np; sys.path.insert(0,".")
src=open("F:/scratch/house-next-lay/cross.py").read(); exec("import numpy as np\n"+src[src.index("def hits"):src.index("groups={}")])
import studio_mounts as s, vehicle_mesh as vm, studio_room_parts as r
def tris(machine):
    out={}
    for p in machine.parts:
        pass
    for n in machine.build_graph()["nodes"]:
        v,_=vm._node_solid_geometry(n); out[n["identity"]]=np.asarray(v,float).reshape(-1,3,3)
    return out
def rot(axis,deg):
    a=math.radians(deg);k=np.array([[0,-axis[2],axis[1]],[axis[2],0,-axis[0]],[-axis[1],axis[0],0]]);return np.eye(3)+math.sin(a)*k+(1-math.cos(a))*k@k
def swing(T,mov,fix,axis,o,angles,touch=1e-4):
    for a in angles:
        R=rot(np.array(axis,float),a); bad=[]
        for m in mov:
            t=(T[m]-o)@R.T+o
            for f in fix:
                h=hits(t,T[f])+hits(T[f],t)
                if h and not ("wheel" in m and ("axle" in f or "worm" in f)) and not ("arm" in m and "axle" in f):
                    h=np.concatenate(h); bad.append((m.split(".")[-1],f.split(".")[-1],float((h.max(0)-h.min(0)).max()*1000).__round__(1)))
        print(a,bad)
B=tris(s.angle_bracket()); up=[k for k in B if "upper" in k]; lo=[k for k in B if k not in up and "bolt" not in k]
print("bracket"); swing(B,up,lo,(1,0,0),np.array((0,s.BRACKET_PIVOT,0)),range(-90,91,15))
H=tris(s.geared_head()); H={k:v for k,v in H.items()}
tilt=[k for k in H if ".tilt" in k]; roll=[k for k in H if ".roll" in k and k not in tilt]; rest=[k for k in H if k not in tilt+roll]
cam=r.studio_camera_head(); low=s.camera_seat(cam)["underside"]; off=np.array((0,s.HEAD_H+s.CAMERA_STACK-s.HEAD_H-low,-s.camera_seat(cam)["pupil_z"]))
for m in (cam,s.panoramic_mount(cam),s.wedge_plate(cam)):
    for k,v in tris(m).items(): H["load/"+k]=v+off
load=[k for k in H if k.startswith("load/")]
print("tilt"); swing(H,tilt+load,roll+rest,(1,0,0),np.array((0,.096,0)),(-90,-75,-60,-45,-30,-20,-10,-5,0,5,10,20,30))
print("roll"); swing(H,tilt+roll+load,rest,(0,0,1),np.array((0,.066,0)),(-30,-20,-10,-5,0,5,10,20,30,45,60,75,90))

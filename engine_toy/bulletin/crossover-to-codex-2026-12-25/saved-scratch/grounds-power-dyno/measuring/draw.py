import sys,pickle,numpy as np; sys.path.insert(0,".")
import vehicle_mesh as vm
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
g=pickle.load(open("F:/scratch/house-next-lay/after.pkl","rb"))[0]
pos={n["identity"]:np.asarray(n["reference_position"],float) for n in g["nodes"]}
COL={"black_anodize":(.20,.21,.24),"black-nylon":(.13,.13,.14),"elastomer":(.10,.10,.10),"aluminium":(.72,.74,.77),"steel-plate":(.62,.64,.68),"brass":(.80,.62,.25),"black_felt":(.3,.1,.1)}
def color(m,name):
    m=str(m)
    for k,c in COL.items():
        if m==k: return c
    if "glass" in m: return (.35,.45,.6)
    if "diffus" in m or "frost" in m or "fabric" in m: return (.92,.92,.9)
    return (.42,.43,.46)
def soup(own):
    V,C=[],[]
    for n in g["nodes"]:
        if n["identity"].split("/")[0] not in own or n.get("render_primitive") is False or n.get("drawn_by") or n.get("in_view") is False: continue
        v=np.asarray(vm._node_solid_geometry(n)[0],float).reshape(-1,3,3); V.append(v); C.append(np.tile(color(n["material"],n["identity"]),(len(v),1)))
    for e in g["edges"]:
        if e["identity"].split("/")[0] not in own or e.get("in_view",True) is False or e.get("drawn_by"): continue
        v=np.asarray(vm._edge_tube_mesh(pos[e["a"]],pos[e["b"]],e,float(e.get("radius",.004)),12)[0],float).reshape(-1,3,3); V.append(v); C.append(np.tile(color(e.get("material"),""),(len(v),1)))
    return np.concatenate(V),np.concatenate(C)
def render(own,target,frm,span,W,H,ss=2):
    T,C=soup(own); target=np.array(target,float); f=target-np.array(frm,float); f/=np.linalg.norm(f)
    r=np.cross(f,(0,1,0)); r/=np.linalg.norm(r); u=np.cross(r,f); W*=ss;H*=ss; k=H/span
    P=np.stack([((T-target)@r)*k+W/2,-((T-target)@u)*k+H/2,(T-target)@f],-1)
    n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-15)
    n*=-np.sign(n@f)[:,None]; L=np.array(-f*.6+u*.7-r*.5); L/=np.linalg.norm(L)
    s=(.38+.62*np.clip(n@L,0,1))[:,None]*(C*.85+.12)
    im=np.ones((H,W,3))*(.95,.95,.94); z=np.full((H,W),1e9)
    for p,c in zip(P,s):
        x0,x1=max(int(p[:,0].min()),0),min(int(p[:,0].max())+2,W); y0,y1=max(int(p[:,1].min()),0),min(int(p[:,1].max())+2,H)
        if x0>=x1 or y0>=y1: continue
        X,Y=np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5); a,b,d=p
        D=(b[1]-d[1])*(a[0]-d[0])+(d[0]-b[0])*(a[1]-d[1])
        if abs(D)<1e-9: continue
        w0=((b[1]-d[1])*(X-d[0])+(d[0]-b[0])*(Y-d[1]))/D; w1=((d[1]-a[1])*(X-d[0])+(a[0]-d[0])*(Y-d[1]))/D; w2=1-w0-w1
        Z=w0*a[2]+w1*b[2]+w2*d[2]; m=(w0>=-1e-6)&(w1>=-1e-6)&(w2>=-1e-6)&(Z<z[y0:y1,x0:x1])
        z[y0:y1,x0:x1][m]=Z[m]; im[y0:y1,x0:x1][m]=c
    return im.reshape(H//ss,ss,W//ss,ss,3).mean((1,3)),(r,u,k/ss,target,W//ss,H//ss)
def label(ax,cam,p,text,xy):
    r,u,k,t,W,H=cam; p=np.array(p,float)-t; q=((p@r)*k+W/2,-(p@u)*k+H/2)
    ax.annotate(text,q,xy,fontsize=9,ha="center",arrowprops=dict(arrowstyle="-",lw=.8,color=".25"),bbox=dict(fc="white",ec=".7",lw=.5,pad=2))
cam=[c for c in ("camera_tripod","camera_geared_head","camera_panorama","camera_plate","studio_camera")]
fill=["fill_stand","fill_bracket","fill_head","fill_modifier"]
fig,ax=plt.subplots(2,2,figsize=(14,14.4),facecolor="white"); ax=ax.ravel()
eye=np.array((3.12,1.397,4.273))
im,c=render(cam,(3.12,.74,4.3),(5.4,1.7,5.6),1.65,800,800); ax[0].imshow(im); ax[0].set_title("Camera: tripod, geared head, panoramic mount")
im,c=render(cam,(3.12,1.30,4.34),(1.6,1.75,3.6),.36,800,800); ax[1].imshow(im); ax[1].set_title("The mount, from the front left")
for p,t,xy in ((eye+(0,-.005,.03),"lens clamp behind\nthe front rim",(120,60)),((3.12,1.343,4.4),"wedge plate, 1/4-20\ninto the camera",(660,560)),((3.09,1.30,4.273),"rotator, its axis\nunder the pupil",(110,360)),((3.09,1.215,4.273),"geared head",(120,620)),((3.10,1.158,4.26),"3/8-16 tripod plate",(560,740))): label(ax[1],c,p,t,xy)
im,c=render(fill,(1.35,.95,2.8),(3.6,1.5,4.6),2.0,800,800); ax[2].imshow(im); ax[2].set_title("Fill light on its stand")
f=[pos["fill_stand/light_table.tripod.mast_top"],pos["fill_bracket/angle-bracket.upper"]]
im,c=render(["key_left_stand","key_left_bracket","key_left"],pos["key_left_bracket/angle-bracket.upper"]+(0,-.05,0),pos["key_left_bracket/angle-bracket.upper"]+(-1.2,.25,.55),.46,800,800); ax[3].imshow(im); ax[3].set_title("A key light's tilting bracket")
k=pos["key_left_stand/light_table.tripod.mast_top"]
for p,t,xy in ((k,"5/8 in stud, in the lower socket",(220,700)),(k+(0,.08,0),"toothed tilt joint",(640,480)),(k+(0,.15,0),"lamp's 5/8 in spigot,\nin the upper socket",(150,330))): label(ax[3],c,p,t,xy)
for a in ax: a.axis("off")
fig.tight_layout(); fig.savefig("F:/scratch/house-next-lay/studio-mounts.png",dpi=95)

import json,sys,numpy as np,matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; from matplotlib.colors import LinearSegmentedColormap; from scipy import ndimage as nd
import walkmap as M
A=json.load(open("natural.json")); O=json.load(open("natural-objects.json")); st=json.load(open("stands.json")); OUT={r for r,x in enumerate(M.rooms) if x[0] in ("driveway","rear_path","front_path","private_garden","west_courtyard","east_courtyard","street_verge")}
C=.05; W,D=int(62/C),int(60/C); FL={"plant":(-5,-1.5),"base":(-.5,.6),"ground":(2.5,3.5),"up":(6,6.8)}
spl={k:np.zeros((D,W)) for k in FL}; room_of={k:np.full((D,W),-1) for k in FL}; best={k:np.zeros((D,W)) for k in FL}
import collections
for src,w0 in ((A["lines"],1.),(O["lines"],1.)):
    NR=collections.Counter(l[0] for l in src)
    for r,i,p,_ in src:
        p=np.array(p); d=np.hypot(*np.diff(p[:,[0,2]],axis=0).T); q=np.concatenate([p[:-1]+(p[1:]-p[:-1])*t for t in (0,1/3,2/3)]); w=np.tile(d,3)*w0/NR[r]
        for k,(a,b) in FL.items():
            m=(q[:,1]>=a)&(q[:,1]<=b)
            if m.any(): np.add.at(spl[k],(np.clip(((q[m,2]-M.Z0)/C).astype(int),0,D-1),np.clip(((q[m,0]-M.X0)/C).astype(int),0,W-1)),w[m])
free={}
for k,ys in {"plant":(-4.4,-2.1),"base":(0.,),"ground":(3.,),"up":(6.31,)}.items():
    f=np.zeros((M.D,M.W),bool)
    for y in ys: f|=M.level(y)[0]
    free[k]=f[::2,::2][:D,:W]
def smooth(a,f,s=.18):
    n=nd.gaussian_filter(a*f,s/C); m=nd.gaussian_filter(f.astype(float),s/C); return np.where(f,n/np.maximum(m,.05),0)
den={k:smooth(spl[k],free[k]) for k in FL}
def quantize(k,near,far,power=.5):
    """Spacing from traffic: d is each spot's share of the strongest; spacing = near*d**-power, never over far. Strongest first."""
    d=den[k].copy(); d[~free[k]]=0; out=[]; R=int(far/C); yy,xx=np.mgrid[-R:R+1,-R:R+1]; rr=np.hypot(xx,yy)*C; dead=d<=1e-9
    for o in np.argsort(-d,axis=None):
        j,i=divmod(int(o),W)
        if d[j,i]<=1e-9: break
        if dead[j,i]: continue
        g=min(far,near*(d[j,i]/TOP)**-power); q=int(g/C); out.append((M.X0+(i+.5)*C,M.Z0+(j+.5)*C,g))
        j0,j1,i0,i1=max(0,j-q),min(D,j+q+1),max(0,i-q),min(W,i+q+1); sub=free[k][j0:j1,i0:i1]&(rr[j0-j+R:j1-j+R,i0-i+R:i1-i+R]<=g); l,_=nd.label(sub); dead[j0:j1,i0:i1]|=l==l[j-j0,i-i0]
    return np.array(out)
allv=np.concatenate([den[k][free[k]&(den[k]>1e-9)] for k in FL]); TOP=np.percentile(allv,99.5)
print("traffic share, percentiles 5 25 50 75 95:",np.percentile(allv/TOP,[5,25,50,75,95]).round(4))
sets={}
for near,far in ((.5,4.),(.35,4.)):
    v={k:quantize(k,near,far) for k in FL}; sets[near,far]=v; g=np.concatenate([x[:,2] for x in v.values()]); print("closest %.2f m, widest %.0f m:"%(near,far),{k:len(x) for k,x in v.items()},"total",len(g),"spacing median %.2f"%np.median(g),"at widest %d%%"%(100*(g>=far-1e-6).mean()),flush=True)
PICK=(.5,4.); places={PICK:sets[PICK]}
json.dump({"near":PICK[0],"far":PICK[1],"floors":{k:v.round(3).tolist() for k,v in places[PICK].items()}},open("places-density.json","w"))
cm=LinearSegmentedColormap.from_list("h",["#10151f","#1f3a63","#2f7fa8","#7fd0b0","#fdf3c0"]); BG="#0b0e14"
view={"site":("ground",(-15,46.5,-25.5,33.5),"House and grounds"),"house":("ground",(1.8,37.6,-5.2,12.4),"Main floor"),"up":("up",(12.8,27.6,-4.1,4.9),"Upstairs"),"base":("base",(-2.3,33.1,-4.1,15.7),"Basement"),"plant":("plant",(25.6,33.1,-10.6,2),"Plant level")}
def picture(name,title,dots,points):
    fig=plt.figure(figsize=(22,20.5),facecolor=BG); gs=fig.add_gridspec(3,3,width_ratios=[2.2,1.1,.75],height_ratios=[1.75,1.05,1.1],left=.01,right=.99,top=.945,bottom=.01,wspace=.03,hspace=.09)
    pos={"site":gs[0,0:2],"plant":gs[0,2],"house":gs[1,0:3],"base":gs[2,0:2],"up":gs[2,2]}
    pos["house"]=gs[1,0:2]; pos["up"]=gs[1,2]; pos["base"]=gs[2,0:3]
    fig.suptitle(title,color="white",fontsize=23,x=.012,ha="left",y=.985)
    for v,(k,(x0,x1,z0,z1),t) in view.items():
        ax=fig.add_subplot(pos[v]); d=np.log1p(den[k]/np.percentile(den[k][den[k]>0],20)); hi=np.percentile(d[den[k]>0],99.7); img=cm(np.clip(d/hi,0,1)); img[~free[k]]=matplotlib.colors.to_rgba("#3a3f4a"); inside=nd.binary_closing(free[k],iterations=30)|free[k]; img[~inside]=matplotlib.colors.to_rgba(BG)
        ax.imshow(img,extent=(M.X0,M.X0+W*C,M.Z0+D*C,M.Z0),interpolation="bilinear"); ax.set_xlim(x0,x1); ax.set_ylim(z1,z0); ax.set_xticks([]); ax.set_yticks([]); ax.set_title(t,color="white",fontsize=17,loc="left"); ax.set_facecolor(BG); [s.set_visible(False) for s in ax.spines.values()]
        lw=.5 if v=="site" else 1.1; a,b=FL[k]
        if not points:
            for r,i,p,_ in A["lines"][:A["through"]]:
                p=np.array(p)
                if a<=p[0,1]<=b: ax.plot(p[:,0],p[:,2],color="white",lw=lw,alpha=.75)
        else: q=places[points][k]; ax.scatter(q[:,0],q[:,1],s=9 if v=="site" else 34,c="#ff9d2e",edgecolors="black",linewidths=.6,zorder=4)
        if v!="site":
            for n,(rn,fl) in enumerate(M.rooms):
                if len(fl) and a<=fl[0][1]<=b and n not in OUT:
                    f=max(fl,key=lambda s:abs(s[3]*s[8]-s[5]*s[6])); x,z=f[0]+(f[3]+f[6])/2,f[2]+(f[5]+f[8])/2
                    if x0<x<x1 and z0<z<z1: ax.text(x,z,rn.replace("_"," "),color="white",fontsize=10.5,ha="center",va="center",bbox=dict(fc=BG,ec="none",alpha=.55,pad=1.5),zorder=6)
    fig.savefig(name,dpi=100,facecolor=BG); plt.close(fig)
picture("pather-places-density.png","Places spaced by traffic: %d, from half a metre apart on the busy lines to 4 m in the quiet corners"%sum(map(len,places[PICK].values())),0,PICK)

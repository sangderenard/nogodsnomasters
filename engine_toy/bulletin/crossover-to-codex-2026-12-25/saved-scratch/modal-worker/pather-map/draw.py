import json,sys,numpy as np,matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; from matplotlib.colors import LinearSegmentedColormap; from scipy import ndimage as nd
import walkmap as M
A=json.load(open("natural.json")); O=json.load(open("natural-objects.json")); st=json.load(open("stands.json")); OUT={r for r,x in enumerate(M.rooms) if x[0] in ("driveway","rear_path","front_path","private_garden","west_courtyard","east_courtyard","street_verge")}
C=.05; W,D=int(62/C),int(60/C); FL={"plant":(-5,-1.5),"base":(-.5,.6),"ground":(2.5,3.5),"up":(6,6.8)}
spl={k:np.zeros((D,W)) for k in FL}; room_of={k:np.full((D,W),-1) for k in FL}; best={k:np.zeros((D,W)) for k in FL}
for src,w0 in ((A["lines"],1.),(O["lines"],1.)):
    for r,i,p,_ in src:
        p=np.array(p); d=np.hypot(*np.diff(p[:,[0,2]],axis=0).T); q=np.concatenate([p[:-1]+(p[1:]-p[:-1])*t for t in (0,1/3,2/3)]); w=np.tile(d,3)*w0*(4 if r in OUT and src is A["lines"] else 1)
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
def quantize(k,gap):
    """Strongest place first, then the strongest farther than gap from all kept by walking floor, till nothing is left."""
    d=den[k].copy(); d[~free[k]]=0; lab,_=nd.label(free[k]); out=[]; R=int(gap/C); yy,xx=np.mgrid[-R:R+1,-R:R+1]; disc=xx**2+yy**2<=R*R
    order=np.argsort(-d,axis=None); dead=d<=1e-9
    for o in order:
        j,i=divmod(int(o),W)
        if dead[j,i]:
            if d[j,i]<=1e-9: break
            continue
        out.append((j,i)); j0,j1,i0,i1=max(0,j-R),min(D,j+R+1),max(0,i-R),min(W,i+R+1); sub=free[k][j0:j1,i0:i1]&disc[j0-j+R:j1-j+R,i0-i+R:i1-i+R]; l,_=nd.label(sub); dead[j0:j1,i0:i1]|=l==l[j-j0,i-i0]
    return np.array([(M.X0+(i+.5)*C,M.Z0+(j+.5)*C) for j,i in out])
places={g:{k:quantize(k,g) for k in FL} for g in (1.,1.5,2.,3.)}
for g,v in places.items(): print("spacing",g,"m:",{k:len(x) for k,x in v.items()},"total",sum(map(len,v.values())))
print("floor reached by the smoothed lines",{k:"%.0f%%"%(100*(den[k]>1e-9)[free[k]].mean()) for k in FL})
json.dump({str(g):{k:v.round(2).tolist() for k,v in x.items()} for g,x in places.items()},open("places.json","w"))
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
        else: q=places[points][k]; ax.scatter(q[:,0],q[:,1],s=16 if v=="site" else 60,c="#ff9d2e",edgecolors="black",linewidths=.6,zorder=4)
        if v!="site":
            for n,(rn,fl) in enumerate(M.rooms):
                if len(fl) and a<=fl[0][1]<=b and n not in OUT:
                    f=max(fl,key=lambda s:abs(s[3]*s[8]-s[5]*s[6])); x,z=f[0]+(f[3]+f[6])/2,f[2]+(f[5]+f[8])/2
                    if x0<x<x1 and z0<z<z1: ax.text(x,z,rn.replace("_"," "),color="white",fontsize=10.5,ha="center",va="center",bbox=dict(fc=BG,ec="none",alpha=.55,pad=1.5),zorder=6)
    fig.savefig(name,dpi=100,facecolor=BG); plt.close(fig)
picture("pather-map.png","Where the pather walks: every natural line splatted and smoothed (bright = walked most), door-to-door lines in white",0,None)
picture("pather-places-2m.png","The same map quantized: %d places about 2 m apart (orange)"%sum(map(len,places[2.].values())),0,2.)

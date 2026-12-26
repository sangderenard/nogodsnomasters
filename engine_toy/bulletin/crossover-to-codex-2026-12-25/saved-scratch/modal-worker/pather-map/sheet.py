"""Pictures of the saturated run. Every floor's brightness is spread evenly over its whole range (rank of the smoothed value), so quiet corners show as well as busy doors."""
import sys,numpy as np,matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; from matplotlib.colors import LinearSegmentedColormap; from scipy import ndimage as nd
import walkmap as M
C=M.CELL; BG="#0b0e14"; cm=LinearSegmentedColormap.from_list("h",["#10151f","#1f3a63","#2f7fa8","#7fd0b0","#fdf3c0"])
LV={"plant":(0,(-4.4,-2.1)),"base":(1,(0.,)),"ground":(2,(3.,)),"up":(3,(6.31,))}
view={"site":("ground",(-15,46.5,-25.5,33.5),"House and grounds"),"house":("ground",(1.8,37.6,-5.2,12.4),"Main floor"),"up":("up",(12.8,27.6,-4.1,4.9),"Upstairs"),"base":("base",(-2.3,33.1,-4.1,15.7),"Basement"),"plant":("plant",(25.6,33.1,-10.6,2),"Plant level")}
def load(kind,k):
    i,ys=LV[k]; a=np.fromfile("%s_%d.f32"%(kind,i),"f4").reshape(M.D,M.W); f=np.zeros_like(a,bool)
    for y in ys: f|=M.level(y)[0]
    return a,f|(a>0)
def tone(a,f,window,s):
    x0,x1,z0,z1=window; i0,i1=[int(np.clip((v-M.X0)/C,0,M.W)) for v in (x0,x1)]; j0,j1=[int(np.clip((v-M.Z0)/C,0,M.D)) for v in (z0,z1)]
    a,f=a[j0:j1,i0:i1],f[j0:j1,i0:i1]; n=nd.gaussian_filter(a*f,s/C); m=nd.gaussian_filter(f.astype("f4"),s/C); d=np.where(f,n/np.maximum(m,.05),0); d=np.log(np.maximum(d,1e-12))
    v=np.sort(d[f&(a>=0)]); v=v[v>-27]; r=np.searchsorted(v,d)/max(1,len(v)); lo,hi=np.percentile(v,[.5,99.8]); lin=np.clip((d-lo)/(hi-lo),0,1)
    img=cm(np.where(f,.65*r+.35*lin,0)); img[~f]=matplotlib.colors.to_rgba("#171b23"); near=nd.binary_dilation(f,iterations=12)&~f; img[near]=matplotlib.colors.to_rgba("#3a3f4a"); return img
def draw(ax,kind,v,s,labels=True,fs=11):
    k,(x0,x1,z0,z1),t=view[v]; a,f=load(kind,k); ax.imshow(tone(a,f,(x0,x1,z0,z1),s),extent=(max(x0,M.X0),min(x1,M.X0+M.W*C),min(z1,M.Z0+M.D*C),max(z0,M.Z0)),interpolation="bilinear"); ax.set_xlim(x0,x1); ax.set_ylim(z1,z0); ax.axis("off")
    if labels:
        for n,(rn,fl) in enumerate(M.rooms):
            if len(fl) and any(abs(fl[0][1]-y)<.5 for y in LV[k][1]):
                g=max(fl,key=lambda q:abs(q[3]*q[8]-q[5]*q[6])); x,z=g[0]+(g[3]+g[6])/2,g[2]+(g[5]+g[8])/2
                if x0<x<x1 and z0<z<z1 and (v!="site" or n in (31,32,33,19,21,34)): ax.text(x,z,rn.replace("_"," "),color="white",fontsize=fs,ha="center",va="center",bbox=dict(fc=BG,ec="none",alpha=.45,pad=1.5))
def one(name,kind,v,s,px,labels=True):
    x0,x1,z0,z1=view[v][1]; w=px/100; h=w*(z1-z0)/(x1-x0); fig=plt.figure(figsize=(w,h),facecolor=BG); draw(fig.add_axes([0,0,1,1]),kind,v,s,labels,13); fig.savefig(name,dpi=100,facecolor=BG); plt.close(fig); print(name,flush=True)
if __name__=="__main__":
    tag=sys.argv[1] if len(sys.argv)>1 else "full"
    from concurrent.futures import ProcessPoolExecutor as P
    with P(5) as p:
        J=[p.submit(one,"%s-%s.png"%(tag,v),"share",v,.05,2600,True) for v in view]+[p.submit(one,"%s-grounds-bare.png"%tag,"count","site",.04,3600,False)]
        [j.result() for j in J]
    from PIL import Image,ImageDraw,ImageFont
    I={v:Image.open("%s-%s.png"%(tag,v)).convert("RGB") for v in view}; F=ImageFont.truetype("arial.ttf",44); W=3600
    def fit(v,w): i=I[v]; return i.resize((w,int(i.height*w/i.width)))
    s=fit("site",W); h=fit("house",W); b=fit("base",2050); up=fit("up",1500); pl=fit("plant",800); g=70
    row=max(b.height,up.height+g+pl.height); O=Image.new("RGB",(W,g*4+s.height+h.height+row),BG); d=ImageDraw.Draw(O)
    def put(i,x,y,t): d.text((x+10,y+10),t,font=F,fill="white"); O.paste(i,(x,y+g))
    put(s,0,0,view["site"][2]); y=g+s.height; put(h,0,y,"Main floor"); y+=g+h.height; put(b,0,y,"Basement"); put(up,2100,y,"Upstairs"); put(pl,2100,y+g+up.height,"Plant level"); O.save("%s-sheet.png"%tag); print(O.size)

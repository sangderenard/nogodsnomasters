"""Equal-solid-angle coverage measured solely from the dock scanner's recorded returns."""
import json
from pathlib import Path
import numpy as np

NX,NY = 1440,458

def bin_returns(points, grid):
    """Accumulate the closest observed surface in each direction from the hull centre."""
    x,y,z = points.reshape(-1,3).T
    r = np.sqrt(x*x+y*y+z*z)
    good = np.isfinite(r)&(r>0)
    height,width = grid.shape
    column = np.floor((np.arctan2(x[good],z[good])/(2*np.pi)+.5)*width).astype(int)%width
    row = np.clip(((y[good]/r[good]+1)*height/2).astype(int),0,height-1)
    np.minimum.at(grid,(row,column),r[good])
    return int(good.sum())


def coverage(out):
    from drone_dock_survey import pose
    info = json.loads((out/"encoders.json").read_bytes())
    cal = dict(np.load(out/"raster.npz"))
    tables = []
    with np.load(out/"fixed-timed.npz") as fixed:
        matched = len(fixed["pose_deg"])
    for name in ("fixed","turn"):
        with np.load(out/(name+"-timed.npz")) as scan:
            poses,dist = scan["pose_deg"],scan["range_m"]
            scene,wall = scan["scene_s"],scan["elapsed_s"]
        grid = np.full((NY,NX),np.inf)
        count = 0
        for i,(p,y,h) in enumerate(poses,1):
            origin,ray = pose(cal,info,p,y,h)
            count += bin_returns(origin[1]+ray[1]*dist[i-1,1,...,None],grid)
            if i in (matched,len(poses)):
                hit = np.isfinite(grid)
                occupied = int(hit.sum())
                lookup = (np.arange(NY)+.5)*2/NY-1
                belt = hit[np.abs(lookup)<=np.sin(np.radians(18.))]
                elevation = np.degrees(np.arcsin(lookup[hit.any(1)]))
                tables.append((grid.copy(),dict(mode=name,frames=i,wall_s=wall[i-1],scene_s=scene[i-1],
                      occupied=occupied,green_returns=count,bins=int(grid.size),sphere_pct=100*occupied/grid.size,
                      belt18_pct=100*belt.mean(),elevation_deg=[elevation.min(),elevation.max()])))
    return tables


def plot(out):
    import matplotlib as mpl
    mpl.use("Agg")
    import matplotlib.pyplot as plt
    tables = coverage(out)
    data = dict(bin_shape=[NY,NX],coordinates="azimuth and sin(elevation), hull centre",
             sample="532 nm geometric returns",rows=[t for _,t in tables])
    (out/"coverage.json").write_text(json.dumps(data,indent=2))
    print(json.dumps(data,indent=2))
    fig = plt.figure(figsize=(16,9.6),facecolor="#0a1421")
    white,muted,accent = "#edf5ff","#a7bace","#76e2d5"
    def text(x,y,s,size=13,c=white,**opts):
        fig.text(x,y,s,fontsize=size,color=c,**opts)
    text(.053,.936,"How much of the studio did one head see?",26,weight="bold")
    text(.054,.89,"NO CAMERA DRUM    /    532 nm returns from the hull centre    /    Equal solid angle per bin    /    Dark gaps are unobserved",13,muted)
    cmap = mpl.colormaps["viridis"].copy()
    cmap.set_bad("#142537")
    upper = max(abs(z) for _,r in tables for z in r["elevation_deg"])
    lim = np.sin(np.deg2rad(max(25.,np.ceil(upper/5)*5)))
    for i,((grid,row),title) in enumerate(zip(tables,["Fixed hull   ·   socket pans and tilts","Hull turns   ·   13 headings, same exposure budget","Hull turns   ·   120 headings, full sweep"])):
        baseline = .809-i*.247
        text(.054,baseline,title,16,weight="bold")
        text(.949,baseline,f"{row['frames']:,} rasters      {row['wall_s']:.2f} s wall      {row['scene_s']:.2f} s game      {row['sphere_pct']:.2f}% of sphere",14,accent,ha="right")
        ax = fig.add_axes([.055,baseline-.166,.894,.145])
        im=ax.imshow(np.ma.masked_invalid(grid),extent=(-180,180,-1,1),aspect="auto",interpolation="nearest",origin="lower",vmin=0,vmax=10,cmap=cmap)
        ax.set_ylim(-lim,lim)
        ax.set_yticks(np.sin(np.radians([-20,0,20])),["−20°","0°","+20°"])
        ticks = np.arange(-180,181,45)
        ax.set_xticks(ticks,[f"{v}°" if v else "0°   front" for v in ticks])
        ax.tick_params(colors=muted,labelsize=10,length=0,pad=5)
        ax.grid(color="#adcfe5",alpha=.16,lw=.6)
        for s in ax.spines.values(): s.set_visible(False)
    text(.055,.063,f"One bin spans 0.25° at the equator.  Percentages include the entire sphere.",12,muted)
    text(.055,.033,"Camera dt is 80 ms per raster.  Drive travel and settling are excluded.",12,muted)
    cax=fig.add_axes([.684,.059,.264,.013])
    cb=fig.colorbar(im,cax=cax,orientation="horizontal",ticks=[0,2,4,6,8,10],extend="max")
    cb.outline.set_visible(False)
    cb.ax.tick_params(colors=muted,labelsize=10,length=0,pad=4)
    text(.684,.088,"Distance from hull centre  /  m",11,muted)
    fig.savefig(out/"coverage.png",dpi=120)
    plt.close(fig)


if __name__=="__main__":
    import sys
    plot(Path(sys.argv[1]))

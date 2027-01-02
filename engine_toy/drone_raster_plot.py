"""Plot the measured sightlines and ranges, without rendering or filling any surfaces."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np

BG = "#0b141f"
TEXT = "#eef5fc"
MUTED = "#a4bacb"
NEW = "#ffbc57"


def plot(stage):
    def load(i):
        with np.load(stage/"frames64"/f"frame-{i:02d}.npz") as f:
            return f["direction"][0], f["range_m"][0], f["active"][0]

    frames = [load(i) for i in [*range(9),*range(10,14)]]
    d = frames[0][0]
    fwd = d.mean((0,1))
    x = d[:, -1].mean(0)-d[:,0].mean(0)
    y = d[0].mean(0)-d[-1].mean(0)
    basis = np.stack([v/np.linalg.norm(v) for v in [x,y,fwd]],1)
    nominal = np.degrees(np.arctan2((d@basis)[...,0],(d@basis)[...,2]))
    limit = max(abs(nominal.ravel()))
    fig = plt.figure(figsize=(15,6.1),facecolor=BG)
    fig.text(.041,.905,"One camera, thirteen aim directions",size=22,weight="bold",color=TEXT)
    fig.text(.041,.848,"Forward head   /   Each dot is a measured beam direction relative to centre. The drone stayed fixed.",
             color=MUTED,size=12)
    headings = ["One raster","Nine rasters","Four more rasters"]
    notes = ["812 active sites on a 32 × 32 grid","7,308 readings across a 3 × 3 sweep","3,248 new readings in amber"]
    for column,count in enumerate([1,9,13]):
        ax = fig.add_axes([.038+.325*column,.143,.268,.61],facecolor=BG)
        ax.set_aspect("equal")
        ax.set_title(headings[column],loc="left",color=TEXT,size=15,weight="bold",pad=12)
        for i,(dirs,ranges,mask) in enumerate(frames[:count]):
            v = dirs[mask]@basis
            angle = np.degrees(np.arctan2(v[:,:2],v[:,2:3]))
            new = i>=9
            ax.scatter(*angle.T,s=13 if count==1 else 2.2,color=NEW if new else "#7fdde1",
                       lw=0,alpha=.88 if (column!=2 or new) else .45)
        lim,ticks = (limit+1,[-8,0,8]) if count==1 else (28,[-16,0,16])
        ax.set(xlim=(-lim,lim),ylim=(-lim,lim))
        labels = [f"{k}°" for k in ticks]
        ax.set_xticks(ticks,labels)
        ax.set_yticks(ticks,labels)
        ax.tick_params(colors=MUTED,labelsize=10,length=0,pad=6)
        ax.set_axisbelow(True)
        ax.grid(color="#243647",lw=.7)
        for side in ax.spines.values():
            side.set_color("#304254")
        ax.text(0,-.18,notes[column],transform=ax.transAxes,color=MUTED,size=11)
    fig.savefig(stage/"raster-directions.png",dpi=125)
    plt.close(fig)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",type=Path)
    plot(parser.parse_args().stage)

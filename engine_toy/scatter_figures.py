"""Display the held-out raster readings and their measured precision."""
import json
from pathlib import Path
import sys

import numpy as np


def plate(folder):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    report = json.loads((folder/"result.json").read_text())
    with np.load(folder/"scans.npz",allow_pickle=False) as data:
        wave,held,frames = data["wavelengths_m"]*1e9,data["held"],data["watts"]
        white = data["white"].copy()
        white[:,::2] = white[:,::2,::-1]
        power = frames.mean(axis=1)
        response = np.divide(power,white,out=np.full_like(power,np.nan),where=white>0)
    colours = ["#ff786b","#7ad99f","#62b5ff","#f2b363","#b79af6"]
    names = ["Fused silica","N-BK7 crown","SF5 flint","Opal glass"]
    ink,quiet = "#eff3f7","#acbaca"
    fig = plt.figure(figsize=(15.8,10.9),facecolor="#101923")
    def text(x,y,label,size=12,c=ink,bold=False,align="left"):
        return fig.text(x,y,label,color=c,fontsize=size,fontweight="bold" if bold else "normal",
                 va="center",ha=align,fontfamily="DejaVu Sans")
    text(.043,.946,"DARK STUDIO     /     SCATTER READER                                     32 × 32     •     1,024 PACKETS PER BAND",11,"#79d9ce",True)
    text(.043,.887,"Five-band material identification",27,ink,True)
    text(.043,.841,"Simulated direct return through 3 mm of glass, relative to a white card. Each image averages 64 held-out rasters.",13,quiet)
    text(.044,.773,"SAMPLE",10,quiet,True)
    text(.809,.773,"HELD-OUT PRECISION",10,quiet,True)
    x0,dx=.204,.119
    for j,k in enumerate([4,2,1,0,3]):
        x=x0+j*dx
        text(x+.05,.773,f"{['UV','Blue','Green','Red','NIR'][j]}   {wave[k]:g} nm",11,colours[k],True,"center")
        cmap=LinearSegmentedColormap.from_list("plane",["#04080c",colours[k]])
        cmap.set_bad("#33404c")
        for i in range(len(names)):
            y=.608-i*.161
            ax=fig.add_axes([x,y,.1,.136])
            ax.imshow(response[i,k],cmap=cmap,vmin=0,vmax=1,interpolation="nearest")
            ax.set_axis_off()
            # The numeric response is integrated over valid packet power.
            text(x+.05,y+.012,f"{100*held[i,:,k].mean():.2f}%",10.5,ink,True,"center").set_bbox(
                dict(facecolor="#101923",alpha=.95,edgecolor="none",pad=2.5))
    for i,(name,score) in enumerate(zip(names,report["scores"],strict=True)):
        y=.679-i*.161
        text(.043,y+.012,name,15,ink,True)
        text(.043,y-.016,"24 reference scans",10.5,quiet)
        text(.81,y+.023,f'{score["precision"]:.1%}',19,ink,True)
        text(.81,y-.008,f'{score["correct"]} correct of {score["called"]} calls',11,quiet)
        lo,hi=score["interval95"]
        text(.81,y-.033,f'95% CI    {lo:.1%} – {hi:.1%}',11,"#79d9ce")
    text(.043,.089,"Display colours label the bands. All tiles share a 0–100% scale. Slate pixels had no white reference.",11,quiet)
    text(.043,.054,"Only five return ratios enter the match. Wilson intervals cover this four-material simulation with a fixed, calibrated optical path.",11,quiet)
    fig.savefig(folder/"raster-returns.png",dpi=120)
    plt.close(fig)


if __name__=="__main__":
    plate(Path(sys.argv[1]))

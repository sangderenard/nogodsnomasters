"""Display only the saved T4 fields and detector readings."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap


def plate(out):
    report = json.loads((out/"orders.json").read_text())
    data = np.load(out/"orders.npz")
    near = np.load(out/"near.npz")
    ink,dim,aqua,black = "#f0f6f8","#a5b7c8","#72ead1","#09131d"
    colors = ("#b28bf9","#6ab1ff","#78efae","#ff8270","#f7bd73")
    fig=plt.figure(figsize=(15.8,10.2),facecolor=black)
    def text(x,y,s,size=11,c=ink,bold=False,ha="left"):
        fig.text(x,y,s,color=c,fontsize=size,ha=ha,va="center",weight="bold" if bold else "normal")
    text(.049,.945,"DARK STUDIO     /     LIGHT TABLE                                     T4    •    WAVE OPTICS",11,aqua,True)
    text(.047,.879,"One ruling, five different splits",27,ink,True)
    text(.049,.826,"N-BK7 sinusoidal relief     /     8 µm pitch     /     467 nm peak to valley     /     8 mm to the detector     /     3 µm pixels",13,dim)
    text(.049,.760,"POWER ACROSS THE DETECTOR",10,dim,True)
    for x,s in ((.697,"+1 POSITION"),(.806,"CENTER"),(.895,"EACH ±1")):
        text(x,.760,s,10,dim,True)
    idx = data["pixel_m"]*1e3
    for j,row in enumerate(report["lines"]):
        y=.700-.071*j
        c=colors[j]
        text(.049,y,f'{row["nm"]:g} nm',12,c,True)
        ax=fig.add_axes([.124,y-.026,.535,.052],facecolor="#050b10")
        curve=data["sensor"][j]
        cm=LinearSegmentedColormap.from_list("lamp",["#040910",c,"#ffffff"])
        ax.imshow(np.broadcast_to(curve,(2,len(curve)))**.45,extent=(-1.92,1.92,0,1),cmap=cm,vmin=0,
            vmax=data["sensor"].max()**.45,aspect="auto",interpolation="nearest")
        for order in row["orders"]:
            ax.plot(order["predicted_um"]*.001,.92,"v",color="white",markersize=3.4)
        ax.set_yticks([])
        ax.set_xticks([] if j!=4 else [-1.5,-1,-.5,0,.5,1,1.5])
        ax.tick_params(colors=dim,labelsize=9,length=2)
        for s in ax.spines.values():s.set_visible(False)
        text(.697,y,f'{row["orders"][2]["observed_um"]:.2f} µm',12)
        text(.806,y,f'{100*row["orders"][1]["measured_fraction"]:.2f}%',12)
        text(.895,y,f'{100*row["orders"][2]["measured_fraction"]:.2f}%',12)
    text(.124,.348,"Position in mm      •      White ticks give the predicted positions of the three central orders",10,dim)
    text(.049,.285,"GREEN NEAR FIELD     /     TWO TALBOT LENGTHS",10,dim,True)
    ax=fig.add_axes([.049,.095,.517,.162])
    cm=LinearSegmentedColormap.from_list("carpet",["#050b10","#0b4953","#56d5ae","#fcf5c6"])
    ax.imshow(np.abs(near["near"].T)**2,origin="lower",aspect="auto",cmap=cm,
        extent=(0,near["z_m"][-1]*1e6,-32,32),interpolation="bilinear")
    ax.set_yticks([-24,0,24])
    ax.tick_params(colors=dim,labelsize=9,length=2)
    ax.set_xlabel("Distance from the glass in µm",color=dim,fontsize=10)
    ax.set_ylabel("µm",color=dim,fontsize=10)
    for s in ax.spines.values():s.set_visible(False)
    text(.602,.232,"At 532 nm the three main beams carry",13)
    total=sum(o["measured_fraction"] for o in report["lines"][2]["orders"])
    text(.601,.181,f"{total:.2%} of the light",20,aqua,True)
    text(.602,.13,"The remaining power goes to higher orders.",11,dim)
    text(.602,.094,"Display hues identify the bands. Each strip repeats",10,dim)
    text(.602,.070,"one line of pixels. Surface losses are excluded.",10,dim)
    fig.savefig(out/"grating.png",dpi=115)
    plt.close(fig)


if __name__=="__main__":
    import sys
    plate(Path(sys.argv[1]))

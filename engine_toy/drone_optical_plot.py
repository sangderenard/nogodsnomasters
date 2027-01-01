"""Native card and fibre measurements. One detector scale across both exposures."""
import numpy as np
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, PowerNorm


def plot(out):
    with np.load(out/"image-0.npz") as wide, np.load(out/"image-1.npz") as long:
        pictures = [wide["card_w"],wide["watts"][0],long["watts"][0]]
        peak = max(x.max() for x in pictures[1:])
        fig = plt.figure(figsize=(14.4,5.8),facecolor="#09161a")
        fig.text(.038,.898,"Green laser   /   Nine apertures   /   One receiver",color="#eefafa",size=21,weight="bold")
        fig.text(.039,.833,"Dark Table     •     532 nm     •     100 mm to the card     •     Native detector pixels with a shared exposure scale",
                 color="#96b9bd",size=12)
        palette = LinearSegmentedColormap.from_list("screen",["#030809","#06402d","#189342","#63ef47","#d9ffad"])
        for j,(data,title) in enumerate(zip(pictures,("Card irradiance","Wide setting","Long setting"))):
            ax = fig.add_axes([.04+.323*j,.165,.274,.56])
            ax.imshow(data,cmap=palette,interpolation="nearest",norm=PowerNorm(.45,vmin=0,vmax=peak if j else data.max()))
            ax.set_title(title,color="#eaf6f6",size=14,loc="left",pad=11)
            ax.set_xticks([])
            ax.set_yticks([])
            for spine in ax.spines.values():spine.set_edgecolor("#437078")
            text = "80 × 80 mm   /   %.3f nW"%(data.sum()*1e9) if not j else "32 × 32 sites   /   %.3f fW"%(data.sum()*1e15)
            ax.text(0,-.105,text,transform=ax.transAxes,color="#b1cdd1",fontsize=11)
        fig.text(.039,.038,"The card has its own display scale. The detected signal includes aperture losses and refraction through both glass elements.",color="#96b9bd",size=10)
        fig.savefig(out/"diffraction.png",dpi=125)
        plt.close(fig)


if __name__=="__main__":
    import sys
    plot(Path(sys.argv[1]))

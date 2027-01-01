"""Develop the five-line fixed-shutter bench receipt from saved optical data."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np


def plate(out):
    fixed = out/"fixed"
    report = json.loads((fixed/"comparison.json").read_text())
    dark,well,ink,dim,accent = "#09131e","#02070c","#f2f8fb","#a5bbca","#78e4ca"
    colors = ("#be9bff","#63b8ff","#67edaa","#ff7868","#ffb865")
    fig = plt.figure(figsize=(16.4,10.6),facecolor=dark)
    def text(x,y,message,size=11,col=ink,bold=False,ha="left"):
        fig.text(x,y,message,ha=ha,va="center",color=col,fontsize=size,weight="bold" if bold else "normal")
    def panel(x,y,field,upper,col,width=.067):
        ax = fig.add_axes([x,y-.5*width*16.4/10.6,width,width*16.4/10.6])
        cm = LinearSegmentedColormap.from_list("return",[well,col,"#fffff4"])
        ax.imshow(np.maximum(field/upper,0.)**.5,vmin=0,vmax=1,interpolation="nearest",cmap=cm,origin="lower")
        ax.set_axis_off()
    shutter, = {row["exposure_us"] for row in report}
    step, = {row["travel_nm"] for row in report}
    drive, = {row["setting"] for row in report}
    text(.040,.949,"DARK STUDIO     /     REFLECTION INTERFEROMETER                                          FIVE-LINE HEAD     •     BENCH TEST",11,accent,True)
    text(.038,.880,f"Can five wavelengths see the same {step:g} nm move?",27,ink,True)
    text(.040,.825,f"One {shutter:g} µs shutter setting    /    {drive:.0%} drive command    /    110 µm launch bore    /    420 µm N-BK7 splitter    /    3 µm detector pitch",13,dim)
    for x,s in ((.040,"SOURCE"),(.131,"AT PLATE"),(.226,"FOUR INTENSITY READINGS"),(.541,"ADMITTED"),(.637,"GHOST GAP"),(.742,"PIXELS"),(.832,"MEASURED")):
        text(x,.757,s,10,dim,True)
    for j,(row,color) in enumerate(zip(report,colors,strict=True)):
        y=.689-.119*j
        folder=fixed/"shift"/str(row["channel"])
        g=json.loads((folder/"reducer.json").read_text())
        details=json.loads((folder/"reading.json").read_text())
        text(.040,y+.013,f'{row["nm"]:g} nm',13,color,True)
        text(.040,y-.017,f'{row["source_uW"]:.1f} µW',10,dim)
        with np.load(folder/"reducer.npz") as p:
            panel(.128,y,np.abs(p["splitter"][128:384,128:384])**2,5e8,color)
        with np.load(folder/"reading.npz") as data:
            for k,frame in enumerate(data["adu"]):
                panel(.224+.071*k,y,frame[32:96,32:96]-details["black_adu"],65535.-details["black_adu"],color)
        text(.541,y+.013,f'{g["admitted"]:.1%}',14,ink,True)
        text(.541,y-.017,f'{g["exit_diameter_um"]:.1f} µm exit',10,dim)
        text(.637,y,f'{details["ghost_margin_um"]:.1f} µm',13)
        text(.742,y,f'{row["shared_pixels"]:,}',13)
        text(.832,y,f'{row["displacement_nm"]:.2f} nm',17,color,True)
    clip = sum(sum(r["clipped"]) for r in report)
    text(.040,.116,f'{clip:,} clipped pixel sites across both measurements',13,accent,True)
    text(.040,.075,"Each square spans 192 µm. The plate shows calculated T4 intensity. Four sensor crops show successive reference positions after the move.",10.5,dim)
    text(.040,.045,"Square-root display with a common scale within each group. Hues label the bands. Measurements use shared valid sites at both positions.",10.5,dim)
    fig.savefig(fixed/"five-lines.png",dpi=120)
    plt.close(fig)


def spacing_plot(out):
    trial = json.loads((out/"spacing-trial.json").read_text())
    lines = sorted({row["wave_m"] for row in trial})
    colors = ("#be9bff","#63b8ff","#67edaa","#ff7868","#ffb865")
    dark,ink,dim,accent = "#09131e","#f2f8fb","#a5bbca","#78e4ca"
    fig,axes = plt.subplots(1,2,figsize=(14.8,7.5),facecolor=dark)
    fig.subplots_adjust(left=.074,right=.966,bottom=.212,top=.704,wspace=.19)
    fig.text(.057,.926,"DARK STUDIO     /     REDUCER POSITION TEST",color=accent,size=11,weight="bold")
    fig.text(.055,.837,"More light can mean a less parallel beam",color=ink,size=26,weight="bold")
    fig.text(.058,.779,"Positive offsets move the large lens away from the negative element. The small lens and 110 µm stop stay fixed.",color=dim,size=12)
    for ax,key,mult,title in zip(axes,("admitted","opl_span_nm"),(100,1),
            ("Power through the stop  (%)","Optical path spread across the exit  (nm)"),strict=True):
        ax.set_facecolor(dark)
        ax.set_title(title,loc="left",color=ink,fontsize=13,pad=13)
        ax.grid(axis="y",lw=.6,color="#294050")
        ax.axvline(0,color=dim,ls=":",lw=.9)
        for line,color in zip(lines,colors,strict=True):
            rows = sorted([r for r in trial if r["wave_m"]==line],key=lambda r:r["offset_um"])
            xs = [r["offset_um"] for r in rows]
            ys = [mult*r[key] for r in rows]
            ax.plot(xs,ys,color=color,marker="o",ms=4.5,label=f"{line*1e9:g} nm",lw=1.8)
            idx = np.argmax(ys) if key=="admitted" else np.argmin(ys)
            ax.scatter(xs[idx],ys[idx],s=87,facecolor="none",edgecolor=color,linewidth=1.2)
        ax.set_xticks(xs)
        ax.tick_params(colors=dim,labelsize=10,length=0,pad=7)
        ax.set_xlabel("Change in lens separation  (µm)",color=dim,labelpad=9)
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.legend(*axes[0].get_legend_handles_labels(),ncol=5,frameon=False,labelcolor=ink,
               loc="lower left",bbox_to_anchor=(.052,.062),fontsize=10)
    fig.text(.06,.035,"Rings mark the highest transmission on the left and the smallest path spread on the right among the seven tested positions.",color=dim,size=10.5)
    fig.savefig(out/"spacing-trial.png",dpi=120)
    plt.close(fig)


if __name__=="__main__":
    import sys
    out = Path(sys.argv[1])
    plate(out)
    if (out/"spacing-trial.json").exists():
        spacing_plot(out)

def phase_fit_plot(out, joint=None):
    """Compare the recorded before-foil complex fields at the same optical reference."""
    out = Path(out)
    ocular = json.loads((out/"flat-1-90.json").read_text())
    fit = json.loads((out/f"train-{joint}.json").read_text()) if joint else ocular
    if joint and any(ocular[k]!=fit[k] for k in ("target_phase_rad","gap_zy_m","pitch_m","face")):
        raise ValueError("Both trials must use the same target and grid")
    if fit["goal"]!="flat" or fit["face"]!="front":
        raise ValueError("Use a flat-phase target at the entrance face")
    dark,ink,dim,accent,warm = "#09131e","#f2f8fb","#adc0cd","#78e4ca","#ffc27b"
    width = 15.5 if joint else 12.8
    fig = plt.figure(figsize=(width,7.25),facecolor=dark)
    def label(x,y,s,c=ink,size=12,bold=False):
        fig.text(x,y,s,color=c,fontsize=size,va="center",weight="bold" if bold else "normal")
    mode = "REDUCER     /     FOUR FACES + SPACING" if joint else "OCULAR     /     TWO-FACE FIT"
    label(.045,.943,"DARK STUDIO    /    T4     •     532 nm                                      "+mode,accent,11,True)
    label(.043,.872,"How flat is the wavefront at the foil?",size=24,bold=True)
    trials = [("coherent-120-0-42","Stock",warm,ocular["before"]),
              ("flat-return-shift","Ocular" if joint else "Fitted","#96baff" if joint else accent,ocular["after"])]
    if joint:
        trials.append((f"train-{joint}-shift","Joint",accent,fit["after"]))
    target = fit["target_phase_rad"]
    gap = fit["gap_m"]*1e6
    line_x = .677 if joint else .62
    line = fig.add_axes([line_x,.365,.95-line_x,.365],facecolor=dark)
    for i,(directory,name,colour,stats) in enumerate(trials):
        with np.load(out/directory/"reducer.npz") as wave:
            v = wave["axis_m"]*1e6
            e = wave["front"]
        d = np.hypot(v[:,None],v[None,:])
        err = np.angle(e*np.exp(-1j*target))
        rms = stats["phase_rms_rad"]
        x = .045+i*(.198 if joint else .27)
        size = .18 if joint else .245
        ax = fig.add_axes([x,.335,size,size*width/7.25],facecolor=dark)
        label(x,.793,f"{name}    {1000*rms:.1f} mrad RMS",colour,12,True)
        step = (v[1]-v[0])*.5
        lo,hi = v[0]-step,v[-1]+step
        im = ax.imshow(np.ma.masked_where(d>gap/2,err),origin="lower",extent=(lo,hi,lo,hi),
                       vmin=-.6,vmax=.6,cmap="coolwarm",interpolation="nearest")
        ax.set(xlim=(-gap/2,gap/2),ylim=(-gap/2,gap/2))
        ax.axis("off")
        mask = abs(v)<=gap/2
        line.plot(v[mask],err[mask,len(v)//2],color=colour,lw=1.7,label=name)
    bar = fig.colorbar(im,cax=fig.add_axes([.09,.27,.425,.019]),orientation="horizontal",extend="both")
    bar.outline.set_visible(False)
    bar.ax.tick_params(colors=dim,labelsize=9)
    label(.177,.203,"Phase error from the same target (rad)",dim,10)
    label(line_x,.793,"Through the beam center",ink,12,True)
    line.spines[:].set_visible(False)
    line.tick_params(colors=dim,labelsize=10)
    line.grid(alpha=.12)
    line.set_xlim(-gap/2,gap/2)
    low,high = line.get_ylim()
    line.set_ylim(low-.17*(high-low),high)
    line.set_xlabel("Transverse position (µm)",color=dim)
    line.set_ylabel("Phase error (rad)",color=dim)
    line.legend(loc="lower center",frameon=False,labelcolor="linecolor",ncols=len(trials))
    label(.045,.123,f'Ø {gap:.0f} µm    /    {fit["samples"]:,} samples    /    {100*fit["after"]["relative_power"]:.2f}% of original power in the disk',accent,13,True)
    label(.045,.063,"Simulation at the foil entrance. RMS uses the original intensity weights. All maps use the same phase scale.",dim,10.5)
    fig.savefig(out/(f"train-{joint}-phase.png" if joint else "phase-fit.png"),dpi=115)
    plt.close(fig)


def relief_scale_plot(out):
    """Size a relief at the target plane from the exported green fit, with no correction applied."""
    from camera_designer.glass_catalog import glass
    from diagram_fit import uniform_metrics,uniform_target
    from diagram_tuner import optics
    from drone_reducer import GREEN,pupil
    out = Path(out)
    trial = json.loads((out/"joint-flat-90.json").read_text())
    fit = trial["fit"]
    a,b = np.asarray(fit["gap_zy_m"])
    diameter = fit["gap_m"]*1e6
    if (fit["goal"]!="flat" or fit["face"]!="front" or fit["wavelength_m"]!=GREEN
            or not np.array_equal(a,-b)):
        raise ValueError("Use a centered green disk before the foil")
    def measured(settings):
        spec,lens,spacing = optics(settings)
        _,fields = pupil(GREEN,spec,lens,spacing=spacing,n=2048,dx=.1875e-6)
        u = fields["axis_m"]
        keep = abs(u)<=fit["gap_m"]/2
        return u[keep],fields["front"][np.ix_(keep,keep)]
    axis,initial = measured(fit["original"])
    new_axis,field = measured(trial["settings"])
    if not np.array_equal(axis,new_axis):
        raise ValueError("The two studies have different sampling grids")
    disk = np.hypot(axis[None,:],axis[:,None])<=fit["gap_m"]/2
    ref = initial[disk]
    target = uniform_target(ref)
    rms = uniform_metrics(field[disk],ref,target)["phase_rms_rad"]
    phase = np.angle(field*np.exp(-1j*np.angle(target[np.argmax(abs(target))])))
    coord = axis*1e6
    n = float(glass("FUSED-SILICA").n(GREEN*1e6))
    lam = GREEN*1e9
    path = -phase*lam/(2*np.pi)
    relief = path/(n-1.)
    span = np.ptp(relief[disk])
    dark,ink,dim,accent,warm = "#09131e","#f2f8fb","#adc0cd","#78e4ca","#ffc27b"
    fig = plt.figure(figsize=(12.8,6.3),facecolor=dark)
    def label(x,y,t,color=ink,size=12,bold=False):
        fig.text(x,y,t,color=color,fontsize=size,va="center",weight="bold" if bold else "normal")
    label(.044,.935,f"DARK STUDIO     /     T4     •     {lam:.0f} nm                                 CORRECTOR SIZING     /     Ø {diameter:g} µm",accent,11,True)
    label(.042,.847,"How much glass would cancel these rings?",size=23,bold=True)
    pitch = coord[1]-coord[0]
    lim = max(abs(relief[disk]))
    height = .505
    width = height*6.3/12.8
    left = fig.add_axes([.065,.237,width,height],facecolor=dark)
    edge = coord[-1]+pitch/2
    im = left.imshow(np.ma.masked_where(~disk,relief),origin="lower",extent=(-edge,edge,-edge,edge),
                     vmin=-lim,vmax=lim,cmap="coolwarm",interpolation="nearest")
    left.axis("off")
    label(.068,.19,"Equivalent silica relief (nm)",dim,10.5)
    bar = fig.colorbar(im,cax=fig.add_axes([.337,.258,.012,.46]))
    bar.outline.set_visible(False)
    bar.ax.tick_params(colors=dim,labelsize=9)
    ax = fig.add_axes([.472,.317,.47,.408],facecolor=dark)
    mid = np.argmin(abs(coord))
    z = relief[mid:,mid]
    u = coord[mid:]
    ax.axhline(0,color=dim,alpha=.47,lw=.8)
    ax.plot(u,z,color=accent,lw=1.9)
    ax.fill_between(u,0,z,color=accent,alpha=.09)
    ax.spines[:].set_visible(False)
    ax.tick_params(colors=dim,labelsize=10)
    ax.set_xlim(0,diameter/2)
    ax.set_xlabel("Radius from the beam axis (µm)",color=dim)
    ax.set_ylabel("Thickness change (nm)",color=dim)
    ax.grid(alpha=.12)
    label(.471,.187,f"{span:.1f} nm peak to valley    /    {rms*lam/(2*np.pi):.2f} nm RMS optical path error",warm,12,True)
    label(.044,.100,f"Fused silica in air, n = {n:.5f} at {lam:.0f} nm. Normal incidence at the foil entrance. Positive values add optical path.",ink,10.5)
    label(.044,.052,"Sizing estimate only. The substrate, standoff and return pass still need a wave solve. Height uses the original phase reference.",dim,10.5)
    fig.savefig(out/"joint-relief-scale.png",dpi=110)
    plt.close(fig)

def cartridge_plot(out):
    """Compare the pupil maps to mounting errors on the powered green head."""
    out = Path(out)
    read = lambda name:json.loads((out/name).read_text())
    rolls = read("reader-rolls.json")
    green, = (row for row in read("relief-verification.json") if row["index"]==1 and row["n"]==2048)
    dark,ink,dim,accent,warm = "#08131f","#f2f8fb","#a5bbca","#78e4ca","#ffb565"
    fig = plt.figure(figsize=(14,7.2),facecolor=dark)
    def label(x,y,s,size=11,c=ink,bold=False,ha="left"):
        fig.text(x,y,s,ha=ha,va="center",color=c,fontsize=size,weight="bold" if bold else "normal")
    label(.045,.929,"DARK STUDIO     /     GREEN HEAD    •    532 nm",11,accent,True)
    label(.045,.85,"How much play can the cartridge take?",23,ink,True)
    label(.045,.75,"Phase at the foil    /    90 µm pupil",13,ink,True)
    label(.627,.75,"Mounting trials    /    mean RMS phase",13,ink,True)
    cm = LinearSegmentedColormap.from_list("signed",["#499cfa","#09202d",warm])
    for i,(name,title) in enumerate([("flat","Flat witness"),("smooth","Smooth relief"),("steps","16 levels")]):
        x = .044+.181*i
        ax = fig.add_axes([x,.377,.157,.31])
        with np.load(out/("relief-field-"+name+".npz")) as data:
            a = data["axis_um"]
            phase = np.where(np.hypot(a[:,None],a[None,:])<=45,data["phase"]*1e3,np.nan)
        im = ax.imshow(phase,cmap=cm,vmin=-420,vmax=420,origin="lower",interpolation="nearest")
        ax.set_axis_off()
        label(x+.078,.336,title,11,dim,False,"center")
        label(x+.078,.292,f"{green[name]['phase_rms_rad']*1000:.1f} mrad",15,ink,True,"center")
    bar = fig.colorbar(im,cax=fig.add_axes([.079,.215,.446,.015]),orientation="horizontal",ticks=[-420,0,420])
    bar.ax.tick_params(colors=dim,length=0,pad=5,labelsize=9)
    bar.outline.set_visible(False)
    label(.305,.141,"Signed phase relative to the flat witness mean  (mrad)",10,dim,ha="center")
    ax = fig.add_axes([.66,.295,.287,.38],facecolor=dark)
    x = sorted({r["tolerance_um"] for r in rolls})
    for sigma,c in ((2,accent),(10,warm)):
        for state,line in (("before","--"),("after","-")):
            y = [np.mean([r[state]["mrad"] for r in rolls if r["tolerance_um"]==t and r["figure_nm"]==sigma]) for t in x]
            ax.plot(x,y,color=c,ls=line,marker="o",lw=2,markersize=5,markerfacecolor=c if state=="after" else dark)
    ax.set(xticks=x,xticklabels=[f"{t:g} µm" for t in x],ylim=(20,85),yticks=[20,40,60,80])
    ax.tick_params(colors=dim,length=0,pad=8)
    ax.spines[:].set_visible(False)
    ax.grid(axis="y",alpha=.15)
    ax.set_ylabel("mrad",color=dim)
    label(.80,.211,"Maximum seating offset",10,dim,ha="center")
    label(.639,.15,"2 nm σ",10,accent,True)
    label(.71,.15,"10 nm σ",10,warm,True)
    label(.788,.15,"Dashed = seated    Solid = aligned",9,dim)
    label(.045,.055,"T4 simulation   •   Uncoated pupil maps   /   MgF₂ on both faces for the mounting trials   •   Four paired surface draws per condition",10,dim)
    fig.savefig(out/"cartridge-test.png",dpi=125)
    plt.close(fig)

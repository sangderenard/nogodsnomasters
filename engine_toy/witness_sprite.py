"""Rasterize the exposed triangles of a Dark Studio thermal shell. No invented damage."""
from io import BytesIO
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont


def frames(trial):
    from matplotlib.tri import Triangulation
    radius=float(trial["radius_m"])
    x,y,z=np.asarray(trial["vertices_m"]).T/radius
    faces=trial["triangles"]
    faces=faces[x[faces].max(1)<1.e-9]
    mesh=Triangulation(z,y,faces)
    size=352
    u,v=np.meshgrid(np.linspace(-1,1,size),np.linspace(1,-1,size))
    ix=mesh.get_trifinder()(u,v)
    ok=ix>=0
    a,b,c=faces[ix[ok]].T
    def area(a,b):
        return (z[a]-u[ok])*(y[b]-v[ok])-(y[a]-v[ok])*(z[b]-u[ok])
    bary=np.array([area(b,c),area(c,a),area(a,b)])
    bary/=bary.sum(0)
    ramp=np.array([[16,43,63],[22,114,146],[40,194,186],[249,205,87],[255,102,55],[255,247,189]])
    def colour(t):
        return np.stack([np.interp(t,np.linspace(0,1,len(ramp)),band) for band in ramp.T],axis=-1)
    def font(size,bold=False):
        for name in (("segoeuib.ttf" if bold else "segoeui.ttf"),"DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(name,size)
            except OSError:
                pass
        return ImageFont.load_default()
    small,regular,large=font(15),font(18,True),font(27,True)
    bg=(8,17,26)
    light=(225,240,243)
    dim=(149,182,199)
    aqua=(95,234,211)
    base=Image.new("RGB",(654,468),bg)
    pen=ImageDraw.Draw(base)
    pen.text((21,12),"Balloon  /  surface temperature rise",font=large,fill=light)
    pen.text((22,53),f'{trial["stretch"]:.2f}× stretch    ·    {trial["thickness_m"]*1e6:.1f} µm wall    ·    {trial["absorbed_j"]*1e6:g} µJ absorbed',font=small,fill=dim)
    pen.polygon([(192,433),(209,433),(207,440),(222,457),(180,457),(194,440)],fill=(22,58,78))
    times=np.asarray(trial["seconds"])
    rise=trial["temperature_rise_k"]
    peak=float(np.max(rise))
    norm=peak or 1.
    line=[(410+216*t/times[-1],331-67*h/norm) for t,h in zip(times,rise.max(1))]
    pen.line([(410,259),(410,331),(626,331)],fill=(81,105,128))
    pen.line(line,fill=(48,91,112),width=2)
    bar=colour(np.linspace(0,1,217))
    base.paste(Image.fromarray(np.uint8(np.repeat(bar[None],10,axis=0))),(410,368))
    pen.text((410,381),"0",font=small,fill=dim)
    pen.text((626,381),f"{peak*1000:.2f} mK",anchor="ra",font=small,fill=dim)
    pen.text((410,420),"Failure   "+trial["failure"]["status"],font=small,fill=dim)
    pen.text((410,224),"Peak over time",font=small,fill=dim)
    pen.text((410,332),"0",font=small,fill=dim)
    pen.text((626,332),f"{times[-1]*1e3:g} ms",font=small,fill=dim,anchor="ra")
    pen.text((410,182),f'{np.count_nonzero(trial["weights"])} weighted hits',font=small,fill=dim)
    for j,(t,field) in enumerate(zip(times,rise)):
        im=base.copy()
        surface=np.full((size,size,3),bg,dtype="uint8")
        value=(field[[a,b,c]]*bary).sum(0)/norm
        surface[ok]=colour(value)
        im.paste(Image.fromarray(surface),(24,84))
        d=ImageDraw.Draw(im)
        d.ellipse((24,84,375,435),outline=(62,114,141),width=1)
        on=0<t<=trial["exposure_s"]
        state="EXPOSURE" if on else "DIFFUSION" if t else "READY"
        d.text((410,89),state,font=regular,fill=(255,197,98) if on else aqua)
        d.text((626,89),f"{1000*t:.1f} ms",font=small,fill=light,anchor="ra")
        d.text((410,122),f"+{field.max()*1e3:.3f} mK",font=large,fill=light)
        if j:
            d.line(line[:j+1],fill=aqua,width=2)
        q,w=line[j]
        d.ellipse((q-3,w-3,q+3,w+3),fill=light)
        yield im


def animation(trial,folder=None):
    images=list(frames(trial))
    durations=[max(20,round(dt*1200)*10) for dt in np.diff(trial["seconds"])]+[680]
    out=BytesIO()
    images[0].save(out,format="GIF",save_all=True,append_images=images[1:],duration=durations,loop=0)
    if folder is not None:
        folder=Path(folder)
        (folder/"balloon.gif").write_bytes(out.getvalue())
        w,h=images[0].size
        strip=Image.new("RGB",(6*w,((len(images)+5)//6)*h),(8,17,26))
        for i,im in enumerate(images):
            strip.paste(im,((i%6)*w,(i//6)*h))
        strip.save(folder/"balloon-sprites.png")
        images[int(np.argmax(trial["temperature_rise_k"].max(1)))].save(folder/"balloon-peak.png")
    return out.getvalue()


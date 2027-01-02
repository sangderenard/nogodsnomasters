"""Compare measured wide-end stops on the same Dark Table, at a fixed target range."""
from drone_optical_bench import setup,bodies,field,ExitStack,z,np
from pathlib import Path
import sys,json


def qualify(rows):
    # Explicit engineering tests for this 32-site diameter detector.
    # Contiguous field only. Reject a folded-back image or a broken band.
    angle,height,blur,captured,count,_ = rows.T
    projected = count*np.cos(np.radians(angle))/count[0]
    ok = (captured>=.8)&(blur<=2*z.IMAGE/z.SIDE)&(projected>=.10)
    ok[1:] &= (np.diff(angle)==2)&(np.diff(height)>0)
    end = int(np.cumprod(ok).sum())-1
    return dict(half_deg=float(angle[end]),rms_pixels=float(blur[end]*z.SIDE/(2*z.IMAGE)),
                projected=float(projected[end]),landed=float(captured[end]),
                image_radius_mm=float(height[end]*1000))


def run(out):
    specs = []
    for gap in (.0045,.0048,.0043,.00465,.0051,.0040):
        doc = setup(.42,wide=gap)
        with ExitStack() as stack:
            optics = bodies(doc,stack)
            focus,rows = field(doc,optics,.42,532e-9)
            result = dict(gap_mm=gap*1000,focus_mm=focus*1000,**qualify(rows))
            np.savez(out/f"wide-{round(gap*1e6)}.npz",rows=rows,focus_m=focus,gap_m=gap)
            print(result,flush=True)
            specs.append(result)
            (out/"wide.json").write_text(json.dumps(specs,indent=2))


if __name__=="__main__":
    run(Path(sys.argv[1]))

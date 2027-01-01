"""SiO2 insert for the reducer. Lengths on the drawing are µm, departures are nm.

A shape-preserving piecewise cubic has no hidden reversals between its sites.
The smooth and etched drawings share a datum, never an adjustable phase offset.
"""
from dataclasses import dataclass
from functools import cached_property
import numpy as np
from scipy.interpolate import PchipInterpolator
from camera_designer import volume_march as vm, wave_t4_calibrations as wave
from drone_coatings import film_port

UM = 1e-6
GLASS = "FUSED-SILICA"
CLEAR = 60                 # radius, under the 120 µm snoot
RIM = 85                   # disk radius
TRAVEL = 4                 # radial float before locking the retainer, µm
POCKET = RIM+TRAVEL
THICKNESS = 50             # flat carrier
GAP = 5                    # nominal air space to launch foil
SITE = 2                   # design pitch, twice the ~1 µm grayscale writing feature
LAND = 1                   # conservative end of 0.5–1 µm etched minimum feature range
COUNT = CLEAR//SITE
MOVABLE_SITES = (CLEAR-TRAVEL)//SITE
LEVELS = 16
# These are design choices for the blank, not a statement about etch accuracy.
STOCK_NM = 300
GRAYSCALE = "https://www.iof.fraunhofer.de/content/dam/iof/en/documents/pb/grayscale-lithography-fraunhofer-iof.pdf"
ETCH = "https://focuslight.com/product/micro-optics-component/etched-micro-optics/diffractive-optics/"


@dataclass(frozen=True)
class Relief:
    heights_nm: tuple = (0.,)*COUNT
    form: str = "smooth"
    front: tuple = ()
    rear: tuple = ()
    shift_um: tuple = (0.,0.)  # transverse Y,Z in the seat
    serial: str = ""

    def __post_init__(self):
        h = np.asarray(self.heights_nm,float)
        if len(self.shift_um)!=2 or not np.isfinite(self.shift_um).all() or np.hypot(*self.shift_um)>TRAVEL:
            raise ValueError("Cartridge center exceeds the counterbore travel")
        if any(self.shift_um) and any(self.heights_nm[MOVABLE_SITES:]):
            raise ValueError("The clear relief must leave the movable seating land flat")
        if sum(t for _,t in self.rear)+STOCK_NM>=GAP*1000:
            raise ValueError("The rear coating reaches the launch foil")
        if (self.form not in ("smooth","steps") or h.shape!=(COUNT,) or
                not np.isfinite(h).all() or np.max(abs(h))>STOCK_NM):
            raise ValueError(f"Use {COUNT} finite heights within ±{STOCK_NM} nm on the silica blank")
        # Check the exact worst slope over *each* segment, including internal extrema.
        # The normal-incidence forward model needs a transmitting exit, even in the UV.
        index = float(vm.glass(GLASS).index(np.array([365e-9]))[0])
        if self.form=="smooth" and self.max_slope >= 1/np.sqrt(index*index-1):
            raise ValueError("Profile reaches total internal reflection for an axial ray")

    @cached_property
    def spline(self):
        # Reflect at zero to make the radial derivative continuous on axis.
        # The zero-height seating land enforces a horizontal outside tangent.
        h = self.heights_nm
        return PchipInterpolator(np.arange(-1,COUNT+2)*SITE,[h[1],*h,0.,0.],extrapolate=False)

    @cached_property
    def max_slope(self):
        a,b,c,_ = self.spline.c[:,1:-1]
        end = (3*a*SITE+2*b)*SITE+c
        vertex = np.divide(-b,3*a,out=np.zeros_like(a),where=a!=0).clip(0,SITE)
        middle = (3*a*vertex+2*b)*vertex+c
        return float(np.max(np.abs([c,end,middle]))*1e-3)

    @cached_property
    def terraces(self):
        # Uniform-depth multilevel etch, sampled on complete annuli. Quantize once.
        h = self.spline(np.arange(0,CLEAR,LAND)+LAND/2)
        lo,hi = min(0.,h.min()),max(0.,h.max())
        # Include the uncut peripheral datum among the available levels.
        if hi==lo:
            return np.zeros_like(h)
        below = int(np.clip(round(-lo*(LEVELS-1)/(hi-lo)),int(lo<0),LEVELS-1-int(hi>0)))
        step = max(-lo/max(1,below),hi/max(1,LEVELS-1-below))
        return np.clip(np.rint(h/step),-below,LEVELS-1-below)*step

    def height_nm(self,r_um):
        r = np.abs(np.asarray(r_um,float))
        if self.form=="steps":
            return np.where(r<CLEAR,self.terraces[np.minimum((r/LAND).astype(int),len(self.terraces)-1)],0.)
        return self.spline(np.minimum(r,CLEAR))

    def drawing(self):
        row = dict(form=self.form,glass=GLASS,heights_nm=list(self.heights_nm),
                   site_um=SITE,clear_radius_um=CLEAR,rim_radius_um=RIM,carrier_um=THICKNESS,
                   shift_um=list(self.shift_um),serial=self.serial,front=list(self.front),rear=list(self.rear),
                   gap_um=GAP,stock_nm=STOCK_NM,qualification="geometry only, glass transfer unverified")
        if self.form=="steps":
            h = self.terraces
            edges = np.r_[0,np.flatnonzero(np.diff(h))+1,len(h)]
            return dict(row,source=ETCH,levels=len(np.unique(np.r_[h,0.])),land_um=LAND,
                        narrowest_land_um=int(min(np.diff(edges))*LAND),terraces_nm=h.tolist(),
                        span_nm=float(np.ptp(np.r_[h,0.])))
        a,b,_,_ = self.spline.c[:,1:-1]
        # R >= 1 / max|sag''|. Also bounds the circumferential curvature
        # since sag'(0)=0. This is a sufficient tool-radius check, not equality.
        curvature = float(np.max(abs(np.r_[2*b,6*a*SITE+2*b]))*1e-3)
        return dict(row,source=GRAYSCALE,span_nm=float(np.ptp([*self.heights_nm,0.])),
                    max_slope=self.max_slope,angle_deg=float(np.degrees(np.arctan(self.max_slope))),
                    radius_floor_um=1/curvature if curvature else None,
                    coefficients_nm=self.spline.c[:,1:-1].T.tolist())

    def section(self):
        # A lathe section (axial coordinate, radius), both relative to the rear datum.
        points = [(-THICKNESS,0.),(-THICKNESS,RIM),(0.,RIM),(0.,CLEAR)]
        if self.form=="steps":
            for i in range(len(self.terraces)-1,-1,-1):
                height = float(self.terraces[i])*.001
                if height!=points[-1][0]:
                    points.append((height,(i+1)*LAND))
                if not i or self.terraces[i-1]!=self.terraces[i]:
                    points.append((height,i*LAND))
        elif any(self.heights_nm):
            r = np.arange(CLEAR*4-1,-1,-1)*.25
            points.extend(zip(self.height_nm(r)*.001,r))
        else:
            points.append((0.,0.))
        return [(float(x*UM),float(r*UM)) for x,r in points]


def through_carrier(field,lam,dx,plate):
    """First transmitted beam, power-normalized Fresnel at both nominal planes.
    The T4 step in silica includes the absolute carrier phase and diffraction.
    """
    index = float(vm.glass(GLASS).index(np.array([lam]))[0])
    into,front = film_port(plate.front,lam,1.,index)
    out,rear = film_port(plate.rear,lam,index,1.)
    return wave.propagate(field*into,dx,THICKNESS*UM,[lam/index])[0]*out,dict(front=front,rear=rear)


def through_relief(plate,carrier,rho,lam,dx):
    """Thin relief approximation on the exit plane. Signed departures replace air."""
    index = float(vm.glass(GLASS).index(np.array([lam]))[0])
    shift = 2*np.pi*(index-1)*1e-9/lam
    field = carrier.copy()
    inside = rho<CLEAR*UM
    field[inside] *= np.exp(1j*shift*plate.height_nm(rho[inside]/UM))
    return wave.propagate(field,dx,GAP*UM,[lam])[0]

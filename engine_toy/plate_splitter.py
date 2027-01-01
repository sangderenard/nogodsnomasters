"""A bare parallel plate. Native power-normalised Jones interfaces on both faces.

A finite beam sees displaced siblings. Never sum the powers of overlapping
coherent siblings, or quietly treat a bare substrate as a 50/50 coating.
"""
from dataclasses import dataclass
import numpy as np

X,Y,Z = np.eye(3)
NORMAL = (X-Z)/np.sqrt(2.)
ALONG = (X+Z)/np.sqrt(2.)


@dataclass(frozen=True)
class Plate:
    thickness_m: float = .00030
    half_width_m: float = .00064
    half_height_m: float = .00060
    glass: str = "N-BK7"

    def __post_init__(self):
        if not all(np.isfinite(x) and x>0 for x in
                   (self.thickness_m,self.half_width_m,self.half_height_m)):
            raise ValueError("Non-positive or non-finite plate dimension")

    def surfaces(self,wavelength_m,direction=X,normal=NORMAL):
        from camera_designer.volume_march import glass
        from camera_software.complex_optical_operators import dielectric_interface
        if not np.isfinite(wavelength_m) or wavelength_m<=0:
            raise ValueError("Invalid laser wavelength")
        n = float(glass(self.glass).index(np.array([wavelength_m]))[0])
        direction = np.asarray(direction)/np.linalg.norm(direction)
        normal = np.asarray(normal)/np.linalg.norm(normal)
        front = dielectric_interface(direction,normal,1.,n)
        inside = front.transmitted_direction
        back = dielectric_interface(inside,normal,n,1.)
        chord = self.thickness_m/back.cos_incident
        return n,front,back,chord

    def measure(self,wavelength_m):
        n,front,back,chord = self.surfaces(wavelength_m)
        first = front.transmitted_direction*chord
        second = first+back.reflected_direction*chord
        r = np.abs(front.reflection.matrix.diagonal())**2
        t = np.abs(front.transmission.matrix.diagonal()*back.transmission.matrix.diagonal())**2
        ghost = np.abs(front.transmission.matrix.diagonal()*back.reflection.matrix.diagonal()
                       *back.transmission.matrix.diagonal())**2
        # Unresolved higher orders remain in the plate after two interfaces and one return.
        residual = np.abs(front.transmission.matrix.diagonal()*back.reflection.matrix.diagonal()**2)**2
        return dict(wavelength_nm=wavelength_m*1e9,index=n,shift_m=-first[2],
                    secondary_offset_m=second[0],clear_to_edge_m=self.half_width_m-abs(second@ALONG),
                    primary_sp=r.tolist(),through_sp=t.tolist(),secondary_sp=ghost.tolist(),
                    residual_sp=residual.tolist())

    def mount(self,machine,pole,parent,*,rotation=np.eye(3)):
        from connector_bin import _box
        from light_table_parts import _contact, _port, _context
        basis = np.stack([-ALONG,Y,NORMAL])@rotation.T
        def fix(part):
            machine.parts.append(part)
            machine.lines.append(_contact(part.identity+".seat",parent.identity,part.identity))
            return part
        centre = pole+rotation@(self.thickness_m/2*NORMAL)
        for sign in (-1,1):
            at = centre+rotation@(sign*(self.half_width_m+.0001)*ALONG-.00012*Y)
            fix(_box(machine.identity+".clip"+str(sign),at,(.0001,self.half_height_m-.00002,
                 self.thickness_m/2+.00004),basis,"brass",role="splitter-clip"))
        optic = dict(form="plate-beamsplitter",glass=self.glass,vertex_m=pole.tolist(),
                     center_m=centre.tolist(),axis=(rotation@NORMAL).tolist(),
                     thickness_m=self.thickness_m,clear_width_m=2*self.half_width_m,
                     clear_height_m=2*self.half_height_m,coating="bare")
        glass = fix(_box(machine.identity+".plate",centre,(self.half_width_m,self.half_height_m,
            self.thickness_m/2),basis,self.glass,role="pickoff-plate",optic=optic,
            thickness_m=self.thickness_m,mass_kg=4*self.half_width_m*self.half_height_m*self.thickness_m*2510))
        _context(glass,centre,np.linalg.norm(glass.half_extent_m),kind="geometric",role="beamsplitter")
        for name,axis in (("incident",-X),("sample",Z),("reference",X),("mixed",-Z)):
            _port(glass,name,"optical-aperture",pole+rotation@axis*self.half_width_m,rotation@axis,
                  min(self.half_width_m,self.half_height_m)/2,mating=False,role="beam-"+name)
        return glass


def plate_beamsplitter():
    from connector_bin import _box
    from light_table_parts import _machine, _port, DOWN
    from light_table_scene import yaw
    m = _machine("plate-beamsplitter","Uncoated pickoff","Four ports and two polished N-BK7 faces.")
    base = _box(m.identity+".base",.0024*Y,(.004,.0024,.004),np.eye(3),
                "black_anodize",role="plate-mount")
    _port(base,"foot","structural-mount",np.zeros(3),DOWN,.004,role="ground-anchor")
    m.parts.append(base)
    Plate().mount(m,.0055*Y,base,rotation=np.asarray(yaw(-np.pi/2)))
    return m

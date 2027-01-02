"""Twin ball-objective Michelson cartridge and Dark Studio calibration fixture.

The bench opens the barrel and couples a programmed collimated source to the
same injection stop. In the socket the source is a fibre ferrule. Dimensions
in metres. Positions in the bench solver are relative to the splitter pole.
"""
from dataclasses import dataclass, replace
from pathlib import Path
import numpy as np

from connector_bin import _box, _lathe
from light_table_parts import _machine, _port, optical_block
from light_table_scene import Placement, compose_programmed_lasers, yaw
from scatter_cluster import X, Y, Z, _seat
from drone_micro import ACTIVE, READOUT, PITCH, BALL, WAVE, z, vm
from camera_software.complex_optical_operators import dielectric_interface
import optical_bench_parts as bench

UM = 1.e-6
from plate_splitter import Plate, NORMAL


@dataclass(frozen=True)
class Design:
    arm: float = 2400*UM   # front of splitter to outer pole of either ball
    plate: float = 300*UM
    stop: float = 55*UM
    foil: float = 15*UM
    gap: float = 230*UM
    flat: float = 200*UM
    input_at: float = 1700*UM
    sensor_at: float = 3871*UM
    sample_step: float = 42.e-9
    snoot_bore_m: float = 0.

    def __post_init__(self):
        if not (0 < self.stop < BALL and self.foil < self.gap and
                self.arm > 2*BALL+1.e-3 and self.arm+self.gap+self.flat < .0033 and
                np.isfinite(self.snoot_bore_m) and self.snoot_bore_m>=0 and
                0 < self.plate < .0005 and 0 < self.foil and self.flat>0):
            raise ValueError("Invalid objective, reference or splitter clearance")


# Wider incident field after the two-asphere reducer. Keep the original
# 300 µm single-source control reproducible alongside this build.
WHEEL_HEAD = Design(plate=420*UM)


def split(wavelength, spec):
    """First glass interface is both pickoff and combiner. Bare s polarisation."""
    n,front,back,chord = Plate(spec.plate).surfaces(wavelength)
    offset = -chord*front.transmitted_direction[2]
    return n,front,back,chord,offset


def cartridge(spec=Design(), *, open_bench=False, metrology=False, reducer_seat=False):
    m = _machine("micro-phase","Twin ball interferometer",
                 "Removable common-source reflection head with a piezo reference.")
    pole = (z.FRONT-spec.arm)*Z
    offset = split(WAVE,spec)[-1]
    tube = None if open_bench else z.housing(m,metrology,.00414)[0]
    def box(key,at,half,material,role,parent,axes=np.eye(3),**attrs):
        return _seat(m,_box("phase."+key,pole+at,half,axes,material,role=role,**attrs),parent)
    # The injection-side end must stop short of the reducer's tapered throat.
    # Keep the full-length sled on the fibre version and the original bench control.
    left = -.0025 if reducer_seat else -.00345
    right = .00345
    shoe = box("sled",(left+right)/2*X-850*UM*Y-.0006*Z,
               ((right-left)/2,.00015,.0030),"black_anodize","optical-sled",tube)
    Plate(spec.plate).mount(m,pole,shoe)
    def ring(key,at,axis,inner,outer,depth,role,parent):
        return _seat(m,_lathe("phase."+key,pole+at,axis,[(0,inner),(0,outer),
            (depth,outer),(depth,inner),(0,inner)],"blackened_steel",role=role,
            aperture_m=inner,thickness_m=depth,segments=96),parent)
    ring("inject",-spec.input_at*X,X,spec.stop,.00070,spec.foil,"launch-stop",shoe)
    if not open_bench:
        # An optical input. The ferrule does not claim to generate laser light.
        ferrule = ring("feed",-.0034*X,X,.00023,.00070,.0034-spec.input_at,"illumination-ferrule",shoe)
        _port(ferrule,"light","optical-source",pole-.0034*X,-X,.00023,
              mating=False,role="collimated-input")
    t = np.linspace(-1.,1.,513 if metrology else 81)
    # The Studio drops triangles below its minimum area. Use uniformly
    # spaced latitudes on the display shell and pole refinement for metrology.
    a = np.pi/2*(1+(np.sin(t*np.pi/2) if metrology else t))
    profile = np.column_stack([BALL*(1-np.cos(a)),BALL*np.sin(a)])
    profile[[0,-1],1]=0.  # Both poles are single vertices, including after placement.
    for label,axis,base in (("sample",Z,np.zeros(3)),("reference",X,-offset*Z)):
        front = base+spec.arm*axis
        holder = ring(label+"-cell",front-.00070*axis,axis,BALL,.00070,.00040,label+"-cell",shoe)
        role = "receiver-objective" if label=="sample" else "reference-objective"
        _seat(m,_lathe("phase."+label,pole+front,-axis,profile,"N-BK7",role=role,
            segments=192 if metrology else 64,optic=dict(vertex_m=(pole+front).tolist(),
            axis=axis.tolist(),radius_front_m=BALL,radius_back_m=-BALL,thickness_m=2*BALL)),holder)
        # Each front foil has its own collar. A rear stop rejects the second plate reflection.
        ring(label+"-nose",front-.00030*axis,axis,.00047,.00070,.00030,label+"-collar",holder)
        ring(label+"-foil",front,axis,spec.stop,.00070,spec.foil,
             "receiver-stop" if label=="sample" else "reference-stop",holder)
        ring(label+"-rear",front-(2*BALL+spec.foil)*axis,axis,.000095,.00070,spec.foil,
             label+"-baffle",holder)
    # Use the table flexure's real drive contract on the moving reference.
    deck, = (p for p in bench.piezo_stage().parts if p.part_role=="piezo-deck")
    at = (spec.arm+spec.gap+spec.flat/2)*X-offset*Z
    actuator = box("stack",at+(.00028+spec.flat/2)*X,(.00028,.00070,.00058),
                   "black_anodize","reference-flexure",shoe)
    box("reference-flat",at,(spec.flat/2,.00055,.00052),"N-BK7","reference-flat",
        actuator,**{k:deck.attributes[k] for k in ("joint","piezo_drive")})
    eye = -spec.sensor_at*Z+offset*X
    back = box("readout",eye-.00045*Z,(.0025,.0015,.00025),"fr4-laminate","sensor-board",shoe)
    sensor = box("chip",eye-.00010*Z,(*(.5*PITCH*ACTIVE),.00010),"blackened_steel",
        "optical-detector",back,sensor=dict(face_normal=Z.tolist(),tangent=(-X).tolist(),
        array=ACTIVE.tolist(),readout=READOUT.tolist(),pitch_m=PITCH),
        image_distance_m=spec.arm+spec.sensor_at)
    _port(sensor,"face","optical-sensor",pole+eye,Z,float(PITCH*ACTIVE[1]/2),mating=False,role="sensor-face")
    # Pass the centred primary, stop plate ghosts before the active silicon.
    ring("field",eye+.00018*Z,Z,.000139,.00070,.00010,"field-stop",back)
    return m


def fixture(spec=Design(), *, metrology=True, profile="laser_532nm_green", source_index=None, reducer_spacing_m=None, reducer_design=None):
    from dark_studio_bench import dark_studio_bench_placements
    from light_table_parts import laser_module
    stock,floor,deck,height = dark_studio_bench_placements()
    named = {p.name:p for p in stock}
    bx,_,bz = named["breadboard"].at_m
    origin = np.array([bx,height,bz-.15])
    # External alignment flat is accessible with the barrel off. The back
    # surface is blacked out. The front-surface return is the measurand.
    target = _machine("polished-flat","Polished test coupon","Front reflection standard")
    _seat(target,_box("test.flat",.5*spec.flat*Z,(.001,.00070,.5*spec.flat),np.eye(3),
          "N-BK7",role="sample-flat"))
    parts = [named[k] for k in ("product_stage","breadboard")]
    if source_index is None:
        parts.extend(named[k] for k in ("supply","programmer","pot_green"))
        laser = laser_module(profile=profile,gain=0.)
        src, = (p.attributes["emitter"] for p in laser.parts if "emitter" in p.attributes)
        rot = yaw(np.pi/2)
        parts.append(Placement("laser_green",laser,tuple(origin-.022*X-np.asarray(rot)@src["face_center_m"]),rot))
        lasers,pots = {0:"laser_green"},{0:"pot_green"}
    else:
        from drone_laser_wheel import mount
        lasers,pots,aux = mount(parts,named,floor,deck,origin,source_index)
    if reducer_spacing_m is not None:
        from drone_reducer import Reducer
        parts.append(Placement("reducer",(reducer_design or Reducer()).hardware(reducer_spacing_m,spec=spec),tuple(origin)))
        parts.append(Placement("lens_post",optical_block(.006,height-deck-.0028,.009),
                               (bx-.010,deck,origin[2])))
    parts.extend([Placement("receiver",cartridge(spec,open_bench=True,metrology=metrology),tuple(origin-(z.FRONT-spec.arm)*Z)),
        Placement("witness",target,tuple(origin+(spec.arm+spec.gap+spec.sample_step)*Z)),
        Placement("post",optical_block(.008,height-deck-.001,.007),(bx,deck,origin[2]))])
    doc = compose_programmed_lasers(parts,lasers,pot_channels=pots,
            floor_y_m=floor+.002,slack_fraction=.10)
    if source_index is not None:
        doc.update(aux_lasers=aux,source_index=source_index)
    doc["calibration_origin_m"] = origin.tolist()
    return doc

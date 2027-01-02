"""Flight position lights and four independently addressed receiver-synchronous grids."""
from dataclasses import asdict
from types import SimpleNamespace
import numpy as np
import pcb
import pcb_studio
import flash_parts
from connector_bin import _box,_lathe,_tube
from led_parts import LENS,DARK
from light_table_parts import _contact
from scatter_cluster import _seat,X,Y,Z

ROWS,COLS = 6,2
RGB = ("red","green","blue")
PANELS = ("port","starboard","upper","lower")
CHANNELS = (RGB,RGB,("uv",),("nir",))
COUNT = ROWS*COLS
LANES = COUNT*sum(map(len,CHANNELS))
PATTERN = pcb.Signal("f64",LANES,1,pcb_studio.STEP_HZ,"individual LED drive fractions")
# Prototype peak current, voltage drop, radiant efficiency and nominal wavelength.
DIE = dict(red=(.20,2.2,.30,632.8),green=(.20,3.1,.22,532.),blue=(.20,3.2,.35,450.),
           uv=(.16,3.6,.12,365.),nir=(.20,1.6,.30,850.))


def program(left=(1.,1.,1.),right=(1.,1.,1.),uv=1.,nir=1.):
    """Row-major RGB for each of the two arrays and one drive per invisible die."""
    result = []
    for value,bands in zip((left,right,uv,nir),CHANNELS):
        a = np.array(value,dtype=np.float64)
        if len(bands)==1 and a.shape==(ROWS,COLS): a=a[...,None]
        result.extend(np.broadcast_to(a,(ROWS,COLS,len(bands))).ravel())
    v = np.asarray(result)
    if not np.isfinite(v).all() or np.any((v<0)|(v>1)):raise ValueError("LED drive must be in [0,1]")
    return v


def gate(x_sync,enable,drive):
    values = np.frombuffer(drive,dtype="<f8")
    if len(values)!=LANES or not np.isfinite(values).all() or np.any((values<0)|(values>1)):
        raise ValueError("Invalid current program")
    return (drive if x_sync and enable else bytes(len(drive)),)


def camera_sync(machine,board):
    # Preserve the time BNC. X is the separate shutter contact on the same PCB.
    design = pcb.machine_from_record(board.attributes["pcb_machine"])
    camera = pcb_studio.camera_board()
    design.boards[0].chips.append(camera.chips()["shutter"])
    key = machine.identity+".x_sync"
    design.connectors.append(pcb.Connector("x_sync","shutter.x_sync",key,"pc-sync"))
    board.attributes["pcb_machine"] = asdict(design)
    at = np.array([board.position[0]-board.half_extent_m[0],.001,board.position[2]])
    for group in (flash_parts.pc_sync_socket(key,at,-X),flash_parts.pc_sync_plug(key+".lead",at,-X)):
        for p in group:_seat(machine,p,board)
    root = next(p for p in machine.parts if p.identity==key)
    root.attributes.update(carries="x_sync",connector_flow="out",pcb_board=board.identity)
    lead = next(p for p in machine.parts if p.identity==key+".lead")
    lead.attributes.update(connected_to=key,carries="x_sync")
    machine.lines.append(_contact(key+".mated",root.identity,lead.identity))


def controller(m,datum,bracket):
    signal = pcb_studio.CONTACT
    driver = pcb.Chip("driver","python",(pcb.Pin("x_sync","in",signal),pcb.Pin("enable","in",signal),
            pcb.Pin("drive","in",PATTERN),pcb.Pin("light","out",PATTERN)),source="drone_lights:gate")
    design = pcb.Machine("flightlights",[pcb.Board("driver",[driver])],
                [pcb.Connector("x_sync","driver.x_sync","flightlight.tail","pc-sync")],klass="realtime")
    board = _seat(m,_box("flightlight.driver",datum+[-.052,-.011,-.012],(.008,.014,.0008),np.eye(3),
        "fr4-laminate",role="circuit-board",pcb_machine=asdict(design)),bracket)
    _seat(m,_box("flightlight.U1",board.position+np.array([0,0,.0015]),(.005,.005,.0007),np.eye(3),
         "black-nylon",role="led-driver",pcb_chip="driver",pcb_board="driver"),board)
    _seat(m,_tube("flightlight.tail",[datum+[-.0485,.001,-.016],datum+[-.052,.001,-.016],
          datum+[-.052,.001,-.0128]],.00085,"pvc-grey-light",role="sync-lead",
          carries="x_sync",connector_flow="in",pcb_board=board.identity),board)
    return board


def panel(m,datum,index,bracket,driver,offset):
    key = "flightlight."+PANELS[index]
    other = index>=2
    across,along=(Y,-X) if other else (X,Y)
    x = (-.049,.049,0.,0.)[index]
    y = (0.,0.,.049,-.049)[index]
    base = datum+x*X+y*Y
    basis = (across,along,Z)
    frame = _seat(m,_box(key+".heatsink",base+.0055*Z,(.009,.026,.0015),basis,
         "black_anodize",role="flood-heatsink",mass_kg=.0076),bracket)
    pcb_part = _seat(m,_box(key+".board",base+.00745*Z,(.0084,.0254,.00045),basis,
         "fr4-laminate",role="flood-board",mass_kg=.0014),frame)
    _seat(m,_tube(key+".feed",[np.array(driver.position)+[0.,-.009,.001],
        datum+np.array([x,y,-.005]),base+.004*Z],.0008,"pvc-grey-light",role="power-data-lead"),pcb_part)
    for end in (-1,1):
        _seat(m,_lathe(key+f".fastener{end}",base+end*.02375*along+.0079*Z,Z,
            [(0.,0.),(0.,.0011),(.0008,.0011),(.0008,0.)],"stainless-steel",
            role="mount-fastener",segments=6,mass_kg=.00012),pcb_part)
    for i in range(COUNT):
        row,col = divmod(i,COLS)
        centre = base+(col-.5)*.0078*across+(2.5-row)*.0075*along+.0079*Z
        name = key+f".p{i:02d}"
        pkg = _seat(m,_box(name,centre+.00042*Z,(.0029,.0029,.00042),basis,
             "white-stucco",role="led-package",panel=PANELS[index],row=row,col=col,mass_kg=.00012),pcb_part)
        _seat(m,_lathe(name+".cup",centre+.00084*Z,Z,[(0.,.0014),(0.,.00345),(.0038,.00345),
            (.0038,.0032),(.0004,.0014),(0.,.0014)],"aluminium",role="reflector",
            segments=20,mass_kg=.00011),pkg)
        for k,band in enumerate(CHANNELS[index]):
            pos = centre+.001*Z
            if not other:
                a = k*2*np.pi/3
                pos += .00065*(across*np.cos(a)+along*np.sin(a))
            size = .0007 if other else .00039
            mat = DARK[LENS[band]] if not other else "blackened_steel"
            current,volts,efficiency,wavelength=DIE[band]
            _seat(m,_box(name+"."+band,pos,(size,size,.00016),basis,mat,role="flood-die",
                  led=dict(form="rgb-die" if not other else "spectral-die",colour=band),
                  panel=PANELS[index],row=row,col=col,drive_lane=offset,light_group=name+"."+band,
                  emitter=dict(profile="led_uv_365nm" if band=="uv" else "studio_calibration_nir850" if band=="nir"
                       else "rgb-die",gain=0.,probe_nm=wavelength,current_a=current,voltage_v=volts,
                       radiant_w=current*volts*efficiency,direction=Z.tolist(),face_center_m=(pos+.00016*Z).tolist(),
                       numerical_aperture=.50),mass_kg=.000002),pkg)
            offset+=1
    return offset


def fit(m,datum,bracket):
    driver=controller(m,datum,bracket)
    offset=0
    for i in range(4):offset=panel(m,datum,i,bracket,driver,offset)
    if offset!=LANES:raise ValueError("Driver does not fit")
    ring, = (p for p in m.parts if p.identity.endswith(".equator_ring"))
    origin = np.asarray(ring.position)+.022*Y
    radius = max(r for _,r in ring.attributes["lathe_profile_m"])
    for label,direction,colour in (("port",np.array([-.866025403784,0.,.5]),"red"),
                                   ("starboard",np.array([.866025403784,0.,.5]),"green"),
                                   ("aft",-Z,"white")):
        centre = origin+radius*direction
        base = _seat(m,_lathe("nav."+label+".frame",centre,direction,[(0.,0.),(0.,.009),(.003,.009),
            (.003,.0065),(.002,.0065),(.002,0.)],"black_anodize",role="nav-bezel"),ring)
        if colour=="white":
            for k,channel in enumerate(RGB):
                _seat(m,_lathe("nav.aft."+channel,centre+.002*direction+(k-1)*.0035*X,direction,
                    [(0,0),(0,.00165),(.003,.00165),(.004,.0013),(.0045,0)],LENS[channel],
                    role="position-light",light_group="nav.aft."+channel,marker=label,
                    led=dict(form="navigation",colour=channel)),base)
            continue
        _seat(m,_lathe("nav."+label,centre+.002*direction,direction,[(0.,0.),(0.,.0064),
            (.003,.0064),(.005,.005),(.006,0.)],LENS[colour],role="position-light",
            light_group="nav."+label,marker=label,led=dict(form="navigation",colour=colour)),base)


def installed(doc):
    nodes=doc["nodes"]
    boards=[n for n in nodes if n.get("pcb_machine")]
    src, = (b for b in boards if b["placement"]=="forward" and any(c["name"]=="x_sync" for c in b["pcb_machine"]["connectors"]))
    dst, = (b for b in boards if b["identity"]=="craft/flightlight.driver")
    camera,driver = (pcb.machine_from_record(b["pcb_machine"]) for b in (src,dst))
    jack, = (n for n in nodes if n["placement"]=="forward" and n.get("carries")=="x_sync" and n.get("connector_flow")=="out")
    lead, = (n for n in nodes if n["identity"]=="craft/flightlight.tail")
    connected = any(n.get("connected_to")==jack["identity"] and n.get("part_role")=="pc-sync-plug" for n in nodes)
    connected &= any({edge["a"],edge["b"]}=={lead["identity"],jack["identity"]+".lead.body"} and
                     edge.get("transport_domain")=="signal-electrical" for edge in doc["edges"])
    bench = pcb.Bench([camera,driver],[pcb.Cable(camera.name+".x_sync",driver.name+".x_sync")] if connected else [])
    pcb.plan(bench)
    return bench


def drive(bench,opened,enabled,pattern):
    camera,driver=bench.machines
    x=False
    if bench.cables:
        fifo, = pcb.plan(bench).fifos
        _,out,_ = pcb._connector(bench,fifo.writer)
        # The camera scheduler supplies its own shutter state for this slice.
        result=pcb.tick(camera,{}, {},{"shutter":lambda chip,read,inputs:{"x_sync":bool(opened)}})
        x = result[out.pin]
    return np.array(pcb.tick(driver,{},{"driver.x_sync":x,"driver.enable":enabled,
                "driver.drive":pattern.tolist()}, {})["driver.light"],np.float64)


def illuminate(doc,values):
    for n in doc["nodes"]:
        if n.get("part_role")!="flood-die": continue
        gain = float(values[n["drive_lane"]])
        n["emitter"]["gain"] = n["emission_gain"] = gain
        colour = n["led"]["colour"]
        if colour in RGB:
            n["material"] = LENS[colour] if gain>0 else DARK[LENS[colour]]


def exposure(bench,pattern,*,enabled=True,seconds=.008,duty=1.,shutter=True):
    """Capture a discrete driver waveform on the actual receiver exposure timeline."""
    return shutter_waveform("forward",lambda x:drive(bench,x,enabled,pattern),
                            seconds=seconds,duty=duty,shutter=shutter)


def shutter_waveform(camera,read_driver,*,seconds=.008,duty=1.,shutter=True):
    from camera_software.exposure_timing import (CameraExposureScheduler,MutableSceneFrameProvider,
                                                SceneCameraCoordinator)
    from thick_lens_focus_lab import CameraLightBurstConfig,ImagePlateConfig
    ticks = int(round(seconds*pcb_studio.STEP_HZ))
    if ticks<1 or not np.isclose(ticks/pcb_studio.STEP_HZ,seconds,atol=1e-15,rtol=0):
        raise ValueError("The shutter must span a whole number of driver ticks")
    burst=CameraLightBurstConfig(stages=ticks,exposure_time_s=seconds,energy_scale=1.,rays_per_emitter=ticks)
    burst.duty_cycle = duty
    plate = ImagePlateConfig()
    plate.shutter_open = float(shutter)
    scene=SimpleNamespace(camera_light_burst=burst,image_plate=plate,subject_time_s=0.)
    suite=SceneCameraCoordinator(MutableSceneFrameProvider(scene),CameraExposureScheduler(camera_id=camera))
    step=suite.begin_step(seconds)
    frame=step.exposure_frame
    if len(frame.slices)!=ticks: raise ValueError("Camera and PCB clocks disagree")
    edges = [False,*[bool(s.sensor_integrating and s.flash_active) for s in frame.slices],False]
    # Evaluate the two electrical states of a memoryless driver once each.
    values = np.stack([np.asarray(read_driver(x)) for x in (False,True)])
    result = values[np.asarray(edges,dtype=int)]
    if result[0].any() or result[-1].any():raise ValueError("The shutter did not quench the lamps")
    suite.finish_frame()
    return result,np.array([s.t0 for s in frame.slices]),np.array([s.causality_id for s in frame.slices])

"""Shared 850 nm receiver, optional task light and modulated range channel."""
from dataclasses import asdict
import numpy as np
import pcb,pcb_studio
from drone_lights import DIE,shutter_waveform
from connector_bin import _box,_lathe,_tube
from scatter_cluster import _seat,X,Y,Z

LEVEL = pcb.Signal("f64",1,1,pcb_studio.STEP_HZ,"IR pilot drive fraction")
CURRENT_FRACTION = .1


def gate(x_sync,enable,drive):
    if not np.isfinite(drive) or not 0<=drive<=1:
        raise ValueError("Guide lamp setting outside the driver range")
    return (float(drive) if x_sync and enable else 0.,)


# Wide detent from the 850 nm dark-table sweep in side850.npz.
FOCUS_M = .010082801962325992
NETS = ("5V","GND","DT","DT_RETURN","DATA+","DATA-","MODE","LEVEL")


def fit(machine,case,aim,source,tail):
    from drone_guide_range import install,TONES_HZ
    from drone_slip import _land,_wire
    circuit=pcb_studio.camera_board("guide850")
    # X is local to the cartridge. Only the stock tail has an external flash socket.
    circuit.connectors=[pcb.Connector("trigger","shutter.x_sync",kind="control")]
    local=circuit.boards[0]
    local.chips.append(pcb.Chip("pilot","python",(
        pcb.Pin("x_sync","in",pcb_studio.CONTACT),pcb.Pin("enable","in",pcb_studio.CONTACT),
        pcb.Pin("drive","in",LEVEL),pcb.Pin("light","out",LEVEL)),source="drone_guide_lamp:gate"))
    local.traces.append(pcb.Trace("shutter.x_sync",("pilot.x_sync",)))
    circuit.connectors.extend([pcb.Connector("pilot_enable","pilot.enable",kind="control"),
                               pcb.Connector("pilot_drive","pilot.drive",kind="control")])
    install(circuit)
    board=_seat(machine,_lathe("guide.pcb",np.zeros(3),aim@Z,[(.005,0.),(.005,.0127),
        (.0058,.0127),(.0058,0.)],"fr4-laminate",role="guide-board",segments=80,
        pcb_machine=asdict(circuit)),case)
    for j,name in enumerate(NETS):
        at=aim@((j-3.5)*.001*X+.005*Z)
        pin=_land(board,"bus"+str(j),at,-aim@Z,name)
        if tail is not None:
            pad=_land(tail,"guide"+str(j),((j-3.5)*.001,-.0027,-.031),Y,name)
            _wire(machine,"guide.bus"+str(j),pin,pad,name)
    def chip(name,y):
        return _seat(machine,_box("guide."+name,aim@(y*Y+.0064*Z),(.002,.0015,.0006),aim.T,
            "black-nylon",role="guide-driver",pcb_chip=name,pcb_board=local.name,mass_kg=.00004),board)
    lamp=chip("pilot",-.007)
    modem=chip("ranger",.007)
    _seat(machine,_box("guide.ref",aim@(.006*X+.0063*Z),(.0016,.00125,.0005),aim.T,
        "stainless-steel",role="guide-oscillator",frequency_hz=16000000),board)
    source.attributes.update(pcb_pin="ranger.emit",modulation_hz=list(TONES_HZ))
    pad=_seat(machine,_box("pilot.land",aim@(-.010*Y+.018*Z),(.0024,.0024,.0005),aim.T,
        "fr4-laminate",role="guide-lamp-pad",mass_kg=.00006),case)
    _seat(machine,_lathe("pilot.cup",aim@(-.010*Y),aim@Z,[(.0185,.0008),(.0185,.0024),
        (.020,.0024),(.020,.00205),(.0192,.0008),(.0185,.0008)],
        "aluminium",segments=40,role="guide-lamp-cup",mass_kg=.00006),pad)
    i,v,eff,wl=DIE["nir"]
    current=i*CURRENT_FRACTION
    face=aim@(-.010*Y+.0192*Z)
    die=_seat(machine,_box("pilot.nir",face-.00035*(aim@Z),(.0005,.0005,.00035),aim.T,"blackened_steel",
        role="guide-ir-die",mass_kg=.000002,pcb_pin="pilot.light",led=dict(form="spectral-die",colour="nir"),
        light_group="pilot.nir",emitter=dict(profile="studio_calibration_nir850",gain=0.,probe_nm=wl,
        current_a=current,voltage_v=v,radiant_w=current*v*eff,direction=(aim@Z).tolist(),
        face_center_m=face.tolist(),numerical_aperture=.50)),pad)
    for name,driver,part in (("pilot",lamp,die),("ranger",modem,source)):
        for j,net in ((-1,name+".drive"),(1,"GND")):
            a=np.array(driver.position)+aim@(.00045*j*X+.0006*Z)
            b=np.array(part.position)+aim@(.00032*j*X-part.half_extent_m[2]*Z)
            _wire(machine,net+name,_land(driver,"out"+str(j),a,aim@Z,net),
                  _land(part,"in"+str(j),b,-aim@Z,net),net)
            _seat(machine,_tube(net+name+".lead",[a,b],.000075,"copper",
                  role="guide-conductor",carries=net),driver)


def lamp_exposure(doc,head,*,enabled=False,level=1.,**timing):
    boards=[n for n in doc["nodes"] if n.get("placement")==head and n.get("pcb_machine")]
    board,=(p for p in boards if any(c["name"]=="pilot_enable" for c in p["pcb_machine"]["connectors"]))
    device=pcb.machine_from_record(board["pcb_machine"])
    def value(opened):
        fields=pcb.tick(device,{},{"pilot.enable":enabled,"pilot.drive":level},
                        {"shutter":lambda chip,read,inputs:{"x_sync":opened}})
        return np.array([fields["pilot.light"]])
    return shutter_waveform(head,value,**timing)


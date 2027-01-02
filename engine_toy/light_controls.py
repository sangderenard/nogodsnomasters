"""Light's rack-mounted controls and detachable DB-25 harness."""
from dataclasses import asdict

import numpy as np

import automation
import board_from_pcb
import board_layout
import cable_factory
import connector_bin as cbin
from fab_process import fabricated_board_mesh
import lab_instrument as lab
import lcd_display
import pcb
import servo_chip
import synth_rack_parts as rack
from light_table_parts import _machine


UNITS = 4
NAME = "light-panel"
TOOL = "nodus.studio.light.panel"
CONTROLS = (
    ("rate", "Sweep", .05, 4., 1.1, .15),
    ("heat", "Heat input", 0., 2., 1., .05),
    ("cooling", "Cooling", .2, 2., 1., .05),
    ("diffusion", "Diffusion", .1, 2.5, 1., .10),
    ("contrast", "Hotspot", 0., 1.5, 1., .05),
    ("gain", "Emission", 0., .075, .025, .0025),
    ("hull", "Hull depth", 0., 1.6, 1., .05),
    ("refresh", "Reseed time", .25, 8., 1., .25),
)
SIGNAL = pcb.Signal("f64", len(CONTROLS), 1, 120., "Light panel settings")
AUTOMATION = pcb.Signal("f64", 2 * servo_chip.LANES, 1, 120., "Sony 9-pin automation lanes")
PROFILE_CONTROLS = ("source_select", "source_adjust", "source_falloff",
                    "source_priority", "source_group", "source_all")
PROFILE_COMMAND = pcb.Signal("i64", 2, 1, 120., "Light source control and relative movement")
PINOUT = {i: "spare" for i in range(1, 26)}
for pin, (key, *_range) in enumerate(CONTROLS, 1):
    PINOUT[pin] = key
    PINOUT[pin+13] = "signal ground"
PINOUT[13] = "frame ground"
PINOUT[25] = "frame ground"
PINOUT[9] = "source commands"
PINOUT[22] = "signal ground"


def control_jack(mesh, at):
    parts = cbin.dsub(f"{mesh.identity}.controls_port", at, (0.,0.,-1.), (0.,1.,0.),
                       shell="B", gender="female", mount="panel", pinout=PINOUT)
    parts[0].attributes.update(light_panel_jack=mesh.identity, control_label="LIGHT CONTROLS")
    mesh.parts.extend(parts)
    return parts[0]


def panel(depth):
    mesh, (_, y), face = rack.rack_chassis(NAME, "Light Controls", "Servo controls for the Light chamber.",
                                          units=UNITS, depth=depth, rated_w=24.)
    def legend(name, label, x, yy, height, z=face+.00035):
        for i, (px, py, size) in enumerate(board_layout.silk_text(label,x,yy,height)):
            mesh.parts.append(cbin._box(f"{NAME}.{name}_ink_{i}", (2*x-px if z < 0 else px,py,z), (size/2,size/2,.000025),
                                       np.eye(3), "print-pad-white", role="panel-ink"))

    legend("title","LIGHT CONTROLS",-.105,y+.063,.009)
    controls = []
    for i, (key, label, _low, _high, _default, step) in enumerate(CONTROLS):
        x, yy = -.181 + (i%4)*.046, y+(.032 if i<4 else -.031)
        parts, lines = lab.knob(NAME, f"{i+1}_{key}", x, yy, face+.0006,
            {"control_pointer":f"{NAME}.pointer_{i+1}_{key}", "setting":key,
             "law_column":key, "control_label":label, "control_role":"knob", "control_step":step})
        controls.append(pcb.Connector(key,f"native.{key}",parts[0].identity,"panel-control"))
        mesh.parts.extend(parts)
        mesh.lines.extend(lines)
        legend(key,label,x,yy-.019,.0056)
        for tick in range(7):
            angle = np.radians(135-45*tick)
            spot = np.array((x+.015*np.sin(angle),yy+.015*np.cos(angle),face+.0004))
            mesh.parts.append(cbin._lathe(f"{NAME}.{key}_tick_{tick}", spot, (0,0,1),
                 [(0,.00045),(.0001,.00045),(.0001,0)], "white-enamel", role="panel-ink", segments=8))

    screen, screen_lines = lcd_display.lcd_module(
        f"{NAME}.profiles", .100, y+.022, face, pixels=(480, 240), half=(.098, .049),
        source="light-profiles", column="source_profile_rgb", layout="tft")
    mesh.parts.extend(screen)
    mesh.lines.extend(screen_lines)
    for index, (key, label) in enumerate(zip(
            PROFILE_CONTROLS, ("SELECT", "ADJUST", "FALLOFF", "PRI/INT", "GROUP", "ALL"), strict=True)):
        x, yy = .011 + index*.0355, y-.048
        attrs = {"setting":key, "control_label":label, "panel_half_m":[.012,.010]}
        if index < 3:
            part = cbin._lathe(f"{NAME}.{key}", (x,yy,face), (0,0,1),
                [(0,0),(0,.010),(.002,.012),(.010,.012),(.012,.010),(.012,0)],
                "black_anodize", role="control-knob", control_role="encoder", continuous_rotation=True, **attrs)
        else:
            part = lab.push_button(NAME,key,x,yy,face,attrs,half=(.012,.007,.0025))
            if key == "source_priority":
                part.material = "black_anodize"
                part.attributes.update(shape="folded-sheet",sheet_path_m=[
                    [-.011,-.001],[0.,.0025],[.011,.001]],sheet_thickness_m=.002,
                    sheet_axis=[0.,1.,0.],sheet_half_length_m=.0065,
                    sheet_u=[1.,0.,0.],sheet_v=[0.,0.,1.],
                    control_role="switch",control_positions=["Intensity","Priority"])
        mesh.parts.append(part)
        controls.append(pcb.Connector(key,f"native.{key}",part.identity,"panel-control"))
        legend(key,label,x,yy-.018,.004)

    db = control_jack(mesh, (-.090,y,-depth))
    automation.fit(mesh)
    serial, = (p for p in mesh.parts if p.part_role == "automation-port")
    legend("out","LIGHT  /  DB25",-.090,y-.014,.0045,z=-depth-.0003)
    ctrl = pcb.Chip("native","nodus",(
        pcb.Pin("automation","in",AUTOMATION), pcb.Pin("controls","out",SIGNAL),
        pcb.Pin("source_commands","out",PROFILE_COMMAND),
        *(pcb.Pin(key,"in",pcb.Signal("i64",1,1,120.,"relative panel control")) for key in PROFILE_CONTROLS),
        *(pcb.Pin(key,"state",pcb.Signal("f64",1,1,120.,"servo position")) for key, *_range in CONTROLS)),
        source=TOOL, settings={"canvas":"compute", "automation":automation.SONY_9PIN})
    design = pcb.Machine(NAME,[pcb.Board("main",[ctrl])], [
        pcb.Connector("controls","native.controls",db.identity,"db25"),
        pcb.Connector("automation","native.automation",serial.identity,"de9"), *controls])
    parts = fabricated_board_mesh(board_from_pcb.lay_out(design, "main"), f"{NAME}.main",
                                  (-.16, y-.041, -.196), (1, 0, 0), (0, 0, 1))
    parts[0].attributes["pcb_machine"] = asdict(design)
    mesh.parts.extend(parts)
    channels = automation.controls(mesh)
    for i, member in enumerate(channels):
        x, yy, _ = member.position
        dx = (i-(len(channels)-1)/2)*.0021
        points = [(x,yy,face-.04),(x,yy,.16), (x,y-.059,.11),
                  (-.09+dx,y-.059,-depth+.06),(-.09+dx,y,-depth+.016)]
        mesh.parts.append(cbin._tube(f"{NAME}.loom_{i+1}",cable_factory._fillet(points,.011),.00074,
                                    "pvc-grey-light",role="panel-control-wire",dsub_pin=i+1))
    return mesh,design


def harness(doc, fifo):
    ends = {n["light_panel_jack"]:n for n in doc["nodes"] if n.get("light_panel_jack")}
    panel, light = ends[NAME], ends["light"]
    a,b = (np.asarray(n["reference_position"]) for n in (panel,light))
    out = (0.,0.,-1.)
    cable = cable_factory.db25_snake("light-controls",a,out,b,out,
        route=[a+(0.,0.,-.104),b+(0.,0.,-.104)],
        a_port=panel["identity"],b_port=light["identity"],pinout=PINOUT)
    mesh = _machine("light-controls-link","Light control harness","Shielded pin-for-pin rear DB-25 harness.")
    mesh.parts.extend(cable.parts)
    mesh.parts[-1].attributes["light_panel_link"] = {"from":panel["identity"],"to":light["identity"],
        "slots":fifo.slots,"pins":PINOUT,"controls":[list(record) for record in CONTROLS]}
    return mesh

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("light-controls", ('light-panel',), make="Studio", version="1", lot="chassis-sheet-1",
                              batch="0", made_by=manufacture.FABRICATOR["assembler"])

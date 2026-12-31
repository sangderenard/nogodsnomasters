"""Rack-depth photo press. Alpha's sheet/gradient/mask law drives the KPath ink head."""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

import fab_chips as motion
import fab_kpath as kpath

SHEET_MM = (297.0, 210.0)
RACK_DEPTH_M = 0.31
SHEET_SWATH = 1
SHEET_EJECT = 2
REFERENCE_DROP_PL = 4.0


def printer_board():
    """Three cards on the job, motion and paper buses."""
    import pcb

    handle = pcb.TENSOR_HANDLE
    integer, bit, control = motion.INT, motion.BIT, motion.CTRL
    axes = motion.LANES(3)
    job = pcb.Chip("raster", "nodus", (
        pcb.Pin("order", "in", handle), pcb.Pin("ticket", "out", handle),
        pcb.Pin("tape", "out", handle), pcb.Pin("paper", "out", integer),
    ), source="photo_inkjet:raster_runner")
    signals = (("pos",axes),("event",integer),("token",integer),("cursor",integer),
               ("t_in",control),("serial",integer),("busy",bit))
    gantry = pcb.Chip("gantry", "nodus", (
        pcb.Pin("tape", "in", handle), pcb.Pin("ack", "in", integer),
        pcb.Pin("period_s", "in", control), pcb.Pin("hold", "in", bit),
        *(pcb.Pin(pin,"out",signal) for pin,signal in signals),
    ), source="kpath.step_tape_runner")
    paper = pcb.Chip("paper", "nodus", (
        *(pcb.Pin(pin,"in",signal) for pin,signal in signals),
        pcb.Pin("pickup", "in", handle), pcb.Pin("sheet", "out", handle),
        pcb.Pin("ack", "state", integer),
    ), source="photo_inkjet:paper_runner")
    return pcb.Machine("grand-photo-inkjet", [
        pcb.Board("raster", [job], [pcb.Trace("raster.tape", ("gantry.tape",))]),
        pcb.Board("gantry", [gantry], [pcb.Trace(f"gantry.{pin}",(f"paper.{pin}",))
                                        for pin,_ in signals]),
        pcb.Board("paper", [paper], [pcb.Trace("paper.ack",("gantry.ack",))]),
    ], [
        pcb.Connector("order", "raster.order", "grand-photo-inkjet.order.flange", "lc-simplex"),
        pcb.Connector("sheet", "paper.sheet", "grand-photo-inkjet.sheet.flange", "lc-simplex"),
    ], ribbons=[
        pcb.Ribbon("cam_link","raster","gantry",8,carries={"raster.tape":2},ground=(1,8)),
        pcb.Ribbon("paper_link","gantry","paper",16,
                   carries={"gantry.pos":2,"gantry.event":5,"gantry.token":6,"gantry.cursor":7,
                            "gantry.t_in":8,"gantry.serial":9,"gantry.busy":10,"paper.ack":11},
                   ground=(1,16)),
    ])


@lru_cache(maxsize=1)
def printer_cards():
    """Supply the same routed board jobs to the rack and to the Fabricator."""
    import board_from_pcb

    controller = printer_board()
    cards = tuple(board_from_pcb.lay_out(controller, card.name) for card in controller.boards)
    if any(card.unrouted for card in cards):
        raise RuntimeError("The photo-press card layout has unrouted connections")
    return cards


def raster_runner(press, open_order):
    """Open an authorised photo order and retain the prepared KPath tape."""
    requested = 0

    def tick(_chip, read, _inputs):
        nonlocal requested
        order = int(read("order"))
        if order > 0 and order != requested and not press.busy and press._tray is None:
            press.submit(*open_order(order))
            requested = order
        return {"ticket": requested, "tape": press.serial if press.busy else 0, "paper": press.sheets}

    return tick


def gantry_runner(press):
    """Run the shared KPath controller against the raster card's retained tape."""
    serial = cursor = 0
    t_in = 0.0
    base = list(motion.ASM_HOMING["home"])

    def tick(_chip, read, _inputs):
        nonlocal serial, cursor, t_in, base
        handle = int(read("tape"))
        if not handle:
            return {"pos":base,"event":0,"token":0,"cursor":cursor,"t_in":t_in,
                    "serial":serial,"busy":0}
        if handle != serial:
            base = list(motion.ASM_HOMING["home"])
        state = motion.run_tape(press._tape,int(read("ack")),bool(read("hold")),
                                cursor,t_in,base,serial,float(read("period_s")))
        pos,event,token,_,_,_,busy,cursor,t_in,base,serial = state
        return {"pos":pos,"event":event,"token":token,"cursor":cursor,"t_in":t_in,
                "serial":serial,"busy":int(busy)}

    return tick


def paper_runner(press, retain_sheet):
    """Observe actual motion, acknowledge swaths, and publish a picked-up sheet."""
    output = 0

    def tick(_chip, read, _inputs):
        nonlocal output
        if output and int(read("pickup")) == output:
            press.collect()
            output = 0
        if press.busy:
            press.observe_motion(read("pos"),int(read("event")),int(read("token")),
                                 bool(read("busy")),int(read("cursor")),float(read("t_in")),int(read("serial")))
        if not output and press._tray is not None:
            output = retain_sheet(press._tray, dict(press._receipt))
            if output <= 0:
                raise RuntimeError("Sheet store did not retain the printed output")
        return {"sheet": output, "ack": press._ack}

    return tick


@dataclass(frozen=True)
class InkPaper:
    dpi: int = 180
    oversampling: int = 4
    nozzle_rows: int = 128
    drop_pl: float = REFERENCE_DROP_PL
    wick_mm: float = 0.050
    pulses_per_site: int = 8
    optical_density: float = 5.545177444
    paper_reflectance: tuple[float, float, float] = (0.985, 0.981, 0.965)

    def __post_init__(self):
        if not (1 <= self.dpi <= 300 and 2 <= self.oversampling <= 4
                and 1 <= self.nozzle_rows <= 256 and 1 <= self.pulses_per_site <= 255
                and np.isfinite(self.drop_pl) and self.drop_pl > 0
                and np.isfinite(self.wick_mm) and 0 < self.wick_mm <= 0.2
                and np.isfinite(self.optical_density) and self.optical_density > 0
                and len(self.paper_reflectance) == 3
                and all(0 < channel <= 1 for channel in self.paper_reflectance)):
            raise ValueError("Invalid inkjet material or sampling settings")


def photo_inkjet():
    """Author the dedicated rack around the existing Fabricator gantry."""
    from dataclasses import asdict

    import board_layout
    import connector_bin
    import fabricator
    import synth_rack_parts as rack

    name = "grand-photo-inkjet"
    machine, (cx, cy), face = rack.rack_chassis(
        name, "Grand Photo Inkjet", "Gantry press with pigment feeds and a sheet tray",
        units=4, depth=RACK_DEPTH_M, rated_w=85, full=True)
    x0, x1, y0, y1, z0, z1 = fabricator._interior(machine)
    center_z = (z0 + z1) / 2
    sheet_half = np.asarray(SHEET_MM) / 2000
    if sheet_half[0] >= (x1-x0)/2 or sheet_half[1] >= (z1-z0)/2:
        raise ValueError("Photo sheet does not fit the authored gantry")
    fabricator._window(machine, cx, cy+.019, .198, .052, .004)
    box = fabricator._box
    platen_top = y0+.026
    machine.parts.append(box(f"{name}.platen", (cx, platen_top-.003, center_z),
                             (sheet_half[0]+.008,.003,sheet_half[1]+.004), "aluminium",
                             role="tooling-plate"))
    gx, _, gz = fabricator._gantry(machine, name, x0+.01, x1-.01, z0+.006, z1-.006,
                                  platen_top+.05, (cx,center_z), carriage_drop=0.0)
    head_x, head_z = gx+motion.TOOL_DX["print"], gz+motion.HEAD_DZ
    machine.parts.append(box(f"{name}.bubble_head", (head_x,platen_top+.019,head_z),
                             (.018,.015,.014),"black_anodize",role="tool",tool={"kind":"bubble-inkjet"}))
    machine.parts.append(box(f"{name}.nozzle_plate",(head_x,platen_top+.0023,head_z),
                             (.014,.0008,.009),"nickel-plate",role="nozzle-plate"))
    for index, material in enumerate(("cable-band-blue","cable-band-red","orange-dyed-glass","black-nylon")):
        machine.parts.append(box(f"{name}.pigment_{index}",(x1-.022,y0+.037,z0+.038+index*.047),
                                 (.012,.022,.016),material,role="consumable",consumable="photo pigment"))
    machine.parts.append(box(f"{name}.output", (cx,y0+.017,face+.043),(.157,.004,.045),
                             "black-nylon",role="sheet-output",photo_print_output=True))
    controller = printer_board()
    for index, (card, job) in enumerate(zip(controller.boards,printer_cards(),strict=True)):
        card_x = cx + (index-1)*.112
        origin=(card_x-job.design.width/2000,y0+.009,z0+.084)
        parts=board_layout.board_mesh(job,f"{name}.card_{card.name}",origin,(1,0,0),(0,0,-1),
                                      silkscreen=True)
        parts[0].attributes["photo_print_card"] = card.name
        if index == 0:
            parts[0].attributes["pcb_machine"] = asdict(controller)
        machine.parts.extend(parts)
    for ribbon in controller.ribbons:
        first = next(i for i,b in enumerate(controller.boards) if b.name == ribbon.a)
        second = next(i for i,b in enumerate(controller.boards) if b.name == ribbon.b)
        center = cx + ((first+second)/2-1)*.112
        machine.parts.append(box(f"{name}.{ribbon.name}",(center,y0+.015,z0+.033),
                                 (.062,.002,.007),"ribbon-grey",role="internal-ribbon"))
    for index, port in enumerate(controller.connectors):
        parts = connector_bin.lc_adapter(f"{name}.{port.name}", (cx+.08+index*.03,cy,z0),
                                         (0,0,-1), (0,1,0), duplex=False, caps=False)
        parts[1].attributes["photo_print_port"] = port.name
        machine.parts.extend(parts)
    machine.parts.append(fabricator._label(f"{name}.name","GRAND PHOTO INKJET",cx-.17,cy-.070,face,.004))
    return machine


def _srgb_to_linear(value):
    return np.where(value <= .04045, value/12.92, ((value+.055)/1.055)**2.4)


def _linear_to_srgb(value):
    return np.where(value <= .0031308, value*12.92, 1.055*value**(1/2.4)-.055)


def _page(title, subtitle, photographs, dpi):
    """Lay out photo placements and vector type as part of a printer order."""
    width,height=(round(mm*dpi/25.4) for mm in SHEET_MM)
    image=Image.new("RGB",(width,height),"white")
    mask=Image.new("L",(width,height),255)
    draw=ImageDraw.Draw(mask)
    scale=dpi/25.4
    def font(mm, bold=False):
        try:
            return ImageFont.truetype("segoeuib.ttf" if bold else "segoeui.ttf",round(mm*scale))
        except OSError:
            return ImageFont.load_default(size=round(mm*scale))
    margin=round(12*scale)
    draw.text((margin,round(10*scale)),title,fill=0,font=font(6,True))
    draw.text((margin,round(20*scale)),subtitle,fill=38,font=font(3.6))
    draw.line((margin,round(28*scale),width-margin,round(28*scale)),fill=110,width=max(1,round(.3*scale)))
    gap=round(6*scale)
    cell=(width-2*margin-gap*(len(photographs)-1))//len(photographs)
    size=min(cell,round(145*scale))
    for index,(label,photo) in enumerate(photographs):
        x=margin+index*(cell+gap)
        y=round(46*scale)
        photo=photo.convert("RGB")
        ratio=min(size/photo.width,size/photo.height)
        photo=photo.resize((round(photo.width*ratio),round(photo.height*ratio)),Image.Resampling.LANCZOS)
        draw.text((x,round(35*scale)),label,fill=0,font=font(3.9,True))
        image.paste(photo,(x,y))
        draw.rectangle((x-1,y-1,x+photo.width,y+photo.height),outline=83,width=1)
    # Alpha notes3 GrandPress.press: target * mask + gradient * (1 - mask).
    retain=np.asarray(mask,dtype=np.float32)[...,None]/255
    sheet=_srgb_to_linear(np.asarray(image,dtype=np.float32)/255)
    return sheet*retain


def _plan(shape, media, serial, origin):
    rows, cols = shape[:2]
    tape = kpath.Tape(("hx","hz","down"),origin,serial=serial)
    spans = []
    for top in range(0,rows,media.nozzle_rows):
        bottom=min(rows,top+media.nozzle_rows)
        y=SHEET_MM[1]*(1-(top+bottom)/(2*rows))
        left,right=SHEET_MM[0]/(2*cols),SHEET_MM[0]*(1-1/(2*cols))
        a,b=(left,right) if len(spans)%2==0 else (right,left)
        tape.set_tool(mode=kpath.TOOL_OFF,tool_id=motion.TOOLS.index("print"),power=0)
        tape.move(motion._on_board(SHEET_MM,"print",(a,y)),.20,2)
        tape.move({"down":1.0},2,30)
        tape.set_tool(mode=kpath.TOOL_INK,power=1)
        tape.move(motion._on_board(SHEET_MM,"print",(b,y)),motion.INK_SWEEP_M_S,2)
        tape.set_tool(mode=kpath.TOOL_OFF,power=0)
        tape.event(SHEET_SWATH,len(spans))
        spans.append((top,bottom,a,b,y))
        tape.move({"down":0.0},2,30)
    tape.move({"hx":origin[0],"hz":origin[1]},.20,2)
    tape.event(SHEET_EJECT,serial)
    return tape.pack(),spans


def _requested_pulses(linear, media):
    # Separate gray coverage into K and the remaining C/M/Y absorption.
    tau=-np.log(np.clip(linear,1/255,1))/media.optical_density
    black=tau.min(axis=2,keepdims=True)*.65
    separation=np.concatenate((tau-black,black),axis=-1)
    screen=np.asarray(((0,8,2,10),(12,4,14,6),(3,11,1,9),(15,7,13,5)),np.float32)/16
    row,col=np.indices(linear.shape[:2])
    drops=np.empty(separation.shape,np.uint8)
    for color in range(4):
        bias=screen[(row+color)%4,(col+color*3)%4]
        drops[:,:,color]=np.floor(separation[:,:,color]*media.pulses_per_site+bias)
    return drops


def _spread_sigma(media):
    radius_mm=(3*media.drop_pl*1e-6/(4*np.pi))**(1/3)
    return np.hypot(media.wick_mm,radius_mm/np.sqrt(5))*media.dpi*media.oversampling/25.4


def _fine_paper(drops, media, start, stop):
    """Develop one oversampled reflectance swath, with a halo for neighboring ink."""
    height,width=drops.shape[:2]
    oversample=media.oversampling
    sigma=_spread_sigma(media)
    halo=int(np.ceil(4*sigma/oversample))+1
    scaling=(media.optical_density*oversample**2/media.pulses_per_site
             * media.drop_pl/REFERENCE_DROP_PL)
    lo,hi=max(start-halo,0),min(stop+halo,height)
    fine_shape=((hi-lo)*oversample,width*oversample)
    center=oversample//2
    region=np.s_[(start-lo)*oversample:(stop-lo)*oversample]
    doses=[]
    for ink in range(4):
        fine=np.zeros(fine_shape,np.float32)
        fine[center::oversample,center::oversample]=drops[lo:hi,:,ink]
        doses.append((gaussian_filter(fine,sigma,mode="reflect")*scaling)[region].copy())
    return np.stack([media.paper_reflectance[c]*np.exp(-doses[c]-doses[3]) for c in range(3)],axis=-1)


def _develop(drops, media):
    """Integrate the oversampled optical result at the paper's output DPI."""
    height,width=drops.shape[:2]
    oversample=media.oversampling
    result=np.empty((height,width,3),np.float32)
    for start in range(0,height,media.nozzle_rows):
        stop=min(height,start+media.nozzle_rows)
        reflectance=_fine_paper(drops,media,start,stop)
        result[start:stop]=reflectance.reshape(stop-start,oversample,width,oversample,3).mean(axis=(1,3))
    return Image.fromarray(np.rint(_linear_to_srgb(result).clip(0,1)*255).astype(np.uint8))


class PhotoPress:
    """Single-paper press state. An ejected sheet can be collected once."""

    def __init__(self, sheets, media=InkPaper()):
        if type(sheets) is not int or sheets < 0:
            raise ValueError("Invalid paper count")
        self.sheets=sheets
        self.media=media
        self.serial = 0
        self._active=False
        self._tray=None

    def submit(self, title, subtitle, photographs):
        photographs=tuple(photographs)
        if self._active or self._tray is not None:
            raise RuntimeError("Press or output tray occupied")
        if not self.sheets:
            raise RuntimeError("Load photo paper")
        if not 1 <= len(photographs) <= 3:
            raise ValueError("A contact sheet fits one to three frames")
        self.serial+=1
        paper=_page(title,subtitle,photographs,self.media.dpi)
        self._order=_requested_pulses(paper,self.media)
        self._deposited=np.zeros_like(self._order)
        self._base=list(motion.ASM_HOMING["home"])
        self._tape,self._spans=_plan(paper.shape,self.media,self.serial,self._base)
        _,_,_,deltas,self._channels=kpath.unpack(self._tape)
        self._deltas=np.asarray(deltas,dtype=np.float64).T
        self._starts=np.vstack((self._base,self._base+np.cumsum(self._deltas[:-1],axis=0)))
        self._column_positions=(np.arange(paper.shape[1],dtype=np.float64)+.5)*SHEET_MM[0]/paper.shape[1]
        self._inked_columns=np.zeros(paper.shape[1],dtype=bool)
        self._swath=0
        self._ack=self._cursor=self._runner_serial=self._rows=0
        self._time=0.
        self._active=True
        self.sheets-=1
        return self.serial

    @property
    def busy(self):
        return self._active

    def _deposit_travel(self, first_step, first_time, last_step, last_time):
        """Fire only the columns reached during ink-enabled kinematic motion."""
        top,bottom,_,_,y=self._spans[self._swath]
        ink_tool=motion.TOOLS.index("print")
        for index in range(first_step,min(last_step+1,len(self._deltas))):
            channels=self._channels
            duration=channels["dt"][index]
            if (channels["tool_mode"][index]!=kpath.TOOL_INK
                    or channels["tool_id"][index]!=ink_tool
                    or channels["tool_power"][index]<=0 or duration<=0):
                continue
            start=kpath.fraction(channels["interp_mode"][index],first_time/duration) if index==first_step else 0.
            end=kpath.fraction(channels["interp_mode"][index],last_time/duration) if index==last_step else 1.
            if end<=start:
                continue
            endpoints=self._starts[index]+np.asarray([start,end])[:,None]*self._deltas[index]
            paper_y=SHEET_MM[1]/2-1000*(endpoints[:,1]+motion.HEAD_DZ)
            if not np.allclose(paper_y,y,atol=1e-5) or np.min(endpoints[:,2])<.98:
                raise RuntimeError("Ink enabled outside its registered low-head swath")
            paper_x=SHEET_MM[0]/2+1000*(endpoints[:,0]+motion.TOOL_DX["print"])
            left=np.searchsorted(self._column_positions,min(paper_x)-1e-6)
            right=np.searchsorted(self._column_positions,max(paper_x)+1e-6,side="right")
            self._deposited[top:bottom,left:right]=self._order[top:bottom,left:right]
            self._inked_columns[left:right]=True

    def tick(self, seconds, hold=False):
        if not self._active or hold:
            return
        if not np.isfinite(seconds) or seconds <= 0:
            raise ValueError("Print ticks must advance physical time")
        pos,event,token,_,_,_,busy,cursor,t_in,base,serial=motion.run_tape(
            self._tape,self._ack,hold,self._cursor,self._time,self._base,self._runner_serial,seconds)
        self._base=base
        self.observe_motion(pos,event,token,busy,cursor,t_in,serial)

    def observe_motion(self, pos, event, token, busy, cursor, t_in, serial):
        """Input boundary of the paper card, called after a gantry turn."""
        if serial != self.serial:
            raise RuntimeError("Paper card received motion for another print order")
        if self._swath<len(self._spans):
            self._deposit_travel(self._cursor,self._time,cursor,t_in)
        self._cursor,self._time,self._runner_serial=cursor,t_in,serial
        if event == SHEET_SWATH:
            top,bottom,_,right,y=self._spans[token]
            end=motion._on_board(SHEET_MM,"print",(right,y))
            if (token!=self._swath or top!=self._rows or not self._inked_columns.all()
                    or not np.allclose(pos,(end["hx"],end["hz"],1),atol=1e-8)):
                raise RuntimeError("Gantry swath failed registration")
            self._rows=bottom
            self._swath+=1
            self._inked_columns.fill(False)
        elif event == SHEET_EJECT:
            if token!=self.serial or self._rows!=self._order.shape[0]:
                raise RuntimeError("Cannot eject an incomplete print")
            self._tray=_develop(self._deposited,self.media)
            drops=self._deposited.sum(axis=(0,1))
            self._receipt={"serial":serial,"sheets_remaining":self.sheets,"dpi":self.media.dpi,
                           "oversampling":self.media.oversampling,"swaths":len(self._spans),
                           "drops":drops.tolist(),"ink_ul":(drops*self.media.drop_pl/1e6).tolist(),
                           "drop_pl":self.media.drop_pl,"wick_mm":self.media.wick_mm,
                           "motion_seconds":kpath.duration(self._tape)}
            self._active=False
        elif not busy:
            raise RuntimeError("Print tape ended before sheet ejection")
        if event:
            self._ack=cursor+1

    def collect(self):
        if self._tray is None:
            return None
        sheet,self._tray=self._tray,None
        return sheet,self._receipt

    def inspect_paper(self, x, y, width, height):
        """Read deposited drops and pre-reduction reflectance for a paper patch."""
        if self._tray is None:
            raise RuntimeError("No developed sheet on the tray")
        rows,cols=self._deposited.shape[:2]
        if not (0<=x<x+width<=cols and 0<=y<y+height<=rows and width<=128 and height<=128):
            raise ValueError("Inspection patch must be inside the sheet and at most 128 by 128 sites")
        scale=self.media.oversampling
        halo=int(np.ceil(4*_spread_sigma(self.media)/scale))+1
        lo,hi=max(x-halo,0),min(x+width+halo,cols)
        fine=_fine_paper(self._deposited[:,lo:hi],self.media,y,y+height)
        return (self._deposited[y:y+height,x:x+width].copy(),
                fine[:,(x-lo)*scale:(x+width-lo)*scale].copy())

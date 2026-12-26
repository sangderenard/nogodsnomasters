"""Garden, perimeter and site-deck machines for the enlarged house lot."""
import math

import numpy as np

import connector_bin as cbin
from light_modifiers import _panel
from light_table_parts import _contact, _machine
from room_parts import _box


def lot_bounds(building,setbacks,depth_scale,courtyard_width):
    x0,x1,z0,z1=building
    west,east,rear,front=setbacks
    back,face=min(z0-rear,-7.30),z1+front
    extra=(face-back)*(depth_scale-1)
    return min(x0-west,-5.9)-courtyard_width,x1+east+courtyard_width,back-.46*extra,face+.54*extra


def _path(machine, name, points, width, zone):
    for index,(start,end) in enumerate(zip(points,points[1:])):
        a,b=np.asarray(start),np.asarray(end)
        length=np.linalg.norm(b-a)
        x,z=(a+b)/2
        u=(b-a)/length
        machine.parts.append(cbin._box(f"garden.{name}_{index}",(x,-.020,z),
            (length/2+.08,.024,width/2),((u[0],0,u[1]),(0,1,0),(-u[1],0,u[0])),
            "yard-paver",role="garden-path",garden_zone=zone))


def _brick_wall(machine, name, start, end, height, thickness=.23):
    a,b=np.asarray(start),np.asarray(end)
    length=np.linalg.norm(b-a)
    u=(b-a)/length
    axes=((u[0],0,u[1]),(0,1,0),(-u[1],0,u[0]))

    def brick(key,s0,s1,y0,y1,depth,across,material,role):
        p=a+(s0+s1)*u/2+across*np.array((-u[1],u[0]))
        machine.parts.append(cbin._box(f"garden.{name}.{key}",(p[0],(y0+y1)/2,p[1]),
            ((s1-s0)/2,(y1-y0)/2,depth/2),axes,material,role=role))

    brick("core",0,length,0,height,thickness,0,"rear-masonry-mortar","garden-wall")
    brick("coping",-.035,length+.035,height,height+.072,thickness+.085,0,"reference-gray","wall-coping")
    courses=math.ceil(height/.175)
    course=height/courses
    for row in range(courses):
        for index,s in enumerate(np.arange(-.29*(row%2),length,.58)):
            lo,hi=max(0,s+.005),min(length,s+.570)
            if hi-lo<.025:
                continue
            for face in (-1,1):
                brick(f"brick_{row}_{index}_{face}",lo,hi,row*course+.009,(row+1)*course-.006,
                      .020,face*(thickness/2+.003),f"rear-masonry-{(row+index)%3}","wall-facing")


def utility_court(machine,width):
    """Screen the low terminals and furnish the recessed bin and tool bay."""
    step=width-2.24
    _brick_wall(machine,"generator_screen",(-.10,.47),(step,.47),1.50)
    _brick_wall(machine,"service_court_return",(step,.47),(step,1.04),1.50)
    _brick_wall(machine,"service_court_front",(step,2.12),(width,2.12),1.50)
    _path(machine,"service_court_approach",[(-.50,1.61),(width-.32,1.61)],.92,"front_path")
    _path(machine,"service_court_floor",[(step+1.05,.15),(step+1.05,1.62)],1.94,"front_path")
    for i,(finish,role) in enumerate((("black_matte_paint","trash-bin"),("pvc-pipe-blue","recycling-bin"))):
        x=step+.51+i*.60
        machine.parts.append(_box(f"utility-court.bin_{i}",(x-.235,.064,.34),(x+.235,.90,.87),finish,
                                  role="yard-bin",home_module=role))
        machine.parts.append(_box(f"utility-court.lid_{i}",(x-.25,.88,.31),(x+.25,.948,.90),finish,
                                  role="bin-lid"))
        for side in (-1,1):
            machine.parts.append(cbin._lathe(f"utility-court.wheel_{i}_{side}",(x+side*.233,.093,.382),
                (side,0,0),[(0,0),(0,.092),(.045,.092),(.045,0)],"black-nylon",segments=16,role="bin-wheel"))
    x=width-.22
    machine.parts.append(_box("utility-court.tool_rack",(x-.10,.69,.37),(x+.08,.79,1.25),"studio-oak",
                             role="garden-tool-rack",home_module="garden-tool-rack"))
    for i,z in enumerate((.45,.78,1.10)):
        machine.parts.append(cbin._tube(f"utility-court.tool_{i}_handle",[(x-.065,.15,z),(x-.033,1.28,z)],
                                       .017,"door-panel",sides=10,role="garden-tool-handle"))
    machine.parts.append(_box("utility-court.spade",(x-.18,.027,.356),(x-.02,.251,.54),"blackened_steel",
                             role="garden-spade"))
    for i in range(6):
        z=.97+.044*i
        machine.parts.append(cbin._tube(f"utility-court.rake_tine_{i}",[(x-.074,.24,z),(x-.081,.106,z),
                                       (x-.148,.055,z)],.006,"galvanized-steel",sides=8,role="garden-rake"))


def _pickets(machine,prefix,left,right,z,leaf=None,*,along_depth=False):
    length=right-left
    if length<=.03:
        return
    attrs={"gate_leaf":leaf} if leaf else {}
    def local(x,y,depth):
        return (z-(depth-z),y,x) if along_depth else (x,y,depth)
    def board(name,a,b,material,**meta):
        if not along_depth:
            return _box(name,a,b,material,**meta)
        return _box(name,local(a[0],a[1],b[2]),local(b[0],b[1],a[2]),material,**meta)
    def axis(u,v,w):
        return (-w,v,u) if along_depth else (u,v,w)
    count=max(1,math.ceil(length/.143))
    for i in range(count):
        x=left+(i+.5)*length/count
        machine.parts.append(board(f"{prefix}.slat_{i}",(x-.044,.077,z-.016),(x+.044,.962,z+.016),
                                  "white-enamel",role="picket",**attrs))
        machine.parts.append(cbin._box(f"{prefix}.tip_{i}",local(x,.962,z),(.031,.031,.015),
            (axis(.70710678,.70710678,0),axis(-.70710678,.70710678,0),axis(0,0,1)),
            "white-enamel",role="picket-tip",**attrs))
    for i,y in enumerate((.285,.764)):
        machine.parts.append(board(f"{prefix}.cross_{i}",(left,y-.037,z-.061),(right,y+.037,z-.016),
            "white-enamel",role="gate-rail" if leaf else "garden-wall",**attrs))
    if not leaf:
        for i,x in enumerate(np.linspace(left,right,math.ceil(length/2.3)+1)[1:-1]):
            machine.parts.append(board(f"{prefix}.upright_{i}",(x-.045,0,z-.112),(x+.045,1.06,z-.022),
                                      "white-enamel",role="gate-post"))


def _street_front(machine,lo,hi,z,path,drive,drive_width):
    gates=[]
    cursor=lo
    for name,center,width,style,zone in (("mail_entry",path,1.50,"picket","front_path"),
                                          ("vehicle_entry",drive,drive_width,"pipe","driveway")):
        _pickets(machine,"garden.fence_"+name,cursor,center-width/2-.045,z)
        gate=_gate(machine,name,center,z,width,height=1.04,style=style)
        gate.update(from_zone=zone,to_zone="street_verge")
        gates.append(gate)
        cursor=center+width/2+.045
    _pickets(machine,"garden.fence_end",cursor,hi,z)
    machine.parts.append(_box("garden.verge",(lo,-.055,z+.04),(hi,.006,z+1.32),
                              "yard-paver",role="garden-path",garden_zone="street_verge"))
    x=path+1.06
    for name,low,high,mat in (
        ("post",(-.05,0,.22),(.05,1.15,.32),"white-enamel"),
        ("box",(-.137,1.08,.08),(.137,1.29,.565),"black_anodize"),
        ("door",(-.135,1.081,.565),(.135,1.29,.581),"galvanized-steel"),
        ("flag_staff",(.138,1.17,.36),(.151,1.55,.38),"cable-band-red"),
        ("flag",(.138,1.48,.38),(.151,1.55,.49),"cable-band-red")):
        machine.parts.append(_box("garden.mailbox."+name,np.array(low)+(x,0,z),np.array(high)+(x,0,z),mat,
                                  role="gate-post" if name=="post" else "mailbox",home_module="mailbox",
                                  parts_mailbox=name=="door"))
    return gates


def _gate(machine,name,center,z,width,*,height=1.93,open_deg=0.,style="iron"):
    left=center-width/2
    for side,x in (("left",left),("right",left+width)):
        machine.parts.append(_box(f"garden.{name}.post_{side}",(x-.045,0,z-.052),
                                  (x+.045,height+.15,z+.052),"white-enamel" if style=="picket" else "blackened_steel",
                                  role="gate-post"))
    angle=math.radians(open_deg)
    along=np.array((math.cos(angle),0.,-math.sin(angle)))
    across=np.array((math.sin(angle),0.,math.cos(angle)))
    up=np.array((0.,1.,0.))
    hinge=np.array((left+.055,0,z))
    span=width-.11
    leaf_at=hinge+along*span/2+up*(height+.072)/2
    leaf=cbin._box(f"garden.{name}.leaf",leaf_at,(span/2,(height-.072)/2,.029),(along,up,across),
                  "blackened_steel",role="door-leaf",render_primitive=False,garden_gate=True,
                  joint={"type":"revolute","axis":[0,1,0],"limit_deg":[0,100],"value_deg":open_deg,
                         "action":"open","origin_offset":(hinge-leaf_at).tolist()})
    machine.parts.append(leaf)
    if style=="pipe":
        # Welded horizontal boom with a diagonal tube returning to the hinge upright.
        for label,p,q,radius in (("boom",(0,.94),(span,.94),.037),
                                ("brace",(0,.21),(span*.89,.94),.024),
                                ("upright",(0,.15),(0,1.05),.036)):
            machine.parts.append(cbin._tube(f"garden.{name}.{label}",
                [hinge+along*u+up*v for u,v in (p,q)],radius,"galvanized-steel",
                role="welded-gate-tube",gate_leaf=leaf.identity))
        for i,y in enumerate((.23,.88)):
            machine.parts.append(cbin._lathe(f"garden.{name}.sleeve_{i}",hinge+up*y,up,
                [(0,.036),(0,.048),(.08,.048),(.08,.036)],"blackened_steel",gate_leaf=leaf.identity))
    elif style=="picket":
        _pickets(machine,"garden."+name,hinge[0],hinge[0]+span,z,leaf.identity)
    else:
        for i,u in enumerate(np.linspace(.01,span-.01,12)):
            peak=height+.10*math.sin(math.pi*u/span)
            machine.parts.append(cbin._lathe(f"garden.{name}.picket_{i}",hinge+along*u+up*.073,up,
                                  [(0,.012),(peak-.12,.012),(peak-.09,.025),(peak-.066,0)],
                                  "blackened_steel",segments=8,role="iron-gate-picket",gate_leaf=leaf.identity))
        for index,y in enumerate((.14,height*.51,height-.11)):
            machine.parts.append(cbin._box(f"garden.{name}.rail_{index}",hinge+along*span/2+up*y,
                                           (span/2,.014,.015),(along,up,across),"blackened_steel",
                                           role="iron-gate-rail",gate_leaf=leaf.identity))
    for part in machine.parts:
        if part.attributes.get("gate_leaf")==leaf.identity:
            machine.lines.append(_contact(f"{part.identity}.fastened",leaf.identity,part.identity))
    return {"id":name,"center_xz_m":[center,z],"clear_m":span,"height_m":2.35,"leaf_height_m":height}


def _broadleaf(machine, x, z, *, name="specimen_tree", scale=1., phase=0., walk=True):
    for index,(dx,dz,top) in enumerate(((0,0,6.05),(1.27,.34,5.50),(-1.1,-.63,5.38),
                                       (.62,-1.14,5.17),(-.73,1.23,5.28))):
        dx,dz=scale*(dx*math.cos(phase)-dz*math.sin(phase)),scale*(dx*math.sin(phase)+dz*math.cos(phase))
        top*=scale
        base=(x,.026,z) if index==0 else (x,2.39*scale,z)
        tip=(x+dx,top-.47*scale,z+dz)
        machine.parts.append(cbin._tube(f"garden.{name}.branch_{index}",[base,
            (x+dx*.36,top*.65,z+dz*.36),tip],scale*(.21 if index==0 else .081),
            "door-panel",sides=12,role="tree-trunk" if index==0 else "tree-branch",
            home_module="specimen-broadleaf"))
    for index,angle in enumerate(np.linspace(0,2*math.pi,14,endpoint=False)):
        cx,cz=x+1.50*scale*math.cos(angle+phase),z+1.36*scale*math.sin(angle+phase)
        cy=scale*(4.27+.46*math.sin(angle*3+phase))
        r=scale*(1.15+.18*math.sin(angle*2+.70+phase))
        machine.parts.append(cbin._lathe(f"garden.{name}.crown_{index}",(cx,cy,cz),(0,1,0),
            [(0,0),(.18*scale,.61*r),(.56*scale,r),(1.05*scale,r*.82),(1.46*scale,.51*r),(1.69*scale,0)],
            "garden-leaf" if index%3 else "garden-leaf-light",segments=15,role="tree-canopy"))
    machine.parts.append(cbin._lathe(f"garden.{name}.crown_center",(x,4.54*scale,z),(0,1,0),
        [(h*scale,r*scale) for h,r in ((0,0),(.23,1.25),(.84,1.56),(1.40,1.33),(1.83,.55),(1.96,0))],"garden-leaf",segments=22,
        role="tree-canopy"))
    if not walk:
        return
    for i,angle in enumerate(np.linspace(0,2*math.pi,32,endpoint=False)):
        r=3.24
        p=(x+r*math.cos(angle),-.022,z+r*math.sin(angle))
        machine.parts.append(cbin._box(f"garden.tree_walk_{i}",p,(.33,.026,.46),
            ((-math.sin(angle),0,math.cos(angle)),(0,1,0),(-math.cos(angle),0,-math.sin(angle))),
            "yard-paver",role="garden-path",garden_zone="front_path"))


def _pond_float(machine,x,z):
    """Float, limit switch and sealed plugs at the ends of the buried loop."""
    from light_table_parts import _port
    from pvc_parts import pipe_route

    name="garden.pond.float"
    x,z=x-1.54,z+.38
    float_world=(x,-.078,z)
    head=(x,.12,z)
    coil=(x-.39,-.09,z+.66)
    float_socket=(x,.083,z+.08)
    coil_socket=(coil[0],.040,coil[2])
    machine.parts.extend((
        cbin._lathe(f"{name}.ball",float_world,(0,1,0),
                    [(-.061,0),(-.038,.056),(0,.073),(.045,.050),(.061,0)],
                    "cable-band-yellow",role="pond-float-ball"),
        cbin._tube(f"{name}.guide",[(x,-.28,z),(x,.08,z)],.011,"nickel-plate",role="float-guide"),
    ))
    switch=_box(f"{name}.switch",(x-.061,.074,z-.04),(x+.061,.155,z+.047),
                "black-nylon",role="pond-float-switch",pond_float=head)
    valve=_box("garden.pond.fill_valve",(coil[0]-.075,coil[1]-.059,coil[2]-.066),
               (coil[0]+.075,coil[1]+.064,coil[2]+.066),"galvanized-steel",
               role="pond-fill-solenoid",pond_fill=True,fluid="water",normally_closed=True)
    fill=(x+.09,.038,z-.16)
    outlet=cbin._lathe("garden.pond.fill_outlet",fill,(0,1,0),
                       [(0,.017),(.055,.017),(.062,.009)],"nickel-plate",role="pond-fill-outlet",
                       fluid="water",air_gap=True)
    from dataclasses import asdict
    import pcb

    circuit=pcb.Signal("i64",1,1,8.,"sealed low-voltage pond level contact")
    for part,key,direction,port in ((switch,"pond-float-switch","out","contact"),
                                    (valve,"pond-fill-valve","in","coil")):
        chip=pcb.Chip(key,"nodus",(pcb.Pin(port,direction,circuit),),source="Pond float level circuit")
        part.attributes["pcb_machine"]=asdict(pcb.Machine(key,[pcb.Board("control",[chip])],
                                                 [pcb.Connector(port,f"{key}.{port}",kind="MX150-sealed")]))
    machine.parts.extend((switch,valve,outlet))
    _port(switch,"switched_24v","pond-float-24v",float_socket,(0,0,1),.006,role="float-contact-out")
    _port(valve,"coil_24v","pond-float-24v",coil_socket,(0,0,1),.006,role="fill-coil-in")
    pins=[{"label":"24 V switched","wire":"red"},{"label":"24 V return","wire":"black"}]
    for key,point in (("float",float_socket),("fill",coil_socket)):
        for gender,axis in (("male",(0,0,-1)),("female",(0,0,1))):
            machine.parts.extend(cbin.molex(f"{name}.{key}_{gender}",point,axis,(0,1,0),
                                            family="MX150-sealed",rows=1,cols=2,gender=gender,
                                            material="black-nylon",pinout=pins,wire_lead=0.))
    depth=-.45
    xy=[float_socket,(x,depth,float_socket[2]),(coil_socket[0],depth,float_socket[2]),
        (coil_socket[0],depth,coil_socket[2]),coil_socket]
    conduit,path=pipe_route(f"{name}.outdoor_conduit",xy,bore_m=.025,wall_m=.003,
                            bend_radius_m=.08,finish="greywater",circuit="pond-float-24v")
    machine.parts.extend(conduit)
    for label,offset,material in (("switched",-.003,"cable-band-red"),("return",.003,"black-nylon")):
        points=[(a+offset,b,c) for a,b,c in path]
        machine.parts.append(cbin._tube(f"{name}.{label}_wire",points,.0015,material,
                                       role="pond-float-conductor",circuit="pond-float-24v"))
    from light_table_parts import MachineLine
    machine.lines.append(MachineLine(f"{name}.fill_coil",switch.identity,valve.identity,
                         constraint="flexible-cable",radius=.003,circuit_identity="pond-float-24v",
                         material="black-nylon",attributes={"in_view":False,"transport_domain":"electrical",
                         "outdoor_rated":True,"buried_conduit":True,"connector_family":"MX150-sealed"}))


def _pond_irrigation(machine,x,z):
    from light_table_parts import _port

    prefix="garden.pond.irrigation"
    intake=(x-1.32,-.20,z-.55)
    base=(x-2.55,.105,z-.83)
    suction=(base[0]+.16,base[1],base[2])
    discharge=(base[0]-.18,base[1],base[2])
    screen=cbin._lathe(f"{prefix}.pickup",intake,(0,1,0),
                       [(0,.034),(.018,.064),(.09,.064),(.101,.043)],
                       "stainless-sheet",role="pond-irrigation-pickup",fluid="water")
    _port(screen,"out","water",intake,(0,-1,0),.0254,role="pump-suction")
    pump=cbin._lathe(f"{prefix}.pump",base,(-1,0,0),
                     [(-.16,.036),(-.12,.092),(.04,.092),(.08,.065),(.18,.044)],
                     "galvanized-steel",role="pond-irrigation-pump",fluid="water",initial_power=False)
    _port(pump,"in","water",suction,(1,0,0),.0254,role="pump-suction")
    _port(pump,"out","water",discharge,(-1,0,0),.0254,role="pump-discharge")
    px,_,pz=base
    machine.parts.extend((screen,pump,_box(f"{prefix}.pad",(px-.23,-.025,pz-.14),
                          (px+.25,.027,pz+.14),"yard-paver",role="pump-pad")))


def _pond(machine,x,z):
    center=(x,-.367,z)
    axis=(0,1,0)
    machine.parts.extend((
        cbin._lathe("garden.pond.basin",center,axis,[(0,1.64),(0,1.94),(.26,2.10),(.35,2.16),
                    (.35,1.88),(.24,1.81),(.07,1.64),(0,1.64)],"reference-gray",
                    segments=56,role="pond-basin",home_module="garden-pond"),
        cbin._lathe("garden.pond.floor",(x,-.285,z),axis,[(0,0),(0,1.69),(.028,1.69),(.028,0)],
                    "bath-tile",segments=52,role="pond-floor"),
        cbin._lathe("garden.pond.water",(x,-.073,z),axis,[(0,0),(0,1.86),(.022,1.86),(.022,0)],
                    "garden-water",segments=56,role="pond-water",fluid="water",fluid_volume_l=2100.),
    ))
    # What a walker stands on round the water: the concrete rim out to the turf, and a step down on the basin's
    # sloping side. The round basin is drawn above; these are its walk surfaces, four strips and four across the corners.
    for name,top,strip,corner in (("rim",-.017,(1.76,2.18,2.18),(1.80,2.50,.75)),
                                      ("step",-.137,(1.55,1.86,.95),(1.55,1.88,.80))):
        for i in range(4):
            u,v=(1,0,-1,0)[i],(0,1,0,-1)[i]
            for kind,a,b,half,(p,q) in (("strip",*strip,(u,v)),("corner",*corner,((u-v)*2**-.5,(u+v)*2**-.5))):
                r=(a+b)/2
                machine.parts.append(cbin._box(f"garden.pond.{name}_{kind}_{i}",(x+r*p,top-.01,z+r*q),
                    ((b-a)/2,.01,half),((p,0,q),(0,1,0),(-q,0,p)),"reference-gray",role="pond-step",
                    render_primitive=False,garden_zone="pond"))
    from dataclasses import asdict
    from blueprint_machine import fiber_port
    from garden_services import timing_button
    from geometry_feed import add_receiver
    import ic_parts
    import print_labels
    from pond_rows import board

    # The valve and controller stay above grade and clear of the apron.
    at=(x-1.85,.63,z+1.95)
    machine.parts.extend((
        _box("garden.pond.control",(at[0]-.24,.40,at[2]-.11),
             (at[0]+.24,.82,at[2]+.11),"galvanized-steel",pond_control="program"),
        _box("garden.pond.stop",(at[0]-.27,.78,at[2]+.11),(at[0]-.18,.87,at[2]+.17),
             "cable-band-red",pond_control="shutoff"),
        cbin._lathe("garden.pond.nozzle",(x,-.025,z),axis,[(0,.04),(.11,.02),(.13,.012)],
                    "nickel-plate",role="pond-nozzle",fluid="water",fluid_volume_l=.08),
        cbin._lathe("garden.pond.jet",(x,.105,z),axis,[(0,.012),(.17,.013),(.34,.008),(.49,.004)],
                    "garden-water",role="pond-jet",segments=20),
    ))
    clock_at=(at[0]+.15,.79,at[2]+.111)
    clock=cbin.modular_jack("garden.pond.clock_in",clock_at,(0,0,1),(0,1,0))
    clock[0].attributes["pond_clock_input"]=True
    machine.parts.extend(clock)
    machine.parts.append(print_labels.decal("garden.pond.clock_label","CLOCK IN",
                        (clock_at[0]-.028,clock_at[1]-.021,clock_at[2]),(1,0,0),(0,0,1),.005))
    spill_at=(at[0]-.02,.786,at[2]+.111)
    machine.parts.append(cbin._lathe("garden.pond.spill_selector",spill_at,(0,0,1),
                         [(0,0),(0,.018),(.006,.018),(.012,.014),(.018,.014),(.018,0)],
                         "cable-band-blue",role="pond-spill-selector",pond_spill_control=True))
    machine.parts.append(print_labels.decal("garden.pond.spill_label","SPILL",
                        (spill_at[0],spill_at[1]-.029,spill_at[2]),(1,0,0),(0,0,1),.006,ink="pad-black"))
    timing_button(machine,"garden.pond","water",(at[0],.465,at[2]+.111),ink="pad-black")
    for index,stage in enumerate(("water","pipe","valve")):
        identity=f"garden.pond.{stage}"
        sx=at[0]+(index-1)*.13
        design=board(stage)
        controls={"pond_socket":stage}
        if stage=="water":
            add_receiver(design,"garden.pond.geometry_updates","pond")
            fiber_port(machine,"geometry_updates",(at[0]-.14,.75,at[2]-.11),(0,0,-1),"geometry_pond_in",
                       identity="garden.pond.geometry_updates")
            controls["geometry_receiver"]="pond"
        circuit=_box(identity+".board",(sx-.054,.50,at[2]+.109),(sx+.054,.74,at[2]+.116),
                     "fr4-laminate",pcb_machine=asdict(design),**controls)
        socket,seat=ic_parts.zif(identity+".socket",(sx,.61,at[2]+.116),(1.,0.,0.),(0.,0.,1.),
                                 pins=24,locked=False)
        card=ic_parts.dip(identity+".insert",ic_parts.seat_at(seat,ic_parts.ROW_DIP_PINS),
                          (1.,0.,0.),(0.,0.,1.),pins=ic_parts.ROW_DIP_PINS,marking=stage.upper())
        socket[0].attributes["exposed_chip_socket"]={"board":circuit.identity,"chip":card[0].identity,
                                                    "label":f"Pond {stage} slot"}
        machine.parts.extend((circuit,*socket,*card))
    _pond_float(machine,x,z)
    _pond_irrigation(machine,x,z)
    directions=[(math.cos(t),math.sin(t)) for t in np.linspace(0,2*math.pi,57)]
    inner=[(x+2.09*u,-.016,z+2.09*v) for u,v in directions]
    outer=[(x+2.18*u/max(abs(u),abs(v)),-.017,z+2.18*v/max(abs(u),abs(v))) for u,v in directions]
    for i in range(len(inner)-1):
        machine.parts.append(_panel(f"garden.pond.apron_{i}",outer[i],outer[i+1],inner[i+1],inner[i],
                                   "reference-gray",role="pond-edge"))


def _lab_arbor(machine,deck):
    left,right,back,face=deck
    if face-back<2.3:
        return
    x0,x1=left+.52,right-.52
    z0,z1=back+.54,face-.34
    height=2.68
    prefix="garden.lab_arbor"
    posts=[]
    for side,x in (("west",x0),("east",x1)):
        for row,z in enumerate((z0,(z0+z1)/2,z1)):
            part=_box(f"{prefix}.post_{side}_{row}",(x-.078,-.039,z-.078),
                      (x+.078,height,z+.078),"pine-framing",role="arbor-post",
                      **({"home_module":"lab-terrace-arbor"} if side=="west" and row==0 else {}))
            machine.parts.append(part)
            posts.append(part)
            machine.parts.append(_box(f"{prefix}.shoe_{side}_{row}",(x-.097,-.041,z-.097),
                                      (x+.097,.044,z+.097),"galvanized-steel",role="post-shoe"))
    girders=[]
    for row,z in enumerate((z0,(z0+z1)/2,z1)):
        girder=_box(f"{prefix}.girder_{row}",(x0-.24,height-.039,z-.062),
                    (x1+.24,height+.15,z+.062),"pine-framing",role="arbor-girder")
        machine.parts.append(girder)
        girders.append(girder)
        for post in (posts[row],posts[row+3]):
            machine.lines.append(_contact(f"{post.identity}.to_girder",post.identity,girder.identity))
    rafters=[]
    count=math.ceil((x1-x0)/.43)+1
    for index,x in enumerate(np.linspace(x0-.11,x1+.11,count)):
        rafter=_box(f"{prefix}.rafter_{index}",(x-.045,height+.15,z0-.235),
                     (x+.045,height+.268,z1+.235),"pine-framing",role="arbor-rafter")
        machine.parts.append(rafter)
        rafters.append(rafter)
        for row,girder in enumerate(girders):
            machine.lines.append(_contact(f"{rafter.identity}.bearing_{row}",rafter.identity,girder.identity))
    for index,z in enumerate(np.linspace(z0-.025,z1+.025,9)):
        lath=_box(f"{prefix}.lath_{index}",(x0-.209,height+.268,z-.024),
                  (x1+.209,height+.313,z+.024),"pine-framing",role="arbor-lath")
        machine.parts.append(lath)
        for row in (0,len(rafters)//2,len(rafters)-1):
            rafter=rafters[row]
            machine.lines.append(_contact(f"{lath.identity}.fixed_{row}",lath.identity,rafter.identity))
    _arbor_pothos(machine,prefix,x0,x1,z0,z1,height)


def _arbor_pothos(machine,prefix,x0,x1,z0,z1,height):
    """Two pothos vines on the arbor, each its own plant object: up a front post, along the girder, out over the laths."""
    from plant_objects import trained, vine

    def climb(x,inward):
        # Round the post on its outside faces, once and a half on the way up.
        r=.105
        return [(x+r*math.cos(t),.03+(height-.08)*u,z1+r*math.sin(t))
                for u in np.linspace(0.,1.,22) for t in (math.pi/2+inward*3*math.pi*u,)]

    top=height+.355
    middle=(z0+z1)/2
    west=climb(x0,1)+[(x0+.10,height+.17,z1+.09),(x0+.16,top,z1-.08),(x0+.55*(x1-x0),top+.01,z1-.32),(x0+.80*(x1-x0),top,middle)]
    east=climb(x1,-1)+[(x1-.10,height+.17,z1+.09),(x1-.14,top,z1-.10),(x1-.30,top+.01,middle),(x0+.45*(x1-x0),top,z0+.25)]
    trained(machine,"Arbor pothos",[
        vine(west,step=.19,seed=1,grown=.62,leaf=.15,trail=((.55,.75),(.70,1.05),(.86,.60))),
        vine(east,step=.19,seed=2,grown=.40,leaf=.14,trail=((.60,.90),(.80,.70)))],f"{prefix}.pothos",tended=.5)


def gardens(site,building,front_x,front_door_z,lab,drive_outer_x, *, shed_xz=None, coop_bounds=None, arbor_back=None,
            freight_apron_x=None):
    """Enclose two side courtyards between the front approach and the rear garden."""
    a,b,c,d=site
    x0,x1,z0,z1=building
    machine=_machine("estate-garden","House courtyards","Two walled side gardens, a gated private lawn and front paths.")
    divider=z0-1.62
    court_front=front_door_z+.44
    rear_walk_z=z0-.58
    lo,hi=a+.18,b-.18
    west_inner,east_inner=x0-.52,drive_outer_x+.36
    wall_height=2.20
    width=1.52
    west_gate,east_gate=west_inner-1.20,east_inner+1.20
    court_specs=(("west",lo,west_inner,west_inner,west_gate),
                 ("east",east_inner,hi,east_inner,east_gate))
    drive_half=min(1.43,.39*(b-x1))
    gates=_street_front(machine,lo,hi,d-1.32,front_x,drive_outer_x-drive_half,2*drive_half+.26)
    for side,x in (("west",lo),("east",hi)):
        _pickets(machine,f"garden.fence_{side}",court_front,d-1.32,x,along_depth=True)
        machine.parts.append(_box(f"garden.fence_{side}.corner",(x-.052,0,d-1.372),(x+.052,1.09,d-1.268),
                                  "white-enamel",role="gate-post"))
    openings=[]
    courts={}
    for name,left,right,inner,x in court_specs:
        zone=f"{name}_courtyard"
        outer=left if name=="west" else right
        courts[zone]={"bounds_xz_m":[left,right,divider,court_front],"rear_wall_height_m":wall_height,
                      "side_wall_height_m":wall_height,"street_wall_height_m":.68}
        _brick_wall(machine,f"{name}_court_outer",(outer,divider),(outer,court_front),wall_height)
        for side,zmin,zmax in (("rear",divider,rear_walk_z-.69),("front",rear_walk_z+.69,court_front)):
            _brick_wall(machine,f"{name}_court_inner_{side}",(inner,zmin),(inner,zmax),wall_height)
        for side,u,v in (("left",left,x-width/2),("right",x+width/2,right)):
            _brick_wall(machine,f"{name}_court_front_{side}",(u,court_front),(v,court_front),.68)
        front_gate=_gate(machine,f"{name}_court_entry",x,court_front,width,height=.81,open_deg=92.)
        front_gate.update(from_zone="front_path",to_zone=zone)
        back_gate=_gate(machine,f"{name}_garden_gate",x,divider,width)
        back_gate.update(from_zone=zone,to_zone="private_garden")
        gates.extend((front_gate,back_gate))
        openings.append({"id":f"{name}_court_rear_passage","zone":zone,"at_xz_m":[inner,rear_walk_z]})
        _path(machine,f"{name}_middle_walk",[(x,divider),(x,court_front)],1.36,zone)
        _path(machine,f"{name}_court_connector",[(inner,rear_walk_z),(x,rear_walk_z)],1.28,zone)
    for name,p,q in (("west_perimeter",(lo,c+.21),(lo,divider)),
                     ("east_perimeter",(hi,c+.21),(hi,divider)),
                     ("rear_perimeter",(lo,c+.21),(hi,c+.21)),
                     ("divider_west",(lo,divider),(west_gate-width/2,divider)),
                     ("divider_center",(west_gate+width/2,divider),(east_gate-width/2,divider)),
                     ("divider_east",(east_gate+width/2,divider),(hi,divider))):
        if freight_apron_x is not None and name.startswith("divider_"):
            opening_left,opening_right=freight_apron_x
            if p[0]<opening_right and q[0]>opening_left:
                if p[0]<opening_left:
                    _brick_wall(machine,name+"_west",p,(opening_left,divider),wall_height)
                if opening_right<q[0]:
                    _brick_wall(machine,name+"_east",(opening_right,divider),q,wall_height)
                continue
        _brick_wall(machine,name,p,q,wall_height)
    _path(machine,"rear_entry_gallery",[(west_inner,rear_walk_z),(east_inner,rear_walk_z)],1.22,"rear_path")
    junction_z=front_door_z+2.25
    _path(machine,"front_cross",[(west_gate,junction_z),(front_x,junction_z),(east_gate,junction_z)],
          1.30,"front_path")
    _path(machine,"service_court_walk",[(x0+.66,junction_z),(x0+.66,1.61)],.92,"front_path")
    for name,x in (("west",west_gate),("east",east_gate)):
        _path(machine,f"{name}_forecourt_walk",[(x,court_front),(x,junction_z)],1.36,"front_path")
    center_x=(x0+x1)/2
    rear_cross=(c+divider)/2
    for name,x in (("west",west_gate),("east",east_gate)):
        _path(machine,f"{name}_rear",[(x,divider),(x,rear_cross),(center_x,rear_cross)],1.36,"private_garden")
    _path(machine,"private_lawn_walk",[(center_x,rear_cross),(center_x,c+1.40)],1.34,"private_garden")
    if shed_xz is not None:
        from garden_shed import DEPTH, DOOR_HEIGHT, DOOR_WIDTH, DOOR_X, WIDTH

        x, z = shed_xz
        door_x = x + DOOR_X
        for name, threshold, outside in (("rear",z,z-.69), ("front",z+DEPTH,z+DEPTH+.69)):
            _path(machine,f"shed_{name}_approach",[(center_x,outside),(door_x,outside)],
                  1.40,"private_garden")
            gates.append({"id":f"garden_shed_{name}", "center_xz_m":[door_x,threshold],
                          "from_zone":"private_garden", "to_zone":"garden_shed",
                          "clear_m":DOOR_WIDTH-.05, "height_m":DOOR_HEIGHT,
                          "door_prefix":f"garden_shed/shell/garden-shed.{name}_door."})

    # Stagger two groves behind the crosswalk. Reserve the shed, its beds and
    # the straight path up the middle even when the lot dimensions change.
    grove=[]
    for side,edge,sign in (("west",lo,1),("east",hi,-1)):
        for k,(inset,back,scale) in enumerate(((3.3,3.4,.86),(8.3,5.7,1.04),(13.5,3.2,.79),(4.2,8.2,.73))):
            x,z=edge+sign*inset,c+back
            radius=scale*2.9
            if z+radius>rear_cross-.75 or abs(x-center_x)<radius+1.: continue
            if shed_xz and shed_xz[0]-radius<x<shed_xz[0]+WIDTH+7.7+radius and z+radius>shed_xz[1]-1.: continue
            if coop_bounds:
                left, right, back, front = coop_bounds
                if left-radius < x < right+radius and back-radius < z < front+radius:
                    continue
            _broadleaf(machine,x,z,name=f"rear_{side}_{k}",scale=scale,phase=sign*(k+.4),walk=False)
            grove.append([x,z])

    # The two gardens occupy the flanks of the house. The rear is private lawn.
    parterre_left=lo+1.45
    parterre_right=west_gate-1.3
    parterre_mid=(parterre_left+parterre_right)/2
    _path(machine,"formal_cross",[(lo+.68,1.04),(west_gate,1.04)],1.02,"west_courtyard")
    _path(machine,"formal_axis",[(parterre_mid,-2.77),(parterre_mid,5.16)],.85,"west_courtyard")
    for row,z in enumerate((-2.29,3.15)):
        for col,(left,right) in enumerate(((parterre_left,parterre_mid-.61),(parterre_mid+.61,parterre_right))):
            for edge,edge_z in (("near",z-.77),("far",z+.77)):
                _brick_wall(machine,f"parterre_{row}_{col}_{edge}",(left,edge_z),(right,edge_z),.43,.16)
            for k,px in enumerate(np.linspace(left+.40,right-.40,3)):
                machine.parts.append(cbin._lathe(f"garden.boxwood_{row}_{col}_{k}",(px,-.007,z),(0,1,0),
                    [(0,.28),(.13,.40),(.41,.41),(.58,.33),(.60,.18),(.61,0)],
                    "garden-leaf" if (row+col+k)%2 else "garden-leaf-light",segments=14,role="clipped-boxwood"))
    for j,px in enumerate(np.linspace(parterre_left+.16,parterre_right-.02,17)):
        pz=6.24+.35*math.sin(j*.47)
        machine.parts.append(cbin._lathe(f"garden.english_border_{j}",(px,-.008,pz),(0,1,0),
            [(0,.13),(.12,.30),(.37,.26),(.50,.13),(.53,0)],
            ("garden-leaf-light","garden-leaf","bed-throw")[j%3],segments=12,role="mixed-border"))

    pond_x=hi-2.76
    pond_z=.95
    _pond(machine,pond_x,pond_z)
    _path(machine,"pond_approach",[(east_gate,pond_z),(pond_x-2.40,pond_z)],1.12,"east_courtyard")
    # Stepping stones along the pond's open lip are the pond room's floor.
    _path(machine,"pond_rim",[(pond_x-2.05,pond_z-1.0),(pond_x-2.05,pond_z+1.0)],.34,"pond")
    for j,z in enumerate((pond_z-2.75,pond_z+2.75)):
        _brick_wall(machine,f"pond_border_{j}",(pond_x-1.73,z),(hi-.46,z),.56,.18)
    tree=(x0+5.35,min(d-4.12,front_door_z+7.7))
    _broadleaf(machine,*tree)
    tree_gate=(tree[0]+.92,junction_z+.74)
    _path(machine,"tree_approach",[(tree[0]+1.01,junction_z),tree_gate],1.04,"front_path")
    _path(machine,"tree_lawn_walk",[tree_gate,(tree[0]+.32,junction_z+1.56),(tree[0],tree[1]-3.24)],1.04,"front_tree")
    for i,x in enumerate((tree[0]-4.4,tree[0]+4.4)):
        _brick_wall(machine,f"front_courtyard_{i}",(x,junction_z+.45),(x,junction_z+3.05),.61,.20)
    # A small steel hare on its own lawn plinth.
    hare_x,hare_z=tree[0]+4.72,tree[1]+.92
    machine.parts.append(_box("garden.hare.plinth",(hare_x-.34,-.009,hare_z-.27),
                              (hare_x+.34,.18,hare_z+.27),"reference-gray",role="sculpture-plinth"))
    machine.parts.append(cbin._lathe("garden.hare.body",(hare_x,.17,hare_z),(0,1,0),
        [(0,.13),(.11,.26),(.38,.23),(.54,.13),(.66,.14),(.82,.05),(.82,0)],
        "olive-drab-anodise",segments=24,role="garden-sculpture",home_module="steel-hare"))
    for i,side in enumerate((-1,1)):
        machine.parts.append(cbin._tube(f"garden.hare.ear_{i}",[(hare_x+side*.057,.87,hare_z),
            (hare_x+side*.11,1.13,hare_z-.075),(hare_x+side*.168,1.33,hare_z-.079)],
            .048,"olive-drab-anodise",sides=12,role="garden-sculpture"))
    if lab:
        left,right,back,face=lab
        # the arbor stands in front of the garage's front bay; the terrace's slab under both is the lab's roof
        arbor=(left,right,max(back,arbor_back or back),face)
        _lab_arbor(machine,arbor)
        machine.parts.extend((
            _box("garden.lab_terrace.slab",(left,-.205,back),(right,-.042,face),
                 "concrete",role="lab-structural-deck",home_module="lab-terrace",garden_zone="lab_arbor"),
            _panel("garden.lab_terrace.wearing_surface",(left,-.004,back),(right-.16,-.036,back),
                 (right-.16,-.040,face),(left,-.009,face),"yard-paver",role="lab-terrace-paving",
                 panel_thickness_m=.015,infiltration=False,drainage="linear"),
            _box("garden.lab_terrace.drain",(right-.15,-.114,back),(right-.023,-.082,face),
                 "galvanized-steel",role="terrace-drain"),
        ))
        for i,z in enumerate(np.arange(back+.14,face,.21)):
            machine.parts.append(_box(f"garden.lab_terrace.grate_{i}",(right-.153,-.039,z),
                 (right-.016,-.022,min(face,z+.082)),"blackened_steel",role="drain-grate"))
        machine.parts.append(cbin._tube("garden.lab_terrace.storm_outlet",
            [(right-.085,-.111,face-.21),(right-.085,-.27,face-.21),(right+.68,-.36,face+.12)],
            .031,"pvc-pipe-grey",role="stormwater-outlet",service_layer="water"))
        machine.parts.append(_box("garden.lab_terrace.gravel_outfall",(right+.48,-.41,face-.12),
            (right+.94,-.17,face+.45),"yard-paver",role="terrace-gravel-outfall"))
    # Outdoor rooms: places people set apart for a theme. Each is an enclosing box; its walls and gates
    # are the garden's own brick walls, fences and gates. Bounds are [x0,x1,z0,z1] in site metres.
    def walls(*prefixes):
        names=sorted({p.identity.split(".")[1] for p in machine.parts if p.identity.startswith("garden.")
                      and p.part_role in ("garden-wall","wall-coping","wall-facing")})
        return [n for n in names if n.startswith(prefixes)]
    tree_x,tree_z=tree
    rooms={
        "west_courtyard":{"label":"West garden","parent":"site","bounds_xz_m":courts["west_courtyard"]["bounds_xz_m"],
                          "height_m":wall_height,"walls":walls("west_court","divider_west"),
                          "doors":["west_court_entry","west_garden_gate"]},
        "east_courtyard":{"label":"East garden","parent":"site","bounds_xz_m":courts["east_courtyard"]["bounds_xz_m"],
                          "height_m":wall_height,"walls":walls("east_court","divider_east"),
                          "doors":["east_court_entry","east_garden_gate","pond_edge"]},
        "private_garden":{"label":"Back yard","parent":"site","bounds_xz_m":[lo,hi,c+.21,divider],
                          "height_m":wall_height,"walls":walls("west_perimeter","east_perimeter","rear_perimeter","divider_"),
                          "doors":["west_garden_gate","east_garden_gate",*([f"garden_shed_{n}" for n in ("rear","front")]
                                                                          if shed_xz is not None else [])]},
        "pond":{"label":"Pond","parent":"east_courtyard","bounds_xz_m":[pond_x-2.30,hi-.46,pond_z-2.75,pond_z+2.75],
                "height_m":.56,"walls":walls("pond_border"),"doors":["pond_edge"]},
        "front_tree":{"label":"Front tree","parent":"site","bounds_xz_m":[tree_x-4.4,tree_x+4.4,junction_z+.45,d-1.32],
                      "height_m":.61,"walls":walls("front_courtyard"),"doors":["front_tree_walk"]},
    }
    room_openings=[{"id":"pond_edge","from":"east_courtyard","to":"pond","at_xz_m":[pond_x-2.30,pond_z],"normal_xz":[1,0],
                    "clear_m":1.0,"height_m":2.4},
                   {"id":"front_tree_walk","from":"front_path","to":"front_tree","at_xz_m":list(tree_gate),
                    "normal_xz":[-.12,.99],"clear_m":1.04,"height_m":2.4}]
    if lab:
        left,right,back,face=lab
        back=max(back,arbor_back or back)
        rooms["lab_arbor"]={"label":"Lab arbor","parent":"site","bounds_xz_m":[left,right,back,face],"height_m":2.6,
                            "walls":[],"doors":["lab_arbor_edge"]}
        room_openings.append({"id":"lab_arbor_edge","from":"front_path","to":"lab_arbor","edges_xz":[left,right,back,face],
                              "clear_m":1.2,"height_m":2.4})
    # A wall is the room's wall on its own side; a wall between two rooms belongs to both.
    for room_id,room in rooms.items():
        for wall in room["walls"]:
            for part in machine.parts:
                if part.identity.startswith(f"garden.{wall}."):
                    part.attributes.setdefault("room_walls",[]).append(room_id)
    machine.document={"gateways":gates,"courtyards":courts,"side_openings":openings,
                      "rooms":rooms,"room_openings":room_openings,
                      "private_wall_bounds_xz_m":[lo,hi,c+.21,divider],
                      "rear_trees_xz_m":grove,"specimen_tree_xz_m":list(tree),"pond_xz_m":[pond_x,pond_z],
                      "lab_deck_xz_m":list(lab) if lab else None}
    return machine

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


def _gate(machine,name,center,z,width,*,height=1.93,open_deg=0.):
    left=center-width/2
    for side,x in (("left",left),("right",left+width)):
        machine.parts.append(_box(f"garden.{name}.post_{side}",(x-.045,0,z-.052),
                                  (x+.045,height+.15,z+.052),"blackened_steel",role="gate-post"))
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


def _broadleaf(machine, x, z):
    for index,(dx,dz,top) in enumerate(((0,0,6.05),(1.27,.34,5.50),(-1.1,-.63,5.38),
                                       (.62,-1.14,5.17),(-.73,1.23,5.28))):
        base=(x,.026,z) if index==0 else (x,2.39,z)
        tip=(x+dx,top-.47,z+dz)
        machine.parts.append(cbin._tube(f"garden.specimen_tree.branch_{index}",[base,
            (x+dx*.36,top*.65,z+dz*.36),tip],.21 if index==0 else .081,
            "door-panel",sides=12,role="tree-trunk" if index==0 else "tree-branch",
            home_module="specimen-broadleaf"))
    for index,angle in enumerate(np.linspace(0,2*math.pi,14,endpoint=False)):
        cx,cz=x+1.50*math.cos(angle),z+1.36*math.sin(angle)
        cy=4.27+.46*math.sin(angle*3)
        r=1.15+.18*math.sin(angle*2+.70)
        machine.parts.append(cbin._lathe(f"garden.specimen_tree.crown_{index}",(cx,cy,cz),(0,1,0),
            [(0,0),(.18,.61*r),(.56,r),(1.05,r*.82),(1.46,.51*r),(1.69,0)],
            "garden-leaf" if index%3 else "garden-leaf-light",segments=15,role="tree-canopy"))
    machine.parts.append(cbin._lathe("garden.specimen_tree.crown_center",(x,4.54,z),(0,1,0),
        [(0,0),(.23,1.25),(.84,1.56),(1.40,1.33),(1.83,.55),(1.96,0)],"garden-leaf",segments=22,
        role="tree-canopy"))
    for i,angle in enumerate(np.linspace(0,2*math.pi,32,endpoint=False)):
        r=3.24
        p=(x+r*math.cos(angle),-.022,z+r*math.sin(angle))
        machine.parts.append(cbin._box(f"garden.tree_walk_{i}",p,(.33,.026,.46),
            ((-math.sin(angle),0,math.cos(angle)),(0,1,0),(-math.cos(angle),0,-math.sin(angle))),
            "yard-paver",role="garden-path",garden_zone="front_path"))


def _pond(machine,x,z):
    center=(x,-.367,z)
    axis=(0,1,0)
    machine.parts.extend((
        cbin._lathe("garden.pond.basin",center,axis,[(0,0),(0,1.94),(.26,2.10),(.35,2.16),
                    (.35,1.88),(.24,1.81),(.07,1.64),(.07,0)],"reference-gray",
                    segments=56,role="pond-basin",home_module="garden-pond"),
        cbin._lathe("garden.pond.floor",(x,-.285,z),axis,[(0,0),(0,1.69),(.028,1.69),(.028,0)],
                    "bath-tile",segments=52,role="pond-floor"),
        cbin._lathe("garden.pond.water",(x,-.073,z),axis,[(0,0),(0,1.86),(.022,1.86),(.022,0)],
                    "garden-water",segments=56,role="pond-water",fluid="water",fluid_volume_l=2100.),
    ))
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


def gardens(site,building,front_x,front_door_z,lab,drive_outer_x, *, shed_xz=None):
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
    gates=[]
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
        from garden_shed import DEPTH, DOOR_HEIGHT, DOOR_WIDTH, DOOR_X

        x, z = shed_xz
        door_x = x + DOOR_X
        for name, threshold, outside in (("rear",z,z-.69), ("front",z+DEPTH,z+DEPTH+.69)):
            _path(machine,f"shed_{name}_approach",[(center_x,outside),(door_x,outside)],
                  1.40,"private_garden")
            gates.append({"id":f"garden_shed_{name}", "center_xz_m":[door_x,threshold],
                          "from_zone":"private_garden", "to_zone":"garden_shed",
                          "clear_m":DOOR_WIDTH-.05, "height_m":DOOR_HEIGHT,
                          "door_prefix":f"garden_shed/shell/garden-shed.{name}_door."})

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
    _path(machine,"pond_approach",[(east_gate,pond_z),(pond_x-2.16,pond_z)],1.12,"east_courtyard")
    for j,z in enumerate((pond_z-2.75,pond_z+2.75)):
        _brick_wall(machine,f"pond_border_{j}",(pond_x-1.73,z),(hi-.46,z),.56,.18)
    tree=(x0+5.35,min(d-4.12,front_door_z+7.7))
    _broadleaf(machine,*tree)
    _path(machine,"tree_approach",[(tree[0]+1.01,junction_z),(tree[0]+.92,junction_z+.74),
          (tree[0]+.32,junction_z+1.56),(tree[0],tree[1]-3.24)],1.04,"front_path")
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
        _lab_arbor(machine,lab)
        machine.parts.extend((
            _box("garden.lab_terrace.slab",(left,-.205,back),(right,-.042,face),
                 "concrete",role="lab-structural-deck",home_module="lab-terrace",garden_zone="front_path"),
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
    machine.document={"gateways":gates,"courtyards":courts,"side_openings":openings,
                      "private_wall_bounds_xz_m":[lo,hi,c+.21,divider],
                      "specimen_tree_xz_m":list(tree),"pond_xz_m":[pond_x,pond_z],
                      "lab_deck_xz_m":list(lab) if lab else None}
    return machine

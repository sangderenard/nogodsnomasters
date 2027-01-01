"""Removable side probe for the survey drone. Housing drawing in millimetres.

The stationary wheel spindle is the housing datum. The emitter is at X=0
and the splitter at X=22. Only the complete assembly moves into the hull
frame. The five detents are unpowered service poses.
"""
from dataclasses import replace
from pathlib import Path
import json
import numpy as np

from connector_bin import _box, _lathe
from drone_laser_wheel import optical_assembly, NAMES, BAND, RADIUS
from drone_optical_loadout import cartridge,wavelength,CATALOG
from light_table_parts import _machine, _port, _box_mass, _contact, ALUMINIUM_KG_M3, STEEL_KG_M3
from light_table_scene import Placement, compose
from machines import MachinePart
from modular_assembly import AssembledMachine
from scatter_cluster import X,Y,Z,_seat

GREEN_DRAWING = Path(__file__).with_name("phase-probe-green.json")
MM = .001
# Wheel frame relative to the pivot of the displaced ball.
DATUM = np.array([36.,0.,16.])*MM
BORE = 18.8
OD_RADIUS = 20.
SEAT = -14.-DATUM[2]/MM
BEAM = RADIUS/MM
SKIN = "black_anodize"
AL = "aluminium"
SS = "stainless-steel"
BRASS = "brass"
DENSITY = {AL:ALUMINIUM_KG_M3,SKIN:ALUMINIUM_KG_M3,SS:STEEL_KG_M3,BRASS:8500.,"steel-plate":STEEL_KG_M3}


def circle(u,v,r,n=64):
    a = np.arange(n)*(2*np.pi/n)
    return r*(np.cos(a[:,None])*u+np.sin(a[:,None])*v)


def housing_plate(m,name,at,outline,holes,thick,mat,role,base):
    def area(ring):
        return np.linalg.norm(np.cross(ring,np.roll(ring,-1,axis=0)).sum(0))*.5
    area_mm2 = area(outline)-sum(map(area,holes))
    return _seat(m,MachinePart(name,"structural-member",tuple(np.asarray(at)*MM),
        tuple((np.ptp(outline,axis=0)+thick)*MM/2),material=mat,part_role=role,
        mass_kg=area_mm2*thick*MM**3*DENSITY[mat],
        attributes=dict(shape="panel",panel_corners_m=(outline*MM).tolist(),
            panel_thickness_m=thick*MM,panel_holes_m=[(h*MM).tolist() for h in holes])),base)


def shell(instrument):
    """Make the removable jacket, end plates, journal, saddles and optical compartment."""
    m = _machine("phase-housing","Probe case","Two saddle lands on the stock survey flange.")
    def turn(name,at,axis,profile,mat,role,base,sides=64,**attrs):
        # Integrate the frusta along the closed lathe section.
        profile = np.asarray(profile,float)*MM
        depth,r = profile.T
        r1 = np.roll(r,-1)
        vol = abs(np.sum((np.roll(depth,-1)-depth)*(r*r+r*r1+r1*r1)))*np.pi/3
        return _seat(m,_lathe(name,np.asarray(at)*MM,axis,profile,mat,role=role,segments=sides,
                     mass_kg=vol*DENSITY.get(mat,1200.),**attrs),base)
    def ring(name,at,axis,start,end,inside,outside,mat,role,base):
        return turn(name,at,axis,[(start,inside),(start,outside),(end,outside),(end,inside),
                    (start,inside)],mat,role,base)
    def block(name,a,b,mat,role,base):
        a,b = np.array(a)*MM,np.array(b)*MM
        half = (b-a)/2
        return _seat(m,_box(name,(a+b)/2,half,np.eye(3),mat,role=role,
                     mass_kg=_box_mass(half,DENSITY[mat])),base)
    def plate(*args):
        return housing_plate(m,*args)
    def screw(name,at,axis,size,base):
        return turn(name,at,axis,np.array([(0,0),(0,1),(.48,1),(.7,.78),(.7,0)])*size,
                    SS,"retainer-screw",base,6)
    origin = -DATUM[0]/MM*X+SEAT*Z
    foot = turn("base.rim",origin,Z,[(0,24.2),(0,33),(2.4,33),(3,32.4),(3,6),
        (1.3,6),(1.3,24.2),(0,24.2)],AL,"mounting-flange",None)
    _port(foot,"attachment","structural-mount",origin*MM,-Z,.029,role="head-seat")
    for i,point in enumerate(circle(X,Y,30,6)):
        screw(f"base.cap{i}",origin+point+3*Z,Z,1.9,foot)
    rail = block("base.bridge",[-60,-6,-27],[-12,6,-22],SKIN,"optical-rail",foot)
    body = turn("pod.jacket",np.zeros(3),X,[(-76.6,BORE),(-76.6,19.6),(-76.2,20),
        (1.45,20),(1.85,19.6),(1.85,BORE),(-76.6,BORE)],SKIN,"laser-jacket",None,96)
    # Machined concave saddles conform to the outside of the jacket.
    for i,x in enumerate((-52.,-20.)):
        arc = circle(Y,Z,OD_RADIUS,96)[66:79]
        section = np.vstack([[-0.,8.,-22.],arc[::-1],[0.,-8.,-22.]])
        saddle = plate(f"pod.saddle{i}",x*X,section,[],5.,AL,"pod-saddle",rail)
        m.lines.append(_contact(f"pod.grip{i}",saddle.identity,body.identity))
        for j,edge in enumerate((x-4.,x+3.)):
            ring(f"pod.strap{i}.{j}",np.zeros(3),X,edge,edge+1,20,20.45,
                 SS,"sleeve-band",body)
    # The back plate is drilled from the physical drive contacts at this pose.
    contacts = [(n,p) for n in instrument["nodes"] for p in n.get("ports",())
                if p.get("port_role") in ("drive-positive","drive-negative")]
    if len(contacts)!=10:
        raise ValueError("Five pairs of original rear contacts required")
    holes = [circle(Y,Z,2.55)]
    for n,p in contacts:
        at = np.asarray(p["position"])/MM
        holes.append(at*([0,1,1])+circle(Y,Z,1.12,20))
    back = plate("pod.back",-77.35*X,circle(Y,Z,20,96),holes,1.5,AL,"drive-cover",body)
    ring("pod.rear_bush",np.zeros(3),X,-76.6,-72.8,2.5,4.5,BRASS,"spindle-bearing",back)
    # Colored collars identify the real pair at the back of each installed can.
    for i,key in enumerate(NAMES):
        contacts_i = [np.asarray(p["position"])/MM for n,p in contacts if n["placement"]==key]
        centre = np.mean(contacts_i,axis=0)*[0,1,1]
        ring("pod.bank"+str(i),centre,X,-78.45,-78.1,3.8,4.6,
             "cable-band-"+BAND[i],"line-id",back)
    front = plate("pod.front",2.425*X,circle(Y,Z,20,96),
                  [circle(Y,Z,2.55),BEAM*Y+circle(Y,Z,2.25)],1.15,AL,"beam-bulkhead",body)
    journal = ring("pod.journal",np.zeros(3),X,3,8,2.5,4.7,BRASS,"spindle-bearing",front)
    ring("pod.pin",np.zeros(3),X,8,8.65,0,3.1,SS,"shaft-lock",journal)
    for i,p in enumerate(circle(Y,Z,19.25,10)[1::2]):
        screw("pod.front.bolt"+str(i),p+3*X,X,.64,front)
        screw("pod.back.bolt"+str(i),p-78.1*X,-X,.64,back)
    for j,(lo,hi,mat) in enumerate(((-76.,-74.2,BRASS),(-73.5,-72.9,AL),
                                     (-2.,-.2,BRASS),(-3.4,-2.8,AL))):
        ring("pod.cuff"+str(j),np.zeros(3),X,lo,hi,20,20.45,mat,"case-cuff",body)
    # The thick bridge captures the actual 5.6 mm reducer sleeve at its OD.
    barrel = turn("pod.bridge",BEAM*Y,X,[(3,2.8),(3,5.1),(4.5,5.1),(5.,4.45),
        (14.8,4.45),(15.35,5.1),(16.8,5.1),(16.8,2.8),(3,2.8)],SKIN,"reducer-bridge",front)
    for i,x in enumerate((6.25,8.25,10.25,12.25)):
        ring("pod.fin"+str(i),BEAM*Y,X,x,x+.7,4.45,5.15,AL,"barrel-rib",barrel)
    # Local X/Y of the sample bore are (22,12). Rear sensor board has a separate pocket.
    rect = np.array([[0,-5.5,-6.5],[0,5.5,-6.5],[0,5.5,3.2],[0,-5.5,3.2]])
    cheek = plate("head.inlet",17.3*X+BEAM*Y,rect,[circle(Y,Z,2.81)],1.,AL,"reducer-seat",barrel)
    floor = block("head.pan",[17.8,6.5,-6.5],[26.2,17.5,-5.3],SKIN,"reader-pan",cheek)
    block("head.end",[26.2,6.5,-6.5],[27.2,17.5,3.2],AL,"reader-end",floor)
    for key,y in (("low",6.5),("high",16.4)):
        wall = block("head."+key,[17.8,y,-5.3],[26.2,y+1.1,3.2],AL,"reader-side",floor)
        if key=="low":
            support = wall
    # Bottom of the optical sled is Y=11.0. Support it clear of the throat.
    block("head.way",[19.5,7.6,-3.6],[25.45,11.,2.4],SKIN,"sled-support",support)
    block("head.pad",[20.0,10.6,-5.3],[24.4,13.4,-4.571],AL,"detector-bed",floor)
    face = np.array([[-5.2,-5.5,0],[5.2,-5.5,0],[5.2,5.5,0],[-5.2,5.5,0]])
    cover = plate("head.lid",22*X+BEAM*Y+3.7*Z,face,[circle(X,Y,1.8)],1.,SKIN,"reader-lid",cheek)
    ring("head.nose",22*X+BEAM*Y,Z,4.2,4.85,1.8,2.65,BRASS,"sample-bezel",cover)
    for i,(a,b) in enumerate(((18.8,7.05),(18.8,16.95),(25.2,7.05),(25.2,16.95))):
        screw("head.cap"+str(i),[a,b,4.2],Z,.52,cover)
    return m


def fitted_cartridge(index,*,catalog=CATALOG,drawing=None):
    """Fit one detent with the matching glass or a serialized cut of that master."""
    spec,design,spacing = cartridge(index,catalog)
    if drawing is not None:
        from diagram_tuner import checked,insert_part
        export = json.loads(Path(drawing).read_text(encoding="utf-8-sig"))
        if export.get("schema")!="dark-studio-diagram-v1" or index!=1:
            raise ValueError("The live diagram export is for the green detent")
        settings = checked(export["settings"])
        part = settings["insert"]
        if not part or not part["serial"] or "witness_nm" not in part:
            raise ValueError("Supply a fabricated cartridge with its master")
        if tuple(settings["bend"])!=design.bend or design.spacing(wavelength(index))+settings["trim"]*1e-6!=spacing:
            raise ValueError("The tested reducer setting has changed")
        # The live desk's fit and the offline fit have distinct masters.
        # Check the cut against its own saved sites, never refit it here.
        from drone_registration import fabricate
        cut = insert_part(part)
        master = replace(cut,heights_nm=tuple(part["witness_nm"]),shift_um=(0.,0.),serial="")
        if fabricate(master,int(cut.serial),part["figure_nm"]).heights_nm!=cut.heights_nm:
            raise ValueError("As-built heights disagree with this die's fabrication record")
        design = replace(design,relief=cut)
    return spec,design,spacing,part if drawing is not None else None


def probe(index=1,*,catalog=CATALOG,drawing=None):
    """Build the housed single-path probe with the specified insert."""
    spec,design,spacing,part = fitted_cartridge(index,catalog=catalog,drawing=drawing)
    optics = optical_assembly(index,design=design,spec=spec,spacing_m=spacing,reducer_seat=True)
    case = shell(optics.document)
    doc = compose([Placement("case",case,tuple(DATUM)),Placement("optics",optics,tuple(DATUM))])
    def seat(a,b):
        doc["edges"].append(dict(identity=a+"."+b+".fit",a="case/"+a,b="optics/"+b,
            constraint="contact",circuit_identity="structure",radius=0.,in_view=False))
    seat("pod.journal","hub/wheel.spindle")
    seat("pod.rear_bush","hub/wheel.spindle")
    seat("pod.bridge","reducer/reducer.shell")
    seat("head.way","reader/phase.sled")
    seat("head.pad","reader/phase.readout")
    for k,name in enumerate(NAMES):
        for end in range(2):
            doc["edges"].append(dict(identity=f"clamp.{k}.{end}",a=f"optics/hub/wheel.{k}.{end}.clamp",
                b=f"optics/{name}/light_table.laser.can",constraint="contact",circuit_identity="structure",
                radius=0.,in_view=False))
    doc.update(identity="phase-probe",label="Five-line phase probe",phase_pod=dict(
        channel=index,wavelength_m=wavelength(index),spacing_m=spacing,serial=design.relief.serial,
        bend=list(design.bend),drawing=design.relief.drawing(),drive="unpowered",source_position="manual detent"))
    if drawing is not None:
        doc["phase_pod"]["fabrication"] = part
    return AssembledMachine(doc["identity"],doc["label"],"Removable side instrument",doc)


def inspect(doc):
    """Check the same posed solids in the free pod or the installed drone.

    These are geometric screens for the mounting and access paths. The
    powered coupon measurement remains a separate Dark Studio operation.
    """
    from engine_rays import ray_triangle_columns
    from vehicle_mesh import _node_solid_geometry
    info = doc["phase_pod"]
    seat = info.get("seat")
    nodes = {p["identity"]:p for p in doc["nodes"] if not seat or p["placement"]==seat}
    def one(role):
        p, = (p for p in nodes.values() if p["part_role"]==role)
        return p
    links = {k:set() for k in nodes}
    for edge in doc["edges"]:
        a,b = edge["a"],edge["b"]
        if a in nodes and b in nodes:
            links[a].add(b)
            links[b].add(a)
    foot = one("mounting-flange")
    seen,todo = set(),[foot["identity"]]
    while todo:
        key = todo.pop()
        if key not in seen:
            seen.add(key)
            todo.extend(links[key])
    if seen!=nodes.keys():
        raise ValueError(f"Loose parts in housing: {nodes.keys()-seen}")
    face, = foot["ports"]
    if seat:
        mate, = (p for n in doc["nodes"] for p in n.get("ports",())
                 if p["identity"]==face["connected_to"])
        if mate["connected_to"]!=face["identity"] or mate["radius_m"]!=face["radius_m"]:
            raise ValueError("Unmatched survey mount")
        np.testing.assert_allclose(mate["position"],face["position"],rtol=0,atol=1e-12)
        np.testing.assert_allclose(mate["direction"],-np.asarray(face["direction"]),rtol=0,atol=1e-12)
    sources = [n["emitter"] for n in nodes.values() if "emitter" in n]
    if len(sources)!=5 or any(e["gain"] for e in sources):
        raise ValueError("The wheel must be cold while fitting")
    emitter, = (e for e in sources if e["coherence_id"]==info["channel"]+1)
    origin = np.asarray(emitter["face_center_m"])
    x = np.asarray(emitter["direction"])
    z = -np.asarray(face["direction"])
    y = np.cross(z,x)
    pole = np.asarray(one("pickoff-plate")["optic"]["vertex_m"])
    sample = one("receiver-stop")
    np.testing.assert_allclose(origin+.022*x,pole,rtol=0,atol=1e-12)
    np.testing.assert_allclose(sample["lathe_axis"],z,rtol=0,atol=1e-12)
    actual = one("phase-corrector")["optic"]
    for key in ("shift_um","heights_nm"):
        np.testing.assert_array_equal(actual[key],info["drawing"][key])
    if actual["serial"]!=info["serial"]:
        raise ValueError("Exchanged die")
    lenses = sorted((p for p in nodes.values() if p["part_role"]=="reducer-lens"),
                    key=lambda p:np.dot(p["reference_position"],x))
    collector,ocular = lenses
    np.testing.assert_allclose(np.asarray(ocular["reference_position"])-collector["reference_position"],
                               info["spacing_m"]*x,rtol=0,atol=1e-12)
    vertices = {k:_node_solid_geometry(n)[0].astype(float) for k,n in nodes.items()}
    housing = np.vstack([v for k,v in vertices.items() if "case/" in k]).reshape(-1,3,3)
    low,high = housing.min(1),housing.max(1)
    def segment(a,b,what):
        v = b-a
        length = np.linalg.norm(v)
        candidates = housing[((high>=np.minimum(a,b)) & (low<=np.maximum(a,b))).all(axis=1)]
        if len(candidates):
            p,q,r = candidates.transpose(1,0,2)
            t,hit = ray_triangle_columns(p,q-p,r-p,a,v/length,0.)
            if np.any(t[hit]<length):
                raise ValueError(f"Housing obstructs {what}")
    def access(at,axis,reach,points,what):
        for p in (np.zeros(3),*points):
            segment(at+p,at+p+axis*reach,what)
    # The entrance beam does not remain collimated through the reducer.
    # Trace the chief and marginal rays through the fitted four surfaces.
    from drone_reducer import Reducer,co
    design = Reducer(bend=tuple(info["bend"]))
    for node,surface in zip(lenses,design.glass()):
        np.testing.assert_array_equal(node["optic"]["curvatures_per_m"],surface["curvatures_per_m"])
    lens = design.prescription(info["wavelength_m"],info["spacing_m"])
    for radius in (0.,emitter["beam_diameter_m"]/2):
        ray = lens.trace_detailed([-.022,radius,0.],X)
        if ray.reason!=co.TerminationReason.PASSED:
            raise ValueError("A fitted lens clips the selected source")
        for radial in circle(y,z,1.,32) if radius else [y]:
            start = origin+radius*radial
            for event in ray.events:
                end = pole+event.p1[0]*x+event.p1[1]*radial
                segment(start,end,"reducer path")
                start = end
    # After the last glass surface, check the physical launch bore to the
    # foil, then the direct path to the pickoff. Wave spill is measured by T4.
    tube = one("exit-snoot")
    throat = min(r for _,r in tube["lathe_profile_m"])
    injection = one("launch-stop")
    source = np.asarray(injection["reference_position"])
    access(source,-x,max(s for s,_ in tube["lathe_profile_m"])-min(s for s,_ in tube["lathe_profile_m"]),
           circle(y,z,throat,16),"snoot")
    access(source,x,np.linalg.norm(pole-source),circle(y,z,injection["aperture_m"],16),"launch stop")
    # Sweep the corners of the real 2.0 x 1.4 mm flat through the lid.
    access(np.asarray(sample["reference_position"])+sample["thickness_m"]*z,z,.05,
           [sx*.001*x+sy*.0007*y for sx in (-1,1) for sy in (-1,1)],"coupon")
    drive = [p for n in nodes.values() for p in n.get("ports",())
             if p.get("port_role") in ("drive-negative","drive-positive")]
    if len(drive)!=10:
        raise ValueError("Missing laser terminals")
    for p in drive:
        access(np.asarray(p["position"]),-x,.025,circle(y,z,p["radius_m"],8),"drive contact")
    spindle = np.asarray(one("index-spindle")["reference_position"])
    rotating = np.vstack([v for k,v in vertices.items() if "/laser_" in k or "/hub/wheel." in k])
    delta = rotating-spindle
    swept = np.hypot(delta@y,delta@z).max()
    # Inscribed radius of the polygonal bore is its tightest direction.
    jacket = one("laser-jacket")
    bore = min(r for _,r in jacket["lathe_profile_m"])*np.cos(np.pi/jacket["lathe_segments"])
    if swept>=bore:
        raise ValueError("Wheel hits its jacket")
    solid = np.vstack(list(vertices.values()))
    report = dict(parts=len(nodes),channel=info["channel"],serial=info["serial"],
                  swept_clearance_mm=float((bore-swept)/MM),drive_contacts=len(drive),
                  sample_m=sample["reference_position"],sample_axis=z.tolist(),
                  bounds_m=[solid.min(0).tolist(),solid.max(0).tolist()])
    if seat:
        # The grasper track turns about vertical Y. Separation in Y holds at every azimuth.
        arms = np.vstack([_node_solid_geometry(p)[0] for p in doc["nodes"] if ".grasper_" in p["identity"]])
        gap = solid[:,1].min()-arms[:,1].max()
        if gap<=0:
            raise ValueError("Pod enters the grasper height envelope")
        report["grasper_vertical_gap_mm"] = float(gap/MM)
    return report


def package(out):
    """Write portable Machine Sim graphs and measured clearances for a cold refit."""
    from drone_studio import fixture
    from drone_lights import installed,exposure,program
    from drone_clearance import survey
    from drone_course_fabrication import fabricate
    from machine_object_export import json_graph
    out = Path(out)
    out.mkdir(exist_ok=True,parents=True)
    def save(key,part):
        doc = json_graph(part.document)
        (out/(key+".json")).write_text(json.dumps(doc,separators=(",",":"),allow_nan=False),encoding="utf-8")
        return doc
    head = probe(1,drawing=GREEN_DRAWING)
    board = fabricate()
    stock = save("stock",fixture(workpiece=board))
    fitted = save("rig",fixture(workpiece=board,phase_pod=head))
    # The removed ball and its controller stay with the six-camera configuration.
    def untouched(doc):
        return [n for n in doc["nodes"] if n["placement"]!="left" and n["placement"]!="craft"]
    if untouched(fitted)!=untouched(stock):
        raise ValueError("Installing the probe disturbed a different head")
    result = dict(pod=inspect(save("pod",head)),rig=inspect(fitted),clearance_mm=survey(fitted))
    bench = installed(fitted)
    bright = exposure(bench,program())[0]
    dark = exposure(bench,program(),shutter=False)[0]
    if not np.any(bright) or np.any(dark):
        raise ValueError("Forward flood shutter did not gate the lights")
    result["shutter"] = dict(open_sum=float(bright.sum()),closed_sum=float(dark.sum()))
    for i in range(len(NAMES)):
        result[str(i)] = inspect(save(f"detent-{i}",probe(i)))
    (out/"inspection.json").write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8")
    return result


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path,help="Output directory for preflight graphs")
    print(json.dumps(package(parser.parse_args().directory),indent=2))

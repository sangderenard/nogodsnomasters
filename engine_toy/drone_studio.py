"""Dark Studio survey fixture. The carrier fits the course's six optical seats."""
import numpy as np
from connector_bin import _lathe
from drone_scan import HEADS
from light_table_parts import _contact, _port
from light_table_scene import Placement, compose
from modular_assembly import AssembledMachine
from scatter_ball import aimable

UP = np.array([0.,1.,0.])
HEIGHT = .565


def fixture(*,zoom=0.,focus_m=None,lights=True,arm_camera="forward",workpiece=None,
            cars=0,dock_yaw_deg=0.,stand=True,service=False,inserts=None,phase_pod=None,
            forward_head=None,dock_stops=(),guide_ir=False,feedback=True,guide_scatter=False,mark_mm=500.,
            telemetry_sources=False):
    if forward_head is not None and (inserts or {}).get("forward") is not None:
        raise ValueError("The complete forward head already occupies the lens seat")
    if phase_pod is not None and (inserts or {}).get("left") is not None:
        raise ValueError("The side pod and the left ball use the same seat")
    if inserts and set(inserts).difference(HEADS):
        raise ValueError("Unknown head in receiver selection")
    from drone_course_parts import airframe
    from drone_course_fabrication import fabricate
    from dark_studio_bench import _aim_plus_z
    from drone_cargo import PITCH
    from drone_dock import install,docked
    height = HEIGHT+cars*PITCH if stand else 0.
    workpiece = fabricate() if workpiece is None else workpiece
    m = airframe(workpiece,hover_y=height)
    if service:
        from card_diagnostic_bench import expose_card_pads
        card, = (p for p in m.parts if p.identity.endswith(".flight_card"))
        u,_,normal = card.attributes["box_axes"]
        expose_card_pads(m.parts,workpiece.job,workpiece.board,card.identity,u,normal)
    if arm_camera is not None:
        from drone_rings import fit as fit_rings
        fit_rings(m,arm_camera)
    lenses = {p.attributes["camera_index"]:p for p in m.parts if p.part_role=="camera-lens"}
    if set(lenses)!=set(range(len(HEADS))):
        raise ValueError("Fit the complete course drone")
    displaced = {p.identity for p in lenses.values()}
    if lights:
        displaced.update(p.identity for p in m.parts if ".sensor_led_" in p.identity)
    m.parts = [p for p in m.parts if p.identity not in displaced]
    m.lines = [e for e in m.lines if e.a not in displaced and e.b not in displaced]
    for part in m.parts:
        if part.part_role=="indicator" and "indicator" not in part.attributes:
            # The hull's two red covers have no signal or indicator controller.
            part.part_role = "indicator-lens"
    placed = [Placement("craft",m,(0.,0.,0.))]
    def lathe(key,point,axis,profile,material,role,parent):
        part = _lathe(key,point,axis,profile,material,role=role,segments=64)
        m.parts.append(part)
        m.lines.append(_contact(key+".bolted",parent,part.identity))
        return part
    for i,name in enumerate(HEADS):
        lens = lenses[i]
        axis = np.asarray(lens.attributes["camera_forward"])
        bezel = next(p for p in m.parts if p.identity==lens.identity.removesuffix("lens")+"bezel")
        top = max(z for z,_ in bezel.attributes["lathe_profile_m"])
        # Shoulder seats in the original bezel. The new flange supports the socket.
        at = np.asarray(bezel.position)+top*axis
        outside = .056 if i==0 else .020
        inner = .024 if i==0 else .011
        flange = lathe(name+".collar",at,axis,[(0.,inner),(0.,outside),(.004,outside),
            (.009,.034),(.012,.034),(.012,.024),(.004,inner),(0.,inner)],"aluminium","survey-adapter",bezel.identity)
        _port(flange,"seat","structural-mount",at+.012*axis,axis,.029,role="survey-seat")
        if i==0 and lights:
            from drone_lights import fit
            fit(m,at,flange)
        insert = (inserts or {}).get(name)
        if name=="forward" and forward_head is not None:
            head = forward_head
        elif name=="left" and phase_pod is not None:
            head = phase_pod
        else:
            optics = dict(insert=insert) if insert is not None else dict(zoom=zoom,focus_m=focus_m)
            head = aimable(**optics,x_sync=i==0 and lights,guide_ir=guide_scatter or (guide_ir and name!="forward"),
                           scatter=guide_scatter,dot_pair=name!="forward",mark_mm=mark_mm)
        placed.append(Placement(name,head,tuple(at+.026*axis),_aim_plus_z(np.zeros(3),axis)))
    install(m,cars,stand=stand,yaw_deg=dock_yaw_deg)
    doc = compose(placed)
    for part in doc["nodes"]:
        if part.get("kind")=="print":
            part["mass_kg"] = 0.  # A silk legend is already carried by its board.
    for name in HEADS:
        def socket(placement,role,owner):
            return next((n,p) for n in doc["nodes"] if n["placement"]==placement and owner in n["identity"]
                        for p in n.get("ports",()) if p.get("port_role")==role)
        adapter,a = socket("craft","survey-seat",name+".collar")
        body,b = socket(name,"head-seat","base.rim")
        np.testing.assert_allclose(a["position"],b["position"],atol=1e-12)
        np.testing.assert_allclose(a["direction"],-np.array(b["direction"]),atol=1e-12)
        a["connected_to"],b["connected_to"] = b["identity"],a["identity"]
        doc["edges"].append(dict(identity=name+".mount",a=adapter["identity"],b=body["identity"],
            a_port=a["identity"],b_port=b["identity"],constraint="contact",in_view=False,radius=.0))
    if lights:
        doc["edges"].append(dict(identity="flightlight.sync",a="forward/body/scatter-receiver.x_sync.lead.body",
            b="craft/flightlight.tail",constraint="contact",in_view=False,radius=.0,transport_domain="signal-electrical"))
    doc.update(identity="survey-drone",label="Survey drone • Six-head stand",
               dock_connected=docked(m),cargo_cars=cars,hull_height_m=height)
    if forward_head is not None:
        doc["forward_optics"] = forward_head.identity
    if len(dock_stops):
        from drone_dock import fixed_stand
        doc["dock_sweep"] = fixed_stand(m,dock_stops)
    if phase_pod is not None:
        doc["phase_pod"] = dict(phase_pod.document["phase_pod"],seat="left")
        doc["label"] = "Survey drone • Five survey heads and a phase probe"
    if feedback and arm_camera is not None:
        from drone_feedback import fit as fit_feedback
        fit_feedback(doc)
    if telemetry_sources:
        from drone_telemetry_sources import install
        doc = install(doc)
    return AssembledMachine(doc["identity"],doc["label"],"Survey camera seating study.",doc)

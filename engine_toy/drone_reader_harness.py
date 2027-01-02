"""Probeable, detachable camera harness. Contact numbers come from the pickup."""
from dataclasses import asdict,replace
import numpy as np
from drone_reader_card import SurveyReceiver, machine
from drone_feedback import _terminal,_lead
from drone_looms import _ribbon
from light_table_parts import _machine,_contact
from scatter_cluster import X,Y,Z


def install(card):
    """Build the two mated looms and the service end on the optical jig."""
    from board_layout import fabrication_key,fabrication_files
    from card_diagnostic_bench import expose_card_pads
    from fab_process import workpiece_mesh
    from drone_reader_card import artwork
    from connector_bin import IDC_HEIGHT,idc_header
    job,board = card.job,card.board
    if (board.where!="done" or job.unrouted or
            board.fabrication_key!=fabrication_key(fabrication_files(artwork())) or
            set(board.soldered)!={p.ref for p in job.design.components if p.requires_placement}):
        raise ValueError("Require a finished survey pickup of this revision")
    m = _machine("reader","Main camera electronics","Removable logic and dual fringe receivers")
    across,up,normal = X,Y,Z
    name = "reader.card"
    parts = workpiece_mesh(job,replace(board,stage="finished"),name,np.zeros(3),across,up)
    expose_card_pads(parts,job,board,name,across,normal)
    root = parts[0]
    root.attributes.update(pcb_machine=asdict(machine()),fabricated_revision=board.fabrication_key)
    # The pickup mesh assigns placeholder masses to individual pads. Use one
    # bare substrate mass plus an explicit assembly allowance at its centre.
    root.mass_kg = job.design.width*job.design.height*1e-6*.0016*1850.+.019
    root.attributes["component_allowance_kg"] = .019
    for part in parts[1:]:
        part.mass_kg = 0.
        m.lines.append(_contact(part.identity+".seat",name,part.identity))
    m.parts.extend(parts)
    by_id = {p.identity:p for p in parts}
    pinmap = {tuple(p):net for net,pads in job.design.nets.items() for p in pads}
    # The probe pads, the copper at the DIP and the contacts are distinct.
    # Keep the graph traversable from the loose end down to every chip pin.
    contacts = {}
    for p in parts:
        pad = p.attributes.get("probe_pin")
        if pad:
            contacts[pad["part"],str(pad["pin"])] = p.ports[-1]
    for net,pads in job.design.nets.items():
        pins = [contacts[tuple(p)] for p in pads if tuple(p) in contacts]
        for i,b in enumerate(pins[1:]):
            _lead(m,f"reader.trace.{net}.{i}",pins[0],b,net,pcb_trace=True)
    harness = {}
    for ref,total,run in (("J_IO",34,.072),("J_PWR",4,.072)):
        body = by_id[name+"."+ref]
        centre = np.array(body.position)+IDC_HEIGHT/2*normal
        signals = [pinmap.get((ref,str(k)),f"NC{k}") for k in range(1,total+1)]
        ends = []
        for i,net in enumerate(signals,1):
            _,_,x,y,*_ = next(p for p in job.pads if p[0]==ref and str(p[1])==str(i))
            at = .001*(x*across+y*up)+(IDC_HEIGHT-.0002)*normal
            p = _terminal(body,str(i),at,normal,net)
            ends.append(p)
            if (ref,str(i)) in contacts:
                _lead(m,f"reader.{ref}.post{i}",contacts[ref,str(i)],p,net)
        tag = "reader."+ref+".loom"
        cable = _ribbon(m,tag,body.identity,ends,signals,centre,np.eye(3),up,run)
        dest = centre+run*up-IDC_HEIGHT*normal
        header = idc_header("reader.breakout."+ref,dest,across,normal,pins=total)
        for j,part in enumerate(header):
            part.mass_kg = .002 if not j else .00004
            m.parts.append(part)
            if j:
                m.lines.append(_contact(part.identity+".seat",header[0].identity,part.identity))
        ports = {p.identity:p for part in m.parts for p in part.ports}
        jack = []
        for i,(pin,ident,net) in enumerate(zip(header[3:],cable["pins"],signals,strict=True),1):
            end = ports[ident]
            contact = _terminal(pin,"contact",np.array(pin.position)+.0026*normal,normal,net)
            np.testing.assert_allclose(end.position,contact.position,atol=1e-10,rtol=0)
            _lead(m,f"reader.{ref}.mate{i}",end,contact,net,connector_pin=i,removable=True)
            jack.append(contact.identity)
        plug, = (p for p in m.parts if p.identity==ports[cable["pins"][0]].part)
        plug.attributes["unmated"] = False
        cable.update(unmated=False,jack=jack)
        harness[ref] = cable
    doc = m.build_graph()
    doc["reader_harness"] = harness
    return doc


def connected(doc):
    """Trace each mated cable electrically from breakout back to a DIP pad."""
    from collections import defaultdict
    edges = defaultdict(set)
    for e in doc["edges"]:
        if e.get("constraint")=="electrical":
            a,b = e["a_port"],e["b_port"]
            edges[a].add(b)
            edges[b].add(a)
    pads = {p["identity"]:n["probe_pin"] for n in doc["nodes"] if "probe_pin" in n
            for p in n.get("ports",()) if n["probe_pin"]["part"].startswith("U")}
    result = {}
    for ref,cable in doc["reader_harness"].items():
        for i,(start,net) in enumerate(zip(cable["jack"],cable["signals"],strict=True),1):
            todo,seen = [start],set()
            while todo:
                k = todo.pop()
                if k not in seen:
                    seen.add(k)
                    todo.extend(edges[k]-seen)
            found = {pads[k]["net"] for k in seen if k in pads}
            if found!={net} and (found or not net.startswith("NC")):
                raise ValueError(f"Broken or crossed {ref} pin {i} ({net})")
            if found:
                result.setdefault(net,[]).append((ref,i))
    return result


class WiredReceiver(SurveyReceiver):
    """The service plug supplies all control pins. No fallback to a saved command."""
    def __init__(self,doc):
        super().__init__()
        self.doc = doc
        self.net = connected(doc)
        self.pins = {k:v[0] for k,v in self.net.items() if k.startswith("sequence.")}
        self.cable = doc["reader_harness"]["J_PWR"]
        self.logic_v = 0.

    def plug(self,values):
        self.net = connected(self.doc)
        missing = [k for k in self.controls if self.pins["sequence."+k] not in values]
        if missing:
            raise ValueError("Missing command contacts "+str(missing))
        self.controls = {k:values[self.pins["sequence."+k]] for k in self.controls}

    def pulse(self,frame,s,shaft_deg,detent=0,*,feedback,guide=None):
        if self.logic_v<=0:
            raise ValueError("No solved supply at J_PWR")
        return super().pulse(frame,s,shaft_deg,detent,feedback=feedback,guide=guide)


    def supply(self,table,gates,settings,*,volts=5.,chip_ma=(15.,15.,15.),contact_ohm=.010):
        """Settled load test. The fitted table controllers supply the laser branches.

        The three DIP loads, 28 AWG copper and connector resistance are design
        assumptions. Separate branch power at the breakout for laser modules,
        never run their current through the sequencer output or the IDC cable.
        """
        from circuit_graph import Branch,CircuitGraph
        from scatter_spectrum import banks
        from light_table_scene import programmed_drive_circuit,laser_gain
        from light_table_parts import kit
        from dc_power import COPPER_RESISTIVITY_OHM_M
        self.logic_v = 0.
        self.net = connected(self.doc)
        if (len(chip_ma)!=3 or min(chip_ma)<=0 or contact_ohm<0 or
                not np.isfinite([*chip_ma,contact_ohm,volts]).all() or not 0<=volts<=5. or
                len(settings)!=5 or not all(0<=x<=1 for x in settings)):
            raise ValueError("Invalid supply, chip loads or laser settings")
        wire = self.cable["formed_length_m"]*COPPER_RESISTIVITY_OHM_M/.0804e-6+2*contact_ohm
        lines = [Branch("source","jack","regulated","resistor",.01)]
        for rail,feed in (("VCC","jack"),("GND","gnd")):
            for ref,num in self.net[rail]:
                if ref=="J_PWR":
                    lines.append(Branch(f"J_PWR{num}",rail,feed,"resistor",wire))
        for i,ma in enumerate(chip_ma,1):
            lines.append(Branch(f"U{i}","GND","VCC","resistor",5000./ma))
        monitored = []
        for eye in ("a","b"):
            if not gates["laser_"+eye]:
                continue
            start = 0
            for j,bank in enumerate(banks(table)):
                values = {k:settings[start+k] for k in bank["programmed_lasers"]}
                if not any(values.values()):
                    start += len(values)
                    continue
                # Use the programmer's channel switch for true off. A remote
                # pot at zero alone leaves the physical controller biased.
                pots = {k:float(v>0.) for k,v in values.items()} if bank.get("programmed_pots") else values
                graph = programmed_drive_circuit(bank,pots,values if bank.get("programmed_pots") else None)
                prefix = f"{eye}{j}."
                def relocate(k):
                    return {"gnd":"gnd","supply":"jack"}.get(k,prefix+k)
                for b in graph.branches:
                    load = replace(b,identity=prefix+b.identity,tail=relocate(b.tail),head=relocate(b.head))
                    lines.append(load)
                    if b.identity.startswith("module_load_"):
                        monitored.append((eye,start+int(b.identity.split("_")[-1]),load))
                start += len(values)
        graph = CircuitGraph("camera_power",tuple(lines),ports=("regulated","gnd"))
        v = graph.solve(0,reference="gnd",driven={"regulated":volts})
        self.logic_v = float((v["VCC"]-v["GND"]).real)
        current = np.zeros((2,5))
        for eye,k,b in monitored:
            current[int(eye=="b"),k] = (v[b.head]-v[b.tail]).real/b.value
        watts = np.vectorize(laser_gain)(current)*kit("cps_power_w")
        supply_a = float((volts-v["jack"].real)/.01)
        logic_a = self.logic_v*sum(chip_ma)/5000.
        # Source current includes the two chip power conductors in parallel.
        if not np.isclose(supply_a,current.sum()+logic_a,atol=1e-8,rtol=1e-7):
            raise ValueError("Harness current balance failed")
        return dict(volts=volts,logic_v=self.logic_v,logic_a=logic_a,source_a=supply_a,
                    source_w=volts*supply_a,laser_a=current.tolist(),emitted_w=watts.tolist(),
                    chip_ma_assumed=chip_ma,leg_ohm=wire)


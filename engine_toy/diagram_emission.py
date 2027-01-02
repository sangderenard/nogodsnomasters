"""A fixed-pose power transfer matrix at the exit and on the witness.

Use the native bake's individual flights, before diagram exposure or colour
mapping. A column is the response to one input watt in that source's mode.
This is linear in independent source powers. No inferred mutual coherence.
"""
from functools import lru_cache
import json
import numpy as np
from camera_designer.beam_diagram import _Laws,_chunked
from camera_designer.light_bake import DRAWN_FIELDS
from drone_accessory_ring import prescription,MID,BAND,FRONT,WALL,MM,DIE
from drone_accessory_ring import SEATS,PANE_FRONT,PANE_BACK,GUARD_END,GLASS
from drone_five_focus import INJECTION
from drone_range_focus import radius
from light_table_layout import aiming_equations
from phase_grating_bench import exposure,WAVES

AIM = _Laws(aiming_equations,"light_table_aim")
EXIT = (FRONT+WALL/2)*MM
CENTRE = np.array([0.,BAND*MM])
ORDERS = (-1,0,1)


@lru_cache(maxsize=1)
def ruling():
    # Independent normal-incidence T4 reference at 8 mm. Retain the complex
    # field. Use analytic order weights from the same periodic relief so the
    # finite calibration sensor cannot clip or renormalise the transmitted fan.
    return exposure(prescription(),WAVES)


class Terminal:
    """Continue T5 substrate exits to the cover and witness in the three main orders."""
    def __init__(self,bake):
        self.notes = bake.meta["notes"]
        self.waves = np.asarray(bake.meta["lanes_um"])*1.e-6
        self.slot = self.notes["wheels"][0] if self.notes.get("index","standard")=="standard" else "open"
        self.protected = self.notes.get("protected",False)
        self.exit = GUARD_END*MM if self.protected else EXIT
        self.x = self.notes["drawing"]["card_mm"]*MM-CENTRE[1]
        self.half = max(.004,.12*self.notes["drawing"]["card_mm"]*MM)
        self.dual = self.notes.get("stereo") is not None
        self.centre = CENTRE
        self.shift = 0.
        self.window_z = SEATS[0][1]
        self.clear = SEATS[0][3]
        self.radius = None
        if self.dual:
            from drone_mirror_block import BAND as separation,MID as mid
            self.shift = mid-MID
            self.centre = np.array([0.,separation*MM])
            self.window_z = separation
            self.exit += self.shift*MM
            self.x = (self.notes["drawing"]["card_mm"]-separation)*MM
            self.half += separation*MM
        if self.notes.get("sample")=="balloon":
            from studio_witness import REST_RADIUS
            self.radius=REST_RADIUS*self.notes["stretch"]
            self.half=self.radius
        if self.notes.get("cap","bare")!="bare":
            from drone_optical_cap import Cover
            # Measure beyond the tracer's post-interface displacement.
            self.exit=float(Cover(self.notes["cap"]).section(np.array(0.))[1])+.0005
        if self.slot=="grating":
            self.spec = prescription()
            self.face = (MID+self.shift)*MM+self.spec["thickness_m"]/2
            self.efficiency = np.zeros((len(self.waves),3))
            for wave,line in zip(WAVES,ruling()["results"],strict=True):
                index = np.flatnonzero(np.isclose(self.waves,wave,atol=1.e-15,rtol=0))
                if len(index)!=1:
                    raise ValueError("Missing grating reference wavelength")
                self.efficiency[index[0]] = [a["predicted_fraction"] for a in line["orders"]]

    def disperse(self,rays):
        if self.slot!="grating" or rays is None:
            return rays
        p,q = (rays[k].astype(float) for k in ("start_m","end_m"))
        signs = np.where(p[:,2]<0.,-1.,1.) if self.dual else np.ones(len(p))
        take = ((np.abs(p[:,0]-self.face)<1.e-7)&(q[:,0]>p[:,0])&
                (np.linalg.norm(p[:,1:]-signs[:,None]*self.centre,axis=1)<=DIE*MM))
        # Native downstream card reflections belong to the bare substrate.
        # The grating continuation is single pass and stops on the witness.
        keep = ~take&(p[:,0]<self.face+1.e-7)
        out = {k:rays[k][keep] for k in DRAWN_FIELDS}
        if not take.any():
            return out
        idx = np.repeat(np.flatnonzero(take),3)
        m = np.tile(np.array(ORDERS),int(take.sum()))
        lane = rays["lane"][idx]
        d = q[idx]-p[idx]
        d /= np.linalg.norm(d,axis=1)[:,None]
        # Preserve the component along the grooves. The table law solves
        # the remaining XZ plane with the projected wavelength.
        rho = np.hypot(d[:,0],d[:,2])
        one = np.ones(len(d))
        zero = np.zeros(len(d))
        result = _chunked("landing",256,laws=AIM,m=m.astype(float)*signs[idx],wavelength=self.waves[lane]/rho,
            pitch=self.spec["pitch_m"]*one,dx=d[:,2]/rho,dz=d[:,0]/rho,nx=zero,nz=one,rx=one,rz=zero,
            gx=zero,gz=self.x-p[idx,0],ux=one,uz=zero)
        delta = np.column_stack([self.x-p[idx,0],d[:,1]*result["distance"]/rho,result["slide"]])
        end = p[idx]+delta
        for plane in ((FRONT-WALL/2+self.shift)*MM,EXIT+self.shift*MM):
            v = p[idx]+delta*((plane-p[idx,0])/delta[:,0])[:,None]
            blocked = (np.linalg.norm(v[:,1:]-signs[idx,None]*self.centre,axis=1)>.00261)&(end[:,0]>plane)
            end[blocked] = v[blocked]
        added = {k:rays[k][idx] for k in DRAWN_FIELDS}
        added.update(start_m=p[idx],end_m=end,power=rays["power"][idx]*self.efficiency[lane,m+1],
                     hit_triangle=np.full(len(idx),-1,np.int32))
        if self.protected:
            added = self.window(added)
        return {k:np.concatenate((out[k],added[k])) for k in DRAWN_FIELDS}

    def window(self,rays):
        """Two power-normalised Jones boundaries after the grating, direct path only."""
        from camera_designer import volume_march as vm
        from camera_software.complex_optical_operators import dielectric_interface
        clear = self.clear
        n = vm.glass(GLASS).index(self.waves)
        streams = []
        for i,(p,q) in enumerate(zip(rays["start_m"],rays["end_m"])):
            z = self.window_z*(-1 if self.dual and p[2]<0 else 1)
            d = (q-p)/np.linalg.norm(q-p)
            power = rays["power"][i]
            def segment(a,b,w):
                streams.append((i,a,b,w))
            if q[0]<(PANE_BACK+self.shift)*MM:
                segment(p,q,power)
                continue
            def along(a,v,x):
                return a+v*((x*MM-a[0])/v[0])
            def occluded(a):
                return np.hypot(a[1],a[2]-z*MM)>clear*MM
            seat = along(p,d,31.95+self.shift)
            front = along(p,d,PANE_BACK+self.shift)
            if occluded(seat) or occluded(front):
                segment(p,seat,power)
                continue
            segment(p,front,power)
            g = n[rays["lane"][i]]
            first = dielectric_interface(d,[-1,0,0],1.,g)
            v = first.transmitted_direction
            back = along(front,v,PANE_FRONT+self.shift)
            segment(front,back,power*np.linalg.norm(first.transmission.matrix)**2/2)
            second = dielectric_interface(v,[-1,0,0],g,1.)
            joint = second.transmission.matrix@first.transmission.matrix
            passed = power*np.linalg.norm(joint)**2/2
            direction = second.transmitted_direction
            lip = along(back,direction,GUARD_END+self.shift)
            if not occluded(back):
                segment(back,lip if occluded(lip) else along(back,direction,self.x/MM),passed)
        indices,p,q,power = zip(*streams)
        return dict({k:rays[k][list(indices)] for k in DRAWN_FIELDS},start_m=np.array(p),
                    end_m=np.array(q),power=np.array(power))

    def flights(self,rays):
        p,q = (rays[k].astype(float) for k in ("start_m","end_m"))
        # A flight has to pass out through the final cover. This rejects
        # backscatter from the card, leakage from the RGB aperture and ghosts
        # originating in front of the cover.
        i = (p[:,0]<self.exit)&(q[:,0]>self.exit+1.e-8)
        d = q[i]-p[i]
        at = p[i]+d*((self.exit-p[i,0])/d[:,0])[:,None]
        c=at[:,1:].copy()
        if self.dual:
            c[:,1]=np.abs(c[:,1])
        valid = np.linalg.norm(c-self.centre,axis=1)<=.00261
        if self.protected:
            valid &= np.hypot(c[:,0],c[:,1]-self.window_z*MM)<=self.clear*MM
        datum = 0. if self.dual else CENTRE
        d = d[valid]
        d /= np.linalg.norm(d,axis=1)[:,None]
        xyz=q[i][valid].copy()
        xyz[:,1:]-=datum
        on_card=np.abs(xyz[:,0]-self.x)<1.e-7
        if self.radius is not None:
            from studio_witness import SEGMENTS
            # A point on an inscribed lathe triangle lies between its
            # vertex sphere and the intersection of the two chord bounds.
            radius=np.linalg.norm(xyz-[self.x+self.radius,0.,0.],axis=1)
            on_card=(radius<=self.radius+1.e-7)&(radius>=self.radius*np.cos(np.pi/SEGMENTS)**2-1.e-7)
        return np.column_stack((at[valid,1:]-datum,d,q[i][valid,1:]-datum,
                                rays["power"][i][valid],rays["source"][i][valid],rays["lane"][i][valid],
                                on_card,xyz[:,0]))


class Emission:
    """Accumulate small exit records while the normal tracer supplies each burst."""
    def __init__(self,bake):
        self.terminal = Terminal(bake)
        self.sources = list(bake.meta["sources"])
        self.launch = np.zeros(len(self.sources))
        self.roots = 0
        self.rows = []
        self.plate_rows = []
        self.job = bake.meta["sha256"]

    def add(self,rays,roots):
        if rays is None:
            return
        # A flight inside the first optic can still be on bounce zero.
        launch = (rays["bounce"]==0)&(np.abs(rays["start_m"][:,0]+INJECTION)<1.e-6)
        if launch.sum()!=roots:
            raise ValueError("Incomplete launch record. Use a full five-source bake")
        self.launch += np.bincount(rays["source"][launch],rays["power"][launch],len(self.sources))
        self.roots += int(roots)
        self.rows.append(self.terminal.flights(rays))
        if self.terminal.dual:
            from drone_mirror_texture import sample
            self.plate_rows.append(sample(rays))

    def saved(self,bake):
        bake.verify()
        for _,_,path in bake.chunks():
            with np.load(path) as c:
                rays = self.terminal.disperse({k:c[k] for k in DRAWN_FIELDS})
                self.add(rays,int(c["roots"]))
        return self

    def bake(self,side=96):
        if not self.rows or not np.all(self.launch>0):
            raise ValueError("Wait for all five launch references")
        data = np.vstack(self.rows)
        source = data[:,8].astype(int)
        weights = data[:,7]/self.launch[source]
        hit = data[:,10].astype(bool)&(np.abs(data[:,5:7])<=self.terminal.half).all(1)
        def matrix(yz,half,take):
            rc = np.floor((.5+.5*yz[take]*[-1.,1.]/half)*side).astype(int)
            M = np.zeros((side,side,len(self.sources)))
            np.add.at(M,(*np.clip(rc.T,0,side-1),source[take]),weights[take])
            return M
        all_rays = np.ones(len(data),bool)
        exit_half=.00261+(self.terminal.centre[1] if getattr(self.terminal,"dual",False) else 0.)
        return dict(roots=self.roots,sources=self.sources,launch=self.launch.copy(),
            plate_samples=np.vstack(self.plate_rows) if getattr(self,"plate_rows",None) else np.empty((0,5)),
            target_x_m=self.terminal.x,card_x_m=data[:,11] if data.shape[1]>11 else np.full(len(data),self.terminal.x),
            half_m=self.terminal.half,exit_x_m=self.terminal.exit,exit_half_m=exit_half,protected=self.terminal.protected,
            exit_matrix=matrix(data[:,:2],exit_half,all_rays),matrix=matrix(data[:,5:7],self.terminal.half,hit),
            lanes_m=self.terminal.waves,direction=data[:,2:5],exit_yz_m=data[:,:2],card_yz_m=data[:,5:7],hit=hit,
            source=source,fraction=weights,wave_m=self.terminal.waves[data[:,9].astype(int)],
            job=json.dumps(self.job,sort_keys=True),wheels=self.terminal.notes["wheels"],
            drawing=json.dumps(self.terminal.notes["drawing"],sort_keys=True),
            scan_deg=self.terminal.notes["scan_deg"])


def replay(record,powers,plane="matrix"):
    watts = np.asarray(powers,dtype=float)
    if (watts.shape!=(len(record["sources"]),) or not np.isfinite(watts).all() or (watts<0).any()
            or plane not in ("matrix","exit_matrix")):
        raise ValueError("Use one nonnegative power for each source and a known plane")
    return record[plane]@watts


def measure(record):
    take = record["hit"]
    yz = record["card_yz_m"][take]
    w = record["fraction"][take]
    src = record["source"][take]
    measured = {}
    for i,name in enumerate(record["sources"]):
        own = src==i
        centre = np.average(yz[own],axis=0,weights=w[own]) if own.any() else None
        measured[str(name)] = dict(count=int(own.sum()),fraction=float(w[own].sum()),
            centroid_mm=None if centre is None else (centre*1000).tolist(),
            r80_mm=None if centre is None else radius(np.linalg.norm(yz[own]-centre,axis=1)*1000,w[own]))
    r = np.linalg.norm(yz,axis=1)
    r80 = radius(r,w) if len(w) else None
    exits={}
    if record.get("exit_half_m",0)>.00261:
        for label,k in (("pickoff",1),("through",-1)):
            side=k*record["exit_yz_m"][:,1]>0
            exits[label] = {name:int(np.count_nonzero(side & take & (record["source"]==i)))
                            for i,name in enumerate(record["sources"])}
    return dict(channels=measured,exits=exits,roots=int(record["roots"]),scan_deg=list(record["scan_deg"]),
        drawing=json.loads(str(record["drawing"])),equal_input_fraction=float(w.sum()/len(measured)),
        diameter80_mm=None if r80 is None else r80*2000,
        in_spot_fraction=0. if r80 is None else float(w[r<=r80].sum()/len(measured)))

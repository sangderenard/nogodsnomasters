"""Fit survey traffic in a straight section of the station's packed cable geometry.

The scale affects the station only. The far view and the close geometry
use the same curve. Keep the anchored frame in f64 until display.
"""
from dataclasses import dataclass
import numpy as np
from vehicle_mesh import _node_solid_geometry


@dataclass(frozen=True)
class Passage:
    scale: float = 64.
    wall_m: float = .18
    deck_y_m: float = -1.90
    lane_x_m: float = 1.16
    lane_y_m: float = .46
    guide_radius_m: float = .88
    guide_wall_m: float = .020

    def guides(self, centreline, up, *, tracking=True):
        """Hollow one-way polycarbonate guides along the metric portal path."""
        from connector_bin import _tube
        from light_table_parts import _machine,_port
        line = np.asarray(centreline,np.float64)
        if len(line)<4 or self.guide_radius_m<=0 or self.guide_wall_m<=0:
            raise ValueError("Need two interior samples and a positive bore and wall")
        paths = [[],[]]
        normals = []
        for i in range(1,len(line)-1):
            centre,basis = self.frame(line,i,up)
            up = basis[:,1]
            normals.append(up)
            for path,sign in zip(paths,(-1.,1.)):
                path.append(centre+basis[:,0]*self.lane_x_m*sign+up*self.lane_y_m)
        m = _machine("drone-guides","One-way drone guides","Opposed clear bores beside the walking deck.")
        for name,p in zip(("outbound","inbound"),(paths[0],paths[1][::-1])):
            part = _tube("transit."+name,p,self.guide_radius_m+self.guide_wall_m,
                         "clear-polycarbonate",role="transit-guide",sides=96,
                         sweep_inner_radius_m=self.guide_radius_m,traffic_direction=name)
            for k,i,j in (("entry",0,1),("exit",-1,-2)):
                v = p[i]-p[j]
                _port(part,k,"transit",p[i],v/np.linalg.norm(v),self.guide_radius_m,
                      mating=False,role="lane-"+k)
            m.parts.append(part)
            if tracking:
                from drone_guide_tracks import line_tape
                line_tape(m,part,np.asarray(p),normals[0 if name=="outbound" else -1])
        return m

    def frame(self, centreline, index, up):
        """Station sample -> metric local origin and orthonormal cross-section."""
        line = np.asarray(centreline,np.float64)
        if not 0<index<len(line)-1 or not np.isfinite(line).all():
            raise ValueError("Use an interior station sample")
        forward = line[index+1]-line[index-1]
        across = np.cross(up,forward)
        if not np.linalg.norm(across)>0:
            raise ValueError("The preceding deck normal must define a transverse frame")
        forward /= np.linalg.norm(forward)
        across /= np.linalg.norm(across)
        basis = np.column_stack([across,np.cross(forward,across),forward])
        return self.scale*line[index],basis

    def section(self, machine):
        import avatar_body
        import portal_graph
        doc = machine.document
        if doc["dock_connected"] or doc["hull_height_m"]!=0:
            raise ValueError("Use an undocked instrument about its hull datum")
        parts = [n for n in doc["nodes"] if n.get("in_view") and n["kind"]!="print"]
        triangles = np.vstack([_node_solid_geometry(n)[0].reshape(-1,3,3) for n in parts])
        person = avatar_body._standing()[0].copy().astype(np.float64)
        person[:,:,1] += self.deck_y_m
        outer = self.scale*portal_graph.THROAT
        r = outer-self.wall_m
        if not 0<r or self.deck_y_m>=0 or self.deck_y_m<=-r:
            raise ValueError("The deck must be below centre and inside the tube")
        # A sphere protects every attitude and every azimuth of the arm ring
        # for this elbow/reach pose. Use the entire mesh including the toes.
        radius = np.linalg.norm(triangles,axis=2).max()
        p = person[:,:,:2].reshape(-1,2)
        avatar_max = np.max(abs(p[:,0]))
        margins = dict(between_drones=2*(self.lane_x_m-radius),
            drone_to_wall=r-np.hypot(self.lane_x_m,self.lane_y_m)-radius,
            drone_to_deck=self.lane_y_m-radius-self.deck_y_m,
            drone_to_walker=np.hypot(max(0.,self.lane_x_m-avatar_max),
                max(0.,self.lane_y_m-p[:,1].max()))-radius,
            walker_to_wall=r-np.linalg.norm(p,axis=1).max())
        outer_guide = self.guide_radius_m+self.guide_wall_m
        margins.update(drone_to_guide=self.guide_radius_m-radius,
            guide_to_wall=r-np.hypot(self.lane_x_m,self.lane_y_m)-outer_guide,
            between_guides=2*(self.lane_x_m-outer_guide),
            guide_to_walker=margins["drone_to_walker"]+radius-outer_guide)
        if min(margins.values())<=0:
            raise ValueError("Flight or walking clearance lost")
        measurements = dict(guide_bore_m=2*self.guide_radius_m,guide_wall_m=self.guide_wall_m,scale=self.scale,outside_diameter_m=2*outer,clear_diameter_m=2*r,
            station_radius_m=self.scale*portal_graph.SIZE,deck_width_m=2*np.sqrt(r*r-self.deck_y_m**2),
            person_height_m=np.ptp(p[:,1]),full_rotation_diameter_m=2*radius,
            upright_sweep_m=2*np.linalg.norm(triangles[:,:,[0,2]],axis=2).max(),clearance_m=margins)
        return measurements,triangles,person


def plot(machine,out,*,section=Passage()):
    import json
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection
    from matplotlib.patches import Circle
    size,craft,person = section.section(machine)
    out.mkdir(exist_ok=True,parents=True)
    (out/"traffic.json").write_text(json.dumps(size,indent=2))
    fig = plt.figure(figsize=(13.4,7.6),facecolor="#0a1720")
    ax = fig.add_axes([.018,.04,.545,.92],aspect="equal")
    ax.set_xlim(-3.23,3.23)
    ax.set_ylim(-3.23,3.23)
    ax.axis("off")
    radius = size["clear_diameter_m"]/2
    ax.add_patch(Circle((0,0),size["outside_diameter_m"]/2,facecolor="#273f4e",edgecolor="#6a8d9d"))
    ax.add_patch(Circle((0,0),radius,facecolor="#102530",edgecolor="#537e91"))
    h = section.deck_y_m
    w = size["deck_width_m"]/2
    ax.plot([-w,w],[h,h],color="#91abb8",lw=3)
    ax.add_collection(PolyCollection(person[:,:,:2],facecolor="#f1ca81",edgecolor="none",antialiased=False))
    for sign in (-1,1):
        at = np.array([sign*section.lane_x_m,section.lane_y_m])
        ax.add_patch(Circle(at,section.guide_radius_m+section.guide_wall_m,
            facecolor="#87b5d2",edgecolor="#b8e9ff",lw=1.1))
        ax.add_patch(Circle(at,section.guide_radius_m,facecolor="#132f42",edgecolor="#589ab2",lw=.6))
        ax.add_patch(Circle(at,size["full_rotation_diameter_m"]/2,
            facecolor="#153e4c",edgecolor="#5baab1",ls="--",lw=1.2))
        xy = craft[:,:,[2,1]]*[sign,1]+at
        ax.add_collection(PolyCollection(xy,facecolor="#85e6d1",edgecolor="none",antialiased=False))
        ax.text(at[0],at[1]+1.07,"OUTBOUND" if sign==-1 else "INBOUND",color="#85e6d1",fontsize=10,ha="center")
    ax.text(0,h-.31,"%.2f m walking deck"%size["deck_width_m"],ha="center",color="#c9dce2",fontsize=11)
    def note(y,text,colour="#b4cbd3",fontsize=13,weight="normal"):
        fig.text(.578,y,text,color=colour,fontsize=fontsize,weight=weight)
    note(.839,"STATION     /     PASSAGE STUDY","#7bcebf",12,"bold")
    note(.749,"One-way Lexan tubes","#f0f6f8",24,"bold")
    note(.686,"%.2f m outside diameter at %g× exterior scale"%(2*(radius+section.wall_m),section.scale))
    note(.642,"%.2f m clear bore with %.0f mm walls"%(2*radius,section.wall_m*1000))
    for j,(v,text) in enumerate(((size["full_rotation_diameter_m"],"Full turning diameter"),
            (size["guide_bore_m"],"Inside diameter of each guide"),
            (size["clearance_m"]["drone_to_guide"],"Centred clearance to the guide"))):
        y=.507-j*.084
        note(y,"%.2f m"%v,"#85e6d1",17,"bold")
        fig.text(.684,y,text,fontsize=12,color="#dbe7eb")
    note(.183,"Dashed circles bound the fitted drone at any attitude.",fontsize=11)
    note(.144,"Each guide has a 20 mm clear polycarbonate wall.",fontsize=11)
    note(.105,"Straight section with a stationary person and no cargo.",fontsize=11)
    fig.savefig(out/"traffic.png",dpi=115)
    plt.close(fig)
    return size

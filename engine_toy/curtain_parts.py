"""Machine Sim curtain rail and offline poses from Turing's fabric kernel."""
from functools import lru_cache

import numpy as np

import connector_bin as cbin
from light_modifiers import _panel
from light_table_parts import _machine
from room_parts import _box
from simulation_override import OverridePort, SimulationOverride, TensorMessage


ROWS, COLUMNS = 12, 13
FRAME_RATE = 24
TRAVEL_FRAMES, SETTLE_FRAMES = 32, 12

# spring.network.batched and Nodus's resident FabricSpringRow implement the same stack ABI.
FABRIC_OVERRIDE = SimulationOverride("spring-fabric",(
    OverridePort("command","in",(
        TensorMessage("configure","f64",(8,256,38)),
        TensorMessage("tick_seconds","f64",()),
        TensorMessage("freeze","f64",(2,),1),
        TensorMessage("tabletop_contact","f64",(6,),2),
        TensorMessage("substeps","f64",(2,),3),
        TensorMessage("completion_target_ms","f64",(2,),4),
        TensorMessage("floor_contact","f64",(2,),5),
    )),
    OverridePort("positions","out",(TensorMessage("positions_m","f64",(8,256,3)),)),
),local_row="spring.network.batched",library_registrar="KernelLibrarySession::register_fabric_spring")


def card_design_inputs():
    import pcb
    carrier = pcb.Board("curtain-carrier",[pcb.Chip("rail","nodus",(
        pcb.Pin("command","state",pcb.TENSOR_HANDLE),pcb.Pin("positions","in",pcb.TENSOR_HANDLE),
    ))])
    return (pcb.Machine("draw-curtain",[carrier]),carrier.name,"spring-fabric-card",
            {"command":"rail.command","positions":"rail.positions"},FABRIC_OVERRIDE,FABRIC_OVERRIDE.contract())


@lru_cache(maxsize=1)
def manufactured_card():
    """Build the starting card through the normal rack job, with its fabrication revision."""
    import network
    import rest_chip
    from fab_process import FabBus
    from fabricator import fabricator_rack
    from server_os import Server

    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    manifests = rest_chip.fabricator_manifests({
        name:{"nodes":[node for node in nodes if node["identity"].startswith(name+"/")]}
        for name,_,_ in network.FABRICATOR
    })
    bus = FabBus()
    server = Server(manifests,bus)
    order,stock,interface = server.fabricate_simulation_card(*card_design_inputs())
    if stock:
        raise ValueError(f"The starting fabric card needs stock: {', '.join(stock)}")
    for _ in range(600):
        server.tick(15.)
        if bus.finished_outputs:
            (board,) = bus.finished_outputs.values()
            return interface,bus.layout_for(board),board
    raise ValueError(f"The starting fabric card did not finish: {order.state}")


def rail_reference(width, drop, fraction):
    panel_width = width/2
    column = np.arange(COLUMNS)
    pitch = panel_width/(COLUMNS-1)*(1.-.76*fraction)
    fabric_pitch = panel_width/(COLUMNS-1)*1.10
    shape = (2,ROWS,COLUMNS,3)
    reference = np.empty(shape)
    reference[...,0] = (column*pitch-panel_width)*np.array((1.,-1.))[:,None,None]
    reference[...,1] = -np.linspace(0,drop,ROWS)[None,:,None]
    reference[...,2] = (column%2)*np.sqrt(fabric_pitch**2-pitch**2)
    return reference


# This is the native fabric row's configure tensor. The positional and
# constitutive updates subsequently use its addressed tensor-state columns.
def fabric_config(reference):
    config = np.zeros((8,256,38),dtype="<f8")
    grid = np.arange(ROWS*COLUMNS).reshape(ROWS,COLUMNS)
    sheet = config[:2,:grid.size].reshape(2,ROWS,COLUMNS,38)
    sheet[...,:3] = reference
    sheet[...,6] = 1
    sheet[:,0,:,7] = 1
    sheet[...,8:11] = reference
    sheet[...,11:14] = (1.,2100.,9.)
    sheet[...,15] = -9.81
    config[:2,0,37] = (1,2)
    for index, (axis, active, neighbor) in enumerate((
        (2,slice(1,None),slice(None,-1)),(2,slice(None,-1),slice(1,None)),
        (1,slice(1,None),slice(None,-1)),(1,slice(None,-1),slice(1,None)),
    )):
        a,b = [slice(None)]*3,[slice(None)]*3
        a[axis],b[axis] = active,neighbor
        a,b = tuple(a),tuple(b)
        sheet[a+(17+index,)] = grid[b[1:]]
        column = slice(21+3*index,24+3*index)
        sheet[a+(column,)] = reference[b]-reference[a]
        sheet[a+(33+index,)] = 1
    return config


@lru_cache(maxsize=8)
def bake_curtain(width, drop):
    """Bake two rail-driven cloth panels, closed/open/closed, in rail coordinates."""
    from src.compiler.native_law_kernels import law_kernel
    from src.compiler.spring_network_law import INPUT_NAMES, compile_spring_network_step

    dt = 1 / (FRAME_RATE * 8)
    shape = (2, ROWS, COLUMNS, 3)
    stiffness = 2100.
    batch = int(np.prod(shape))
    kernel = law_kernel(compile_spring_network_step(), "spring_network_step", batch, "llvm")
    columns = {name: np.zeros(shape) for name in INPUT_NAMES}
    for name, value in (("stiffness", stiffness), ("inverse_mass", 1.),
                        ("occupied", 1.), ("dt", dt), ("drag", 9.)):
        columns[name].fill(value)
    columns["external_acceleration"][...,1] = -9.81
    columns["pinned"][:,0] = 1.
    left, right = slice(None,-1), slice(1,None)
    edges = ((2,right,left), (2,left,right), (1,right,left), (1,left,right))
    for i, (axis, active, _) in enumerate(edges):
        boundary = [slice(None)]*4
        boundary[axis] = active
        columns[f"edge_{i}"][tuple(boundary)] = 1.

    reference = rail_reference(width,drop,0.)

    def set_rail(open_fraction):
        reference[:] = rail_reference(width,drop,open_fraction)
        columns["anchor"][:,0] = reference[:,0]
        for i, (axis, active, neighbor) in enumerate(edges):
            target = [slice(None)]*4
            source = target.copy()
            target[axis], source[axis] = active, neighbor
            columns[f"rest_{i}"][tuple(target)] = reference[tuple(source)]-reference[tuple(target)]

    def step():
        positions = columns["position"]
        for i, (axis, active, neighbor) in enumerate(edges):
            target = [slice(None)]*4
            source = target.copy()
            target[axis], source[axis] = active, neighbor
            columns[f"neighbor_{i}"][tuple(target)] = positions[tuple(source)]
        result = kernel({name:value.ravel() for name,value in columns.items()})
        positions[:] = result["position_next"].reshape(shape)
        columns["velocity"][:] = result["velocity_next"].reshape(shape)

    set_rail(0.)
    columns["position"][:] = reference
    for _ in range(FRAME_RATE * 8 * 2):
        step()
    frames = [columns["position"].copy()]
    for opened in (True, False):
        for frame in range(TRAVEL_FRAMES + SETTLE_FRAMES):
            for substep in range(8):
                t = min((frame+(substep+1)/8) / TRAVEL_FRAMES, 1.)
                eased = t*t*(3.-2.*t)
                set_rail(eased if opened else 1.-eased)
                step()
            frames.append(columns["position"].copy())
    frames = np.asarray(frames,dtype=np.float32)
    if not np.isfinite(frames).all():
        raise ValueError("Curtain bake produced non-finite mesh coordinates")
    frames.flags.writeable = False
    return frames


def curtain(width, drop, *, opened=True, ceiling_clearance=.23, material="bed-linen"):
    """Place a curtain with the settled fabric mesh, rail and baked pose contract."""
    machine = _machine("draw-curtain", "Draw curtain", "Two pleated fabric panels on a ceiling track.")
    width, drop = round(width, 6), round(drop, 6)
    last_open = TRAVEL_FRAMES + SETTLE_FRAMES
    frame = bake_curtain(width, drop)[last_open if opened else 0]
    pull_x = width/2+.12
    grip = (pull_x,-min(drop*.60,1.43),-.10)
    machine.parts.append(_box(
        "draw-curtain.rail",(-width/2-.045,.014,-.055),(width/2+.045,.049,.14),"aluminium",
        curtain_track={"center_m":[0.,0.,0.],"width_m":width,"drop_m":drop,"fps":FRAME_RATE,"opened":opened,
                       "open_frame":last_open,"close_frame":2*last_open,"pull":{"center_m":grip},
                       "material":material}, cutaway_hidden=True,
    ))
    machine.parts.append(cbin._tube("draw-curtain.pull_cord", [(pull_x,.024,-.02),grip], .0035,
                                   "bed-linen",cutaway_hidden=True))
    machine.parts.append(cbin._lathe("draw-curtain.pull_grip",grip,(0,1,0),
                                    [(-.045,0),(-.043,.016),(.03,.016),(.045,0)],"studio-oak",
                                    cutaway_hidden=True))
    from fab_process import workpiece_mesh

    interface,card,workpiece = manufactured_card()
    socket_x, socket_y, socket_z = pull_x-.21,grip[1]+.22,-.18
    card_at = np.array((socket_x-card.design.width*.0005,socket_y+.008,socket_z-.085))
    mount_at = np.array((socket_x-card.design.width*.0005,socket_y-.005,socket_z+.018))
    slot = _box("draw-curtain.card_socket",(socket_x-.059,socket_y-.024,socket_z),
                (socket_x+.059,socket_y+.011,socket_z+.024),"black-nylon",
                role="pcb-slot",cutaway_hidden=True,
                override_socket={"interface":interface,"center_m":(socket_x,socket_y,socket_z-.012),
                                 "card_offset_m":(mount_at-card_at).tolist()})
    machine.parts.append(slot)
    machine.parts.append(_box("draw-curtain.card_tray",(socket_x-.065,socket_y-.016,socket_z-.10),
                              (socket_x+.065,socket_y-.008,socket_z),"studio-oak",cutaway_hidden=True))
    identity = "draw-curtain.fabric_card"
    card_parts = workpiece_mesh(card,workpiece,identity,tuple(card_at),(1.,0.,0.),(0.,1.,0.))
    for part in card_parts:
        part.attributes["cutaway_hidden"] = True
    card_parts[0].attributes["override_card"] = {"interface":interface,"revision":workpiece.fabrication_key}
    machine.parts.extend(card_parts)
    for index, x in enumerate(np.linspace(-width*.46,width*.46,4)):
        machine.parts.append(_box(f"draw-curtain.ceiling_mount_{index}",
                                  (x-.016,.047,.012),(x+.016,ceiling_clearance,.042),
                                  "white-stucco", cutaway_hidden=True))
    for panel, leaf in enumerate(frame):
        for row in range(ROWS-1):
            for column in range(COLUMNS-1):
                a,b,c,d = leaf[row,column],leaf[row,column+1],leaf[row+1,column+1],leaf[row+1,column]
                machine.parts.append(_panel(f"draw-curtain.fabric_{panel}_{row}_{column}",
                                            a,b,c,d,material,curtain_pose_member=True,cutaway_hidden=True))
    return machine


def export_curtain_poses(nodes, destination):
    """Export local-space vertices once per dimension pair, with instance transforms."""
    from studio_materials import entry

    tracks = []
    arrays = {}
    for node in nodes:
        if not (track := node.get("curtain_track")):
            continue
        if track.get("kind") == "accordion":
            from studio_arch import bake_accordion

            key = "accordion-{face}-{vanes}-{0:.4f}-{1:.4f}".format(*track["opening_m"], **track)
            if key not in arrays:
                arrays[key], arrays[f"triangles-{key}"] = bake_accordion(track)
            from studio_arch import _amounts

            tracks.append({**track,"rail":node["identity"],"vertices":key,"axes":node["box_axes"],
                           "material":entry(track["material"])["studio"],
                           "amounts":_amounts()[:track["open_frame"]+1].tolist()})
            continue
        shape = track["width_m"], track["drop_m"]
        key = f"{shape[0]:.6f}x{shape[1]:.6f}"
        if key not in arrays:
            arrays[key] = bake_curtain(*shape).reshape(-1,2*ROWS*COLUMNS,3)
            half = TRAVEL_FRAMES+SETTLE_FRAMES
            elapsed = np.arange(2*half+1)
            t = np.clip(np.where(elapsed<=half,elapsed,elapsed-half)/TRAVEL_FRAMES,0.,1.)
            t = t*t*(3.-2.*t)
            amounts = np.where(elapsed<=half,t,1.-t)
            arrays[f"rail-{key}"] = np.array([rail_reference(*shape,a) for a in amounts],dtype="<f8")
            arrays[f"config-{key}"] = fabric_config(rail_reference(*shape,1.))
        tracks.append({**track,"rail":node["identity"],"vertices":key,"axes":node["box_axes"],
                       "material":entry(track["material"])["studio"],
                       "simulation_override":FABRIC_OVERRIDE.contract()})
    if not tracks:
        return None
    grid = np.arange(ROWS*COLUMNS,dtype=np.uint32).reshape(ROWS,COLUMNS)
    a,b,c,d = grid[:-1,:-1],grid[:-1,1:],grid[1:,1:],grid[1:,:-1]
    faces = np.stack((a,b,c,a,c,d),axis=-1).reshape(-1,3)
    arrays["triangles"] = np.concatenate((faces,faces[:,::-1]+ROWS*COLUMNS))
    file = "curtain-poses.npz"
    np.savez_compressed(destination / file, **arrays)
    return {"file":file,"tracks":tracks}

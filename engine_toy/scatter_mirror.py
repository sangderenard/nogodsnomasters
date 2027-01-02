"""The Dark Studio's removable faceted mirror experiment.

A powered collimator bank points along X. The front of the stock tip/tilt
mount folds it toward +Z. Fit each facet in the beam's projected coordinates.
The facet geometry is the calibration target, never a preassigned ray direction.
"""
from dataclasses import dataclass, replace

import numpy as np

import light_table_parts as ltp
from light_table_scene import Placement, compose, compose_programmed_lasers, programmed_steady_gains, yaw
from light_table_parts import _contact
from machines import MachinePart
from modular_assembly import AssembledMachine
from optical_bench_parts import kinematic_mirror_mount
from drone_scan import INTENT_WORDS, SIDE
from scatter_cluster import CircularFill, placements as head_placements


X, Y, Z = np.eye(3)
FOLD = np.asarray(yaw(-np.pi/4))
LINES = ("green", "red", "cyan")
# Geometric test settings. The 3.5 mm beam lands on an 8 x 8 mosaic.
CELLS = 8
FIELD_DEG = 4.
FILL = .96
LIFT = .00008


def _unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def mirror(offsets, *, cells=CELLS, field_deg=FIELD_DEG, fill=FILL, register_m=None, raster=False):
    """Cut a separate relief patch for each collimator on the same dark backing."""
    diameter = ltp.kit("cps_beam_d")
    if not (1 <= len(offsets) <= 5 and isinstance(cells, int) and 1 <= cells <= 32
            and 0 < fill <= 1 and 0 <= field_deg <= 12):
        raise ValueError("Invalid facet layout")
    optic_d = max(.0254, 2*max(np.hypot(y,np.sqrt(2)*z) for y,z in offsets)+.012)
    mount = kinematic_mirror_mount(optic_diameter_m=optic_d)
    plate, = (p for p in mount.parts if p.part_role == "optic")
    surface = plate.attributes.pop("optic")
    centre = np.asarray(surface["face_center_m"])
    plate.attributes["scatter_substrate"] = dict(centre_m=centre.tolist(), diameter_m=optic_d,
                                                   cells=cells, field_deg=field_deg, fill=fill)
    plate.material, plate.part_role = "blackened_steel", "mirror-substrate"
    step = diameter / cells
    rim = np.array([[-.010,-.007,0.],[.010,-.007,0.],[.010,.007,0.],[-.010,.007,0.]])
    flat = MachinePart(plate.identity+".return", "optic", tuple(centre+LIFT*Z), (.010,.007,1e-6),
        mass_kg=2700*.020*.014*2.e-6, material="aluminum_mirror", part_role="receive-mirror",
        attributes=dict(shape="panel", panel_thickness_m=2.e-6, panel_corners_m=rim.tolist(),
                        face_normal=Z.tolist(), reflectance=surface["reflectance"]))
    mount.parts.append(flat)
    mount.lines.append(_contact(flat.identity+".seat",plate.identity,flat.identity))
    if raster:
        from scatter_raster import fit_mirrors
        fit_mirrors(mount,plate,offsets,centre+LIFT*Z,register_m,surface["reflectance"])
        return mount, centre + LIFT*Z
    for channel,(offset,z_offset) in enumerate(offsets):
        for row, col in np.ndindex(cells, cells):
            s, t = (np.array((col,row))+.5)/cells*2-1
            aim = Z + np.tan(np.deg2rad(.5*field_deg))*(s*X+t*Y)
            if register_m is not None:
                # Corresponding facets from displaced cans aim at one card coordinate.
                origin = FOLD @ [np.sqrt(2)*(z_offset+s*diameter/2),offset+t*diameter/2,0.]
                aim = register_m*aim-origin
            normal = _unit(_unit(aim) - X)
            local = FOLD.T @ normal
            # Each facet's outline lies within its own cell on the substrate.
            half = .5*step*fill
            u, v = np.sqrt(2)*half*X, half*Y
            u -= Z*(u@local)/local[2]
            v -= Z*(v@local)/local[2]
            xy = np.array((np.sqrt(2)*(z_offset+s*diameter/2),offset+t*diameter/2,LIFT))
            corners = np.array((-u-v,u-v,u+v,-u+v))
            if np.min(xy[2]+corners[:,2]) <= 0:
                raise ValueError("A facet cuts through the substrate. Increase cell count or reduce field.")
            ident = f"{plate.identity}.patch{channel}_r{row}_c{col}"
            tile = MachinePart(ident, "optic", tuple(centre+xy), tuple(np.max(abs(corners),axis=0)+1.e-6),
                mass_kg=float(2700*4*np.linalg.norm(np.cross(u,v))*2e-6), material="aluminum_mirror",
                part_role="mirror-facet", attributes=dict(shape="panel", panel_thickness_m=2e-6,
                    panel_corners_m=corners.tolist(), face_normal=local.tolist(), channel=channel,
                    facet_rc=[row,col], reflectance=surface["reflectance"]))
            mount.parts.append(tile)
            mount.lines.append(_contact(ident+".seat", plate.identity, ident))
    return mount, centre + LIFT*Z


def dark_lab(*, distance=.28, lines=LINES, cells=CELLS, field_deg=FIELD_DEG, fill=FILL, capped=False,
             photo_server=False, plugged=True, five=False, raster=False, sync=True, **optics):
    """Reconfigure a copy of the actual laboratory table. Retain its lasers, pots, drive and one card."""
    from dark_studio_bench import dark_studio_bench_placements

    if len(set(lines)) != len(lines) or not lines or not set(lines) <= set(LINES) or not .06 <= distance <= .46:
        raise ValueError("Use one to three distinct laboratory lines and a card on the table")
    stock, stage, deck, height = dark_studio_bench_placements()
    named = {p.name:p for p in stock}
    bx, _, bz = named["breadboard"].at_m
    fold = np.array((bx, height, bz-.16))
    if five:
        from scatter_spectrum import RING, mount_banks
        spec = RING
    else:
        spec = CircularFill(count=len(lines))
    offsets = tuple(spec.centres())
    mount, face = mirror(offsets, cells=cells, field_deg=field_deg, fill=fill,
                         register_m=distance if five or raster else None,raster=raster)
    foot = fold - FOLD @ face
    placements = [named[k] for k in ("product_stage","breadboard","supply","programmer")]
    tower = ltp.optical_block(.06, foot[1]-deck, .06)
    placements.extend([Placement("mirror_post", tower, (foot[0],deck,foot[2])),
                       Placement("mosaic", mount, tuple(foot), tuple(map(tuple,FOLD)))])
    placements.append(Placement("laser_base", ltp.optical_block(.030, height-deck-spec.radius, .040),
                                (fold[0]-.07,deck,fold[2])))
    channels, pots, modules = {}, {}, []
    if five:
        channels,pots,aux = mount_banks(placements,named,fold,stage,capped,**optics)
    else:
        for k,name in enumerate(lines):
            channels[k], pots[k] = "laser_"+name, "pot_"+name
            modules.append((channels[k],named[channels[k]].machine))
            placements.append(named[pots[k]])
        placements.extend(head_placements(spec,fold,modules,capped=capped,**optics))
    if raster:
        from scatter_raster import patch_controls
        patch_controls(placements,stage+.002)
        if sync:
            import camera_dt
            placements.append(camera_dt.patch(compose(placements),stage+.002))
    card = named["sensor_card"]
    front, = (p for p in card.machine.parts if "sensor" in p.attributes)
    placements.append(replace(card, at_m=(fold[0],deck,fold[2]+distance+front.half_extent_m[2]), rotation=None))
    if photo_server:
        from dark_photo_server import dark_photo_server
        from scatter_fiber import patch
        placements.append(Placement("photo_server",dark_photo_server(),(bx+.89,stage,bz)))
        if plugged:
            _, cord = patch(compose(placements))
            placements.append(cord)
    doc = compose_programmed_lasers(placements, channels, pot_channels=pots, floor_y_m=stage+.002, slack_fraction=.10)
    if five:
        doc["aux_lasers"] = aux
    doc.update(identity="dark-scatter-calibration", label="Dark Studio • Scatter mirror",
               beam_height_m=height, breadboard_deck_m=deck, calibration_origin_m=fold.tolist(),
               card_distance_m=distance)
    return AssembledMachine(doc["identity"],doc["label"],"Kinematic fold mirror and movable sensor card.",doc)


def solve_drive(doc, settings):
    from light_table_scene import sync_programmed_emitters
    if "aux_lasers" in doc:
        from scatter_spectrum import solve_banks
        return solve_banks(doc,settings)
    currents, gains = programmed_steady_gains(doc, dict.fromkeys(doc["programmed_lasers"],1.), settings)
    sync_programmed_emitters(doc, gains)
    volts, = (n["supply_volts"] for n in doc["nodes"] if n.get("placement")=="supply" and "supply_volts" in n)
    return dict(amps=currents, gains=gains, supply_w=volts*sum(currents.values()))


def faces(doc):
    """The same optical faces as the solid mesh, relative to the fold for float32 accuracy."""
    fold = np.asarray(doc["calibration_origin_m"])
    nodes = [n for n in doc["nodes"] if n.get("part_role")=="mirror-facet"]
    quads = np.array([np.asarray(n["panel_corners_m"])+(np.asarray(n["reference_position"])-fold)
                      +.5*n["panel_thickness_m"]*np.asarray(n["face_normal"]) for n in nodes])
    return quads[:,[(0,1,2),(0,2,3)],:].reshape(-1,3,3), nodes


def card_geometry(doc):
    from vehicle_mesh import _node_solid_geometry
    card, = (n for n in doc["nodes"] if n.get("placement")=="sensor_card" and "sensor" in n)
    return _node_solid_geometry(card)[0].reshape(-1,3,3)-doc["calibration_origin_m"]


def illumination(doc, side=SIDE):
    """Equal-area samples of each circular, collimated beam at its actual emitting face."""
    if "delivery" in doc:
        raise ValueError("Multimode delivery has no calibrated phase transfer")
    from camera_designer.studio_named_emitters import named_emitter

    count = side**2
    sample = np.arange(count)
    a = sample * np.pi * (3-np.sqrt(5))
    r = np.sqrt((sample+.5)/count)
    lasers = {}
    for k,name in doc["programmed_lasers"].items():
        lasers[k], = (n["emitter"] for n in doc["nodes"] if n.get("placement")==name and "emitter" in n)
    for k,name in doc.get("aux_lasers",{}).items():
        lasers[k+len(doc["programmed_lasers"])], = (n["emitter"] for n in doc["nodes"]
            if n["identity"].startswith("aux/"+name+"/") and "emitter" in n)
    rays = np.zeros((len(lasers),count,INTENT_WORDS), np.float32)
    wavelengths, gains = [], []
    for k,laser in lasers.items():
        if "inline_profile" in laser:
            from camera_designer.emitter_profile import EmitterProfile, CoherenceModel
            source = EmitterProfile.from_dict(laser["inline_profile"])
            if source.phase.model!=CoherenceModel.COHERENT:
                raise ValueError("Phase capture requires a coherent source")
            lam = source.spectral.center_um*1.e-6
        elif "probe_nm" in laser:
            lam = laser["probe_nm"]*1e-9
        else:
            spectrum = named_emitter(laser["profile"])[0]["definition"]["spectral"]
            lam = spectrum["center_um"]*1e-6
        wavelengths.append(lam)
        gains.append(laser["gain"])
        centre = np.asarray(laser["face_center_m"])-doc["calibration_origin_m"]
        direction = _unit(np.asarray(laser["direction"]))
        u = _unit(np.cross(direction,Y))
        v = np.cross(u,direction)
        disk = (np.cos(a)[:,None]*u + np.sin(a)[:,None]*v)*r[:,None]
        rays[k,:,:3] = centre + .5*laser["beam_diameter_m"]*disk
        rays[k,:,3:6] = direction
        rays[k,:,19] = 299792458./lam
        rays[k,:,22] = np.sqrt(laser["gain"]/count)
        rays[k].view(np.int32)[:,9] = k
    rays.view(np.int32)[:,:,7] = -1
    rays.view(np.uint32)[:,:,13] = np.arange(len(rays)*count).reshape(len(rays),count)
    return rays.reshape(len(rays),side,side,-1), np.array(wavelengths), np.array(gains)


@dataclass
class Calibration:
    origins: np.ndarray
    directions: np.ndarray
    fraction: np.ndarray
    wavelengths: np.ndarray
    facets: np.ndarray

    def write(self, path):
        np.savez_compressed(path, **vars(self))

    @classmethod
    def read(cls, path):
        with np.load(path,allow_pickle=False) as source:
            return cls(**source)

    def intents(self, vectors, gains):
        """The same optical calibration serves a new rigid pose and fresh electrical gains."""
        gains = np.asarray(gains, dtype=float)
        if gains.shape != self.wavelengths.shape or np.any(gains<0) or not np.isfinite(gains).all():
            raise ValueError("Supply the solved gain of each fitted module")
        block = np.zeros((*self.fraction.shape,INTENT_WORDS),np.float32)
        block[...,:6] = vectors
        block[...,19] = (299792458./self.wavelengths)[:,None,None]
        block[...,22] = np.sqrt(self.fraction*gains[:,None,None])
        block.view(np.int32)[...,7] = -1
        block.view(np.int32)[...,9] = np.arange(len(gains))[:,None,None]
        block.view(np.uint32)[...,13] = np.arange(self.fraction.size).reshape(self.fraction.shape)
        block[block[...,22]==0,3:6] = 0.  # T1's explicit no-ray / miss path
        return block


def calibrate(incident, wavelengths, hit, nodes):
    """Resolve each actual T1 landing against the surface that intercepted the collimator."""
    from camera_designer.parametric_surfaces import MirrorSurface
    mirror_surface = MirrorSurface()
    origins = np.zeros_like(incident[...,:3], dtype=float)
    directions = np.zeros_like(origins)
    fraction = np.zeros(hit.valid.shape)
    valid = hit.valid
    incoming = incident[...,3:6][valid].astype(float)
    origins[valid] = incident[...,:3][valid] + incoming*hit.range_m[valid,None]
    directions[valid] = _unit(np.array([mirror_surface.reflect(d, _unit(n.astype(float)))
                                        for d,n in zip(incoming,hit.normal[valid],strict=True)]))
    facets = np.where(valid,hit.triangle//2,-1)
    for channel in range(len(incident)):
        indices = facets[channel][valid[channel]]
        if any(nodes[index]["channel"] != channel for index in indices):
            raise ValueError("A beam struck a neighbouring colour's mosaic")
        fraction[channel][valid[channel]] = [nodes[i]["reflectance"]/valid[channel].size for i in indices]
    return Calibration(origins,directions,fraction,wavelengths,facets)


def response(calibration, result, material_rows):
    """Intrinsic diffuse response at the hit wavelength. No inferred RGB, path loss or receiver gain."""
    from camera_designer.spectral_upsampling import reflectance_at
    if len(material_rows) <= result.triangle.max():
        raise ValueError("Missing material for hit triangle")
    out = np.full(result.range_m.shape,np.nan)
    for triangle in np.unique(result.triangle[result.valid]):
        row = material_rows[triangle]
        if row["metal"] or row["trans"] or row["glass"] or row["opacity"] != 1.:
            continue
        rho = reflectance_at(row["albedo"], calibration.wavelengths*1.e9)
        for channel,value in enumerate(rho):
            out[channel][result.triangle[channel]==triangle] = value
    return out

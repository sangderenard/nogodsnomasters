"""The light-table parts as Studio objects: one definition, two consumers.

`light_table_parts.LIGHT_TABLE_PARTS` defines each part once, as a machine.
The Studio's optics station (turing/examples/meowdoku/web/
marble_optics_station.js) places the parts `studio_part_catalog` lists and
holds no dimension, material or declaration of its own. A catalogue entry
is exactly the machine's graph, read by the systems that already read it:

  triangles  engine_mesh's own mesh of the graph, metres, in the part frame
             (Y up, origin at the centre of the face the part stands on),
             with the body each triangle belongs to
  bodies     every graph node and every member edge engine_mesh draws:
             identity, role, the machine material, the Studio catalogue
             material the bridge declares for it (studio_materials.BRIDGE),
             and a node's declarations: emitter, optic, apertures,
             context_spheres, screen, sensor
  ports      every declared port (ground anchor, seats, apertures, contacts)

An optic node (`drawn_by: studio-optic`) has no triangles; its declared
prescription is the Studio object. A node with triangles whose material has
no Studio record is refused: the bridge must declare it first.

A part with a parameter the Studio chooses is listed once per value
(`VARIANTS`): the machine built with that value, nothing else changed.
"""
from __future__ import annotations

import numpy as np

import engine_mesh
import light_table_parts as ltp
import oscilloscope_parts
import tone_generator_parts
import crt_bench
import half_width_parts
import amplifier_parts
import lcd_display
import rack_parts
import raster_source_parts
import studio_materials

SCHEMA = "engine_toy.light-table-studio-parts.v1"


def _post_aligned_to_laser(machine) -> object:
    """Set the existing sliding post so this part meets the default laser axis."""
    default = ltp.post_mount().build_graph()
    post_top = next(port["position"][1] for node in default["nodes"]
                    for port in node.get("ports", ())
                    if port["port_role"] == "fixture-mount")
    laser = ltp.laser_module().build_graph()
    laser_axis = next(node["emitter"]["face_center_m"][1]
                      for node in laser["nodes"] if node.get("emitter"))
    target = machine.build_graph()
    optical_axes = [node["optic"]["vertex_m"][1]
                    for node in target["nodes"] if node.get("optic")]
    if not optical_axes:
        optical_axes = [aperture["center_m"][1]
                        for node in target["nodes"]
                        for aperture in node.get("apertures", ())]
    if not optical_axes or any(abs(axis - optical_axes[0]) > 1e-9
                               for axis in optical_axes[1:]):
        raise ValueError("the aligned post needs one declared optical-axis height")
    return ltp.post_mount(post_top_m=post_top + laser_axis - optical_axes[0])


def _prism_block_aligned_to_laser() -> object:
    post = ltp.post_mount().build_graph()
    post_top = next(port["position"][1] for node in post["nodes"]
                    for port in node.get("ports", ())
                    if port["port_role"] == "fixture-mount")
    laser = ltp.laser_module().build_graph()
    laser_axis = next(node["emitter"]["face_center_m"][1]
                      for node in laser["nodes"] if node.get("emitter"))
    prism = ltp.equilateral_prism().build_graph()
    sphere = next(sphere for node in prism["nodes"]
                  for sphere in node.get("context_spheres", ())
                  if sphere["role"] == "prism" and sphere["kind"] == "geometric")
    return ltp.optical_block(height_m=post_top + laser_axis - sphere["center_m"][1])

#: node keys copied to the Studio as declarations, unchanged
DECLARATIONS = ("door_closed_m", "emitter", "optic", "apertures", "context_spheres", "screen", "sensor",
                "optical_axis", "drawn_by", "control_role", "control_label",
                # instruments (oscilloscope_parts): the law stages a part runs, the
                # column a knob sets and how it steps
                "law", "law_column", "control_step", "control_multiplicative",
                # the panel region a control keeps clear for its label
                "label_region",
                # a tone generator's readout, switch positions, tuning and output
                "readout", "control_positions", "control_sweep_deg", "control_carry",
                "setting", "pointer_angle_deg",
                # a slide fader's travel, the direction it rises along, where its cap stands
                # (0 bottom .. 1 top) and its taper
                "control_travel_m", "control_axis", "control_position", "control_taper",
                # a raster source's disk drive: the medium a page loads a file through
                "media",
                # a speaker's cone: the band envelope that moves it, the audio it plays
                "driver",
                # an amplifier's VU meter: the needle's column, where 0 VU stands, its arc
                "meter", "indicator",
                # lit parts (led_parts): an LED's form and colour, a bar meter's scale, the
                # value a radio button sets on its column
                "led", "led_ladder", "control_value", "step_drive", "emission_gain",
                # seven-segment readouts (segment_display): a digit's field and the column it shows, a
                # segment's letter, a bar's cell
                "seven_segment", "segment", "bar",
                # the light a lit part joins when a photograph's lights run short
                # (Studio: one light per group and material, else one per piece)
                "light_group",
                # panel connectors: what a socket is and carries
                "connector", "connector_gender", "connector_flow", "carries",
                # a switched input's normal: the column it reads with nothing plugged in
                "closure",
                # tiny print (print_labels): a decal's text, ink and where its glyphs lie
                "print")

#: the parameter values the Studio chooses from: catalogue key -> builder
# Each laser key is a physical fixed-line module identity, not a wavelength pot.
VARIANTS = {
    **{f"laser-module/{profile}": (lambda p=profile: ltp.laser_module(profile=p))
       for profile in ("laser_633nm_HeNe", "laser_532nm_green", "laser_405nm_violet",
                       "laser_450nm_blue", "laser_488nm_cyan", "laser_594nm_amber",
                       "laser_650nm_red")},
    "optical-housing/plano-convex-f100": lambda: ltp.optical_housing(
        lens=ltp.plano_convex(0.100)),
    **{f"post-mount/{inches}in": (lambda height=inches: ltp.post_mount(
        post_top_m=height * ltp.INCH)) for inches in range(3, 25)},
    "post-mount/housing-at-laser-axis": lambda: _post_aligned_to_laser(
        ltp.optical_housing(lens=ltp.plano_convex(0.100))),
    "post-mount/pinhole-at-laser-axis": lambda: _post_aligned_to_laser(
        ltp.mounted_pinhole()),
    "optical-block/prism-at-laser-axis": _prism_block_aligned_to_laser,
    # Optical-bench parts the Dark Studio bench places with non-default settings.
    "kinematic-mirror-mount/dichroic-550nm": lambda: _obp().kinematic_mirror_mount(
        reflectance=0.95, dichroic_cutoff_nm=550.0),
    "equilateral-prism/50mm": lambda: ltp.equilateral_prism(side_m=0.050, height_m=0.050),
    "achromat-lens-housing/100mm": lambda: _obp().achromat_lens_housing(focal_length_m=0.100),
    **{f"diffraction-grating-mount/{lines}-per-mm": (lambda n=lines: _obp().diffraction_grating_mount(
        lines_per_mm=n, ruled_m=_obp().lab_kit("ruled_square"))) for lines in (100, 300, 600)},
    "iris-diaphragm/opening-0.35": lambda: _obp().iris_diaphragm(opening_fraction=0.35),
}


def _obp():
    import optical_bench_parts
    return optical_bench_parts


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    return value


def studio_part(key: str, machine) -> dict:
    """One catalogue entry: the machine's graph as the Studio places it."""
    graph = machine.build_graph()
    static, moving = engine_mesh.build_engine_mesh(graph)
    mesh = engine_mesh.merge_engine_meshes([static, moving])
    # engine_mesh names a node's mesh node_<identity> and a member's edge_<identity>
    owners = [("node", n) for n in graph["nodes"]] + [("member", e) for e in graph["edges"]]
    index = {("node_" if kind == "node" else "edge_")
             + o["identity"].replace("/", "_").replace(".", "_"): i
             for i, (kind, o) in enumerate(owners)}
    body_of = np.full(mesh.n_triangles, -1, np.int32)
    for name, (a, b) in zip(mesh.part_names, mesh.part_ranges):
        if name not in index:
            raise ValueError(f"{key}: mesh part {name!r} is neither a graph node nor a member")
        body_of[a:b] = index[name]
    if (body_of < 0).any():
        raise ValueError(f"{key}: triangles outside every graph body")
    bodies = []
    for i, (kind, o) in enumerate(owners):
        meshed = bool((body_of == i).any())
        if kind == "member" and not meshed:
            continue
        finish = o.get("surface_coat",o["material"])
        bridged = studio_materials.entry(finish)["studio"]
        if bridged is None and meshed:
            raise KeyError(f"{key}: {o['identity']} is meshed in {o['material']!r}, "
                           "which has no Studio catalogue record in the bridge")
        bodies.append({"identity": o["identity"], "kind": kind, "role": o.get("part_role", ""),
                       "material": o["material"], "studio_material": bridged, "_owner": i,
                       **({"surface_coat":finish} if finish!=o["material"] else {}),
                       **{k: _jsonable(o[k]) for k in DECLARATIONS if o.get(k) is not None}})
    position = {b.pop("_owner"): j for j, b in enumerate(bodies)}
    body_of = np.array([position[int(i)] for i in body_of], np.int32)
    # a port's role is optional (assembly_ports writes it only when set: a cable's ends have none)
    ports = [_jsonable({k: p.get(k, "") if k == "port_role" else p[k]
                        for k in ("identity", "part", "kind", "port_role", "position",
                                  "direction", "radius_m", "mating")})
             for n in graph["nodes"] for p in n.get("ports", ())]
    tri = mesh.tri_vertices().reshape(-1)
    nrm = mesh.tri_normals().reshape(-1)
    return {"key": key, "identity": machine.identity, "label": machine.label, "note": machine.note,
            # Keep the actual MachineSim graph beside its render mesh. Studio
            # placement can then bind named ports and move declared joint
            # groups without inferring mechanical structure from triangles.
            "graph": _jsonable(graph),
            # nanometre vertices keep the thinnest declared body (a 12.7 um foil) exact
            "triangles": {"vertices_m": np.round(tri, 9).astype(float).tolist(),
                          "normals": np.round(nrm, 5).astype(float).tolist(),
                          "body": body_of.tolist()},
            "bodies": bodies, "ports": ports}


def studio_part_catalog(*, include_instruments: bool = True) -> dict:
    """Every light-table part, and every Studio-chosen variant, as Studio objects."""
    builders = {**ltp.LIGHT_TABLE_PARTS, **_obp().OPTICAL_BENCH_PARTS, **VARIANTS}
    catalog={"schema": SCHEMA, "unit": "m", "frame": "Y up, optical axis +Z, origin on the contact face",
            "parts": [studio_part(key, build()) for key, build in builders.items()],
            # The programmer is fixed Studio furniture, not a part to take
            # from the optics pile. Its Machine ports are nevertheless the
            # electrical boundary the placed supply and lasers must reach.
            "programmer": studio_part("stage-programmer", ltp.stage_programmer())}
    if include_instruments:
        catalog["instruments"]=[studio_part(key, build()) for key, build in instrument_builders().items()]
    return catalog


def instrument_builders() -> dict:
    """Every bench instrument and assembled bench: catalogue key -> builder."""
    import vu_meter_parts
    import led_parts
    import synth_rack_parts
    import connector_bin
    import connectors
    import automation
    import automator_parts
    import clock_parts
    import sequencer_parts
    import beat_parts
    import arp_parts
    import fourtrack_parts
    import tape_mixer_parts
    import plotter_parts
    import modular_parts
    import envelope_parts
    import conduit_parts
    import power_room_parts
    import room_parts
    import building_parts
    import in_wall_parts
    import cable_factory
    import midi_parts
    import cv_override
    import dc_supply_parts
    import flash_parts
    import hot_light_parts
    import light_modifiers
    import photo_cabinet
    import ups_parts
    import battery_pack
    import car_battery
    import chip_programmer
    import fabricator
    import server_parts
    import fab_support
    import synth_bench
    from house_resident import geometry_filter
    from tone_waveform_board import wavetable_card, waveform_generator
    found = {**dc_supply_parts.DC_SUPPLY_PARTS, **flash_parts.FLASH_PARTS, **hot_light_parts.HOT_LIGHT_PARTS, **light_modifiers.MODIFIER_PARTS, **photo_cabinet.PHOTO_CABINET_PARTS, **ups_parts.UPS_PARTS, **battery_pack.BATTERY_PACK_PARTS, **car_battery.CAR_BATTERY_PARTS, **chip_programmer.CHIP_PROGRAMMER_PARTS, **fabricator.FABRICATOR_PARTS, **server_parts.SERVER_PARTS, **fab_support.SUPPORT_PARTS, **automator_parts.AUTOMATOR_PARTS, **clock_parts.CLOCK_PARTS, **sequencer_parts.SEQUENCER_PARTS, **beat_parts.BEAT_PARTS, **arp_parts.ARP_PARTS, **fourtrack_parts.FOURTRACK_PARTS, **tape_mixer_parts.TAPE_MIXER_PARTS, **plotter_parts.PLOTTER_PARTS, **modular_parts.MODULAR_PARTS, **envelope_parts.ENVELOPE_PARTS, **conduit_parts.CONDUIT_PARTS, **power_room_parts.POWER_ROOM_PARTS, **cable_factory.CABLE_FACTORY_PARTS, **midi_parts.MIDI_PARTS, **cv_override.CV_PARTS, **synth_bench.SYNTH_BENCH_PARTS, **connector_bin.CONNECTOR_PARTS, **connectors.CONNECTOR_PARTS, **synth_rack_parts.SYNTH_RACK_PARTS, **led_parts.LED_PARTS,**oscilloscope_parts.OSCILLOSCOPE_PARTS, **tone_generator_parts.TONE_GENERATOR_PARTS,
            **raster_source_parts.RASTER_SOURCE_PARTS, **half_width_parts.HALF_WIDTH_PARTS,
            **amplifier_parts.AMPLIFIER_PARTS, **lcd_display.LCD_PARTS, **vu_meter_parts.VU_METER_PARTS,
            **rack_parts.RACK_PARTS, **crt_bench.BENCH_PARTS, **room_parts.ROOM_PARTS,
            **building_parts.BUILDING_PARTS, **in_wall_parts.IN_WALL_PARTS}
    # every machine with controls servo'd, its automation port on its back, its back jacks and front controls on
    # boards of their own (routed once, then read back from board_layout.ROUTE_DIR)
    builders = {k: (lambda b=b: _with_boards(automation.fit(b()))) for k, b in found.items()}
    from safe_parts import safe_machine
    builders["acme-safe"] = safe_machine
    builders["geometry-filter-los"] = lambda: _with_boards(geometry_filter(with_los_selector=True))
    builders["tone-generator-waveform"] = lambda: _with_boards(waveform_generator())
    builders["wavetable-sd-card"] = wavetable_card
    return builders


def _with_boards(m):
    import back_panel
    import front_panel
    if getattr(m, "parts", None) is None:          # an assembled configuration: its machines carry their own
        return m
    for fit in (front_panel.fit, back_panel.fit):
        try:
            fit(m)
        except (ValueError, StopIteration):
            pass                    # no panel of that kind, or nothing a board could hold
    return m

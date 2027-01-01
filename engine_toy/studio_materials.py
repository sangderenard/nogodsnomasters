"""The bridge between the machine sim's material names and the Studio's.

A machine part names its material with one string. The machine sim keys
three tables by that string: mechanical (`milspec` through
`machine_materials`), electromagnetic (`em_materials`) and the preview
render colour (`engine_mesh`). The Studio has two of its own: the authored
PBR catalogue the browser picks from (`turing/examples/meowdoku/
material_catalog.py`, RGB, the names saved in Studio profiles) and the
optical catalogue with n/k and measured glass dispersion
(`camera_designer/optical_material.py`, `glass_catalog.py`).

Nothing matched one to the other except a shared spelling, and only by
accident. `BRIDGE` declares, for each machine material name, which record
it IS in each table -- or None where that table has no such material. No
name is ever matched by pattern.

`transport_row` gives the surface the Studio's ray transport needs, in the
`studio_parity_scenes.pbr_row` fields. It takes the optical record when
there is one (a mirror's reflectance from its n and k, a glass's index and
dispersion), because that is the physical description; otherwise the
Studio catalogue row, which is an authored RGB surface.
"""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
MEOWDOKU = _ROOT / "turing" / "examples" / "meowdoku"
SPECTRAL = _ROOT / "srv" / "state" / "content" / "checkouts" / "17" / "spectral-analyzer" / "claude__specular-caustics"

#: machine material name -> the record it is in each catalogue (None: not in it)
BRIDGE = {
    "tactical-olive": {"studio": "tactical_olive", "optical": None, "milspec": None, "em": None},
    # Studio stand paint (marble_light_stands.js DEFAULT_LIGHT_STAND_MATERIAL)
    "black_matte_paint": {"studio": "black_matte_paint", "optical": None,
                          "milspec": None, "em": None},
    # anodised 6061 bench hardware: lens tubes, posts' bases, mounts
    "black_anodize": {"studio": "black_anodize", "optical": "black_anodize",
                      "milspec": "6061t6", "em": "aluminium"},
    # first-surface aluminium mirror coating
    "aluminum_mirror": {"studio": "aluminum_mirror", "optical": "aluminum_mirror",
                        "milspec": "6061t6", "em": "aluminium"},
    # a ruled grating's opaque film: the optical catalogue's chrome mirror
    "chrome_mirror": {"studio": "chrome_mirror", "optical": "chrome_mirror", "milspec": None, "em": None},
    # pinhole foil: the optical catalogue's blackened steel
    "blackened_steel": {"studio": "blackened_steel", "optical": "blackened_steel", "milspec": None,
                        "em": None},
    # The meshed lens uses Studio clear glass for Phong. Transport reads the measured BK7 law.
    "N-BK7": {"studio": "marble_clear_glass", "optical": "BK7", "milspec": None, "em": "glass"},
    # Silica relief plates use the existing SiO2 Sellmeier record in transport.
    "FUSED-SILICA": {"studio": "marble_clear_glass", "optical": "SiO2", "milspec": None, "em": "glass"},
    # dispersing prism glass: the glass catalog's SF5 flint
    "SF5": {"studio": "sf5_prism_glass", "optical": "SF5", "milspec": None, "em": "glass"},
    # structural metals the machines already use
    "steel-plate": {"studio": "metal_steel", "optical": None, "milspec": "a36",
                    "em": "steel-plate"},
    "a36": {"studio": "metal_steel", "optical": None, "milspec": "a36", "em": "steel-plate"},
    "concrete": {"studio": "stucco_plaster", "optical": None, "milspec": None, "em": None},
    # a dispersed-liquid-crystal film between panes: milky with no field across it (display_panel_law says how it glows)
    "electroreactive-film": {"studio": "fabric_muslin_white", "optical": None, "milspec": None, "em": "glass"},
    "laminated-glass": {"studio": "marble_clear_glass", "optical": None, "milspec": None, "em": "glass"},
    "plastic": {"studio": "black_matte_paint", "optical": None, "milspec": None, "em": None},
    "stainless-sheet": {"studio": "metal_steel", "optical": None, "milspec": None, "em": "steel-plate"},
    "stainless-plate": {"studio": "metal_steel", "optical": None, "milspec": None, "em": "steel-plate"},
    "stainless-steel": {"studio": "metal_steel", "optical": None, "milspec": None, "em": "steel-plate"},
    "steel-sheet": {"studio": "metal_steel", "optical": None, "milspec": "a36", "em": "steel-plate"},
    "galvanized-sheet": {"studio": "metal_galvanized", "optical": None, "milspec": None, "em": "steel-plate"},
    "steel-mesh": {"studio": "metal_steel", "optical": None, "milspec": None, "em": "steel-plate"},
    "steel-pipe": {"studio": "metal_steel", "optical": None, "milspec": "a36", "em": "steel-plate"},
    "steel-shaft": {"studio": "metal_steel", "optical": None, "milspec": "4340qt", "em": "steel-plate"},
    "pressed-steel": {"studio": "metal_steel", "optical": None, "milspec": "a36", "em": "steel-plate"},
    "unresolved-composite": {"studio": "black_matte_paint", "optical": None, "milspec": None, "em": None},
    "washer-enamel": {"studio": "white_gloss_paint", "optical": None, "milspec": None, "em": None},
    "dryer-enamel": {"studio": "white_gloss_paint", "optical": None, "milspec": None, "em": None},
    "galvanized-steel": {"studio": "metal_galvanized", "optical": None, "milspec": None, "em": "steel-plate"},
    "aluminium": {"studio": "metal_aluminum", "optical": None, "milspec": "6061t6",
                  "em": "aluminium"},
    "copper": {"studio": "metal_copper", "optical": None, "milspec": None, "em": "copper"},
    "cast-iron": {"studio": "metal_iron", "optical": None, "milspec": None, "em": None},
    # the table top (the Studio table's own felt)
    "black_felt": {"studio": "black_felt", "optical": None, "milspec": None, "em": None},
    # a white card: the sensor card's face
    "painted-drywall": {"studio": "white_plaster", "optical": None, "milspec": None, "em": None},
    "white-stucco": {"studio": "white_plaster", "optical": None, "milspec": None, "em": None},
    "utility-plaster": {"studio": "stucco_plaster", "optical": None, "milspec": None, "em": None},
    "reference-gray": {"studio": "reference_gray18_matte", "optical": None, "milspec": None, "em": None},
    "pine-framing": {"studio": "fibre_beige", "optical": None, "milspec": None, "em": None},
    "coop-treated-pine": {"studio": "fibre_beige", "optical": None, "milspec": None, "em": None},
    "coop-farmhouse-yellow": {"studio": "cable_band_yellow", "optical": None, "milspec": None, "em": None},
    "coop-tar-gravel": {"studio": "black_matte_paint", "optical": None, "milspec": None, "em": None},
    "coop-run-bedding": {"studio": "fibre_beige", "optical": None, "milspec": None, "em": None},
    "yard-turf": {"studio": "fabric_velvet_blue", "optical": None, "milspec": None, "em": None},
    "garden-leaf": {"studio": "earth_wire_green", "optical": None, "milspec": None, "em": None},
    "garden-leaf-light": {"studio": "reference_green_matte", "optical": None, "milspec": None, "em": None},
    "garden-water": {"studio": "marble_clear_glass", "optical": None, "milspec": None, "em": "glass"},
    # the CAT plant's brine pool
    "water": {"studio": "marble_clear_glass", "optical": None, "milspec": None, "em": "glass"},
    "yard-subsoil": {"studio": "stucco_plaster", "optical": None, "milspec": None, "em": None},
    # the Dark Studio light table's sand bed (a holography sand table: optics stand in dry washed silica sand)
    "light-table-sand": {"studio": "stucco_plaster", "optical": None, "milspec": None, "em": None},
    "yard-paver": {"studio": "reference_gray18_matte", "optical": None, "milspec": None, "em": None},
    "rear-masonry-mortar": {"studio": "stucco_plaster", "optical": None, "milspec": None, "em": None},
    "rear-masonry-0": {"studio": "stucco_plaster", "optical": None, "milspec": None, "em": None},
    "rear-masonry-1": {"studio": "stucco_plaster", "optical": None, "milspec": None, "em": None},
    "rear-masonry-2": {"studio": "stucco_plaster", "optical": None, "milspec": None, "em": None},
    "studio-oak": {"studio": "fibre_beige", "optical": None, "milspec": None, "em": None},
    # the office bulletin board: its cork face and the sheets pinned to it
    "cork-board": {"studio": "fibre_beige", "optical": None, "milspec": None, "em": None},
    "bond-paper": {"studio": "fabric_muslin_white", "optical": None, "milspec": None, "em": None},
    "studio-wall": {"studio": "white_plaster", "optical": None, "milspec": None, "em": None},
    "studio-sweep": {"studio": "fabric_muslin_white", "optical": None, "milspec": None, "em": None},
    "darkroom-felt": {"studio": "black_felt", "optical": None, "milspec": None, "em": None},
    "cutaway-section-wall": {"studio": "marble_clear_glass", "optical": None, "milspec": None, "em": None},
    "house-plaster": {"studio": "white_plaster", "optical": None, "milspec": None, "em": None},
    "roof-shingle": {"studio": "stucco_plaster", "optical": None, "milspec": None, "em": None},
    "pv-cell-blue": {"studio": "fabric_velvet_blue", "optical": None, "milspec": None, "em": None},
    "entry-door-blue": {"studio": "fabric_velvet_blue", "optical": None, "milspec": None, "em": None},
    "garage-door-enamel": {"studio": "white_gloss_paint", "optical": None, "milspec": None, "em": None},
    "bed-linen": {"studio": "fabric_muslin_white", "optical": None, "milspec": None, "em": None},
    "bed-throw": {"studio": "fabric_velvet_blue", "optical": None, "milspec": None, "em": None},
    "bath-tile": {"studio": "ceramic_porcelain", "optical": None, "milspec": None, "em": None},
    "bath-porcelain": {"studio": "white_gloss_paint", "optical": None, "milspec": None, "em": None},
    "technical-opal-emitter": {"studio": "rack_lamp_white", "optical": None, "milspec": None, "em": None},
    # a lit softbox's front cloth and a lit fresnel's lens: what shines at the set
    "diffusion-fabric-lit": {"studio": "rack_lamp_white", "optical": None, "milspec": None, "em": None},
    "fresnel-lens-lit": {"studio": "rack_lamp_white", "optical": None, "milspec": None, "em": None},
    "fluorescent-envelope": {"studio": "rack_lamp_white", "optical": None, "milspec": None, "em": None},
    "sodium-arc-envelope": {"studio": "sodium_arc_envelope", "optical": None, "milspec": None, "em": None},
    "box-blue-pvc": {"studio": "cable_band_blue", "optical": None, "milspec": None, "em": None},
    "pvc-pipe-white": {"studio": "ivory_nylon", "optical": None, "milspec": None, "em": None},
    "pvc-pipe-black": {"studio": "black_gloss_paint", "optical": None, "milspec": None, "em": None},
    "pvc-pipe-grey": {"studio": "mains_cord_grey", "optical": None, "milspec": None, "em": None},
    "pvc-pipe-violet": {"studio": "cable_band_violet", "optical": None, "milspec": None, "em": None},
    "pvc-pipe-blue": {"studio": "cable_band_blue", "optical": None, "milspec": None, "em": None},
    # crt_bench: the IBM ring stack cable's dark grey jacket
    "pvc-grey-dark": {"studio": "cable_band_grey", "optical": None, "milspec": None, "em": None},
    "door-enamel": {"studio": "white_gloss_paint", "optical": None, "milspec": None, "em": None},
    "door-panel": {"studio": "fibre_beige", "optical": None, "milspec": None, "em": None},
    "studio-carpet": {"studio": "fabric_velvet_blue", "optical": None, "milspec": None, "em": None},
    "acoustic-felt": {"studio": "fabric_canvas_cotton", "optical": None, "milspec": None, "em": None},
    "lamp-leg-ivory": {"studio": "ivory_nylon", "optical": None, "milspec": None, "em": None},
    "lamp-shade-gold": {"studio": "fabric_muslin_white", "optical": None, "milspec": None, "em": None},
    "lamp-shade-amber": {"studio": "fabric_canvas_cotton", "optical": None, "milspec": None, "em": None},
    "card-stock": {"studio": "white_plaster", "optical": None, "milspec": None, "em": None},
    # a softbox's white diffusion fabric (its exit close to Lambertian): matte white
    "diffusion-fabric": {"studio": "white_plaster", "optical": None, "milspec": None, "em": None},
    # wire insulation
    "pvc-insulation": {"studio": "black_gloss_paint", "optical": None, "milspec": None,
                       "em": None},
    # the oscilloscope (oscilloscope_parts): its tube envelope has no measured
    # glass record yet, so it is the Studio's clear glass surface only
    "crt-glass": {"studio": "marble_clear_glass", "optical": None, "milspec": None,
                  "em": "glass"},
    # a rack cabinet's door pane (rack_cabinet): grey-tinted float glass
    "smoked-glass": {"studio": "rack_door_smoked_glass", "optical": None, "milspec": None,
                     "em": "glass"},
    # the CRT's phosphor coat (oscilloscope_parts): its emission is its law's
    # (crt_screen); drawn as the Studio's white plaster until it has a record
    "crt-phosphor": {"studio": "white_plaster", "optical": None, "milspec": None, "em": None},
    # glass-epoxy circuit boards inside the scope case
    "fr4-laminate": {"studio": "reference_green_matte", "optical": None, "milspec": None,
                     "em": None},
    # lab-instrument cases (oscilloscope_parts): the wrapper's beige wrinkle
    # paint, drawn as the Studio's beige rough plaster until it has a record,
    # and the white enamel of the knobs' scale rings and pointers
    "beige-wrinkle-paint": {"studio": "stucco_plaster", "optical": None, "milspec": None,
                            "em": None},
    # The tone generator LCD backing and its dark physical segment electrodes.
    "lcd-reflector": {"studio": "rack_lcd_backlight_green", "optical": None, "milspec": None,
                      "em": None},
    "lcd-segment-ink": {"studio": "rack_lcd_segment_ink", "optical": None, "milspec": None,
                        "em": None},
    # An indicator lens for the sampler's physical disk reads.
    "lamp-lens-green": {"studio": "rack_disk_read_led_green", "optical": None, "milspec": None,
                        "em": None},
    # LED lenses and a lamp button's cap (led_parts), each colour its own emitter
    "led-lens-green": {"studio": "rack_led_green", "optical": None, "milspec": None, "em": None},
    "led-lens-amber": {"studio": "rack_led_amber", "optical": None, "milspec": None, "em": None},
    "led-lens-red": {"studio": "rack_led_red", "optical": None, "milspec": None, "em": None},
    "lamp-lens-white": {"studio": "rack_lamp_white", "optical": None, "milspec": None, "em": None},
    # the same lenses dark (led_parts.lit_state): tinted glass, no emission
    "led-lens-green-off": {"studio": "rack_led_green_off", "optical": None, "milspec": None, "em": None},
    "led-lens-amber-off": {"studio": "rack_led_amber_off", "optical": None, "milspec": None, "em": None},
    "led-lens-red-off": {"studio": "rack_led_red_off", "optical": None, "milspec": None, "em": None},
    "led-lens-blue": {"studio": "rack_led_blue", "optical": None, "milspec": None, "em": None},
    "led-lens-blue-off": {"studio": "rack_led_blue_off", "optical": None, "milspec": None, "em": None},
    "vrla-case": {"studio": "vrla_case_abs", "optical": None, "milspec": None, "em": None},
    # a car battery's polypropylene case and lid, its lead terminal posts
    "polypropylene-black": {"studio": "black_matte_paint", "optical": None, "milspec": None, "em": None},
    "battery-lead": {"studio": "metal_iron", "optical": None, "milspec": None, "em": "copper"},
    "lfp-sleeve": {"studio": "lfp_cell_sleeve", "optical": None, "milspec": None, "em": None},
    "ribbon-grey": {"studio": "ribbon_grey", "optical": None, "milspec": None, "em": None},
    **{f"print-{ink}": {"studio": "print_" + ink.replace("-", "_"), "optical": None, "milspec": None, "em": None}
       for ink in ("silkscreen", "pad-white", "pad-black", "laser", "pencil", "pad-yellow")},
    "lamp-lens-white-off": {"studio": "rack_lamp_white_off", "optical": None, "milspec": None, "em": None},
    "white-enamel": {"studio": "white_gloss_paint", "optical": None, "milspec": None,
                     "em": None},
    # wet-process glazed porcelain: distribution insulators, cutout bodies, bushings
    "porcelain-insulator": {"studio": "ceramic_porcelain", "optical": None, "milspec": None, "em": None},
    "vu-dial-card": {"studio": "vu_dial_gloss_white", "optical": None, "milspec": None,
                     "em": None},
    # The meter lamp's preview uses the existing emissive Studio material row;
    # its 2800 K RGB and level are supplied by the bake's material edit.
    "tungsten-filament": {"studio": "calibration_white", "optical": None,
                           "milspec": None, "em": None},
    "orange-acrylic": {"studio": "marble_cat_eye_amber", "optical": None,
                        "milspec": None, "em": None},
    "orange-dyed-glass": {"studio": "vu_pointer_orange_glass", "optical": None,
                            "milspec": None, "em": "glass"},
    # a connector's bright nickel plating, its gold-flashed contacts and its
    # PTFE dielectric (lab_instrument.detailed_bnc)
    "nickel-plate": {"studio": "metal_chrome", "optical": None, "milspec": None, "em": None},
    "gold-plate": {"studio": "metal_gold", "optical": None, "milspec": None, "em": None},
    "ptfe": {"studio": "white_plaster", "optical": None, "milspec": None, "em": None},
    # an earth terminal's green screw (lab_instrument.ground_block)
    "green-earth-screw": {"studio": "reference_green_matte", "optical": None, "milspec": None,
                          "em": None},
    # a patch cable's colour band on both its plugs (bench_cables.BAND_COLOURS)
    "pvc-grey-light": {"studio": "mains_cord_grey", "optical": None, "milspec": None, "em": None},
    "ivory-nylon": {"studio": "ivory_nylon", "optical": None, "milspec": None, "em": None},
    "display-screen": {"studio": "display_screen", "optical": None, "milspec": None, "em": "glass"},
    "kapton": {"studio": "kapton_flex", "optical": None, "milspec": None, "em": None},
    "olive-drab-anodise": {"studio": "olive_drab_anodise", "optical": None, "milspec": None, "em": "aluminium"},
    "pvc-green": {"studio": "earth_wire_green", "optical": None, "milspec": None, "em": None},
    "fibre-beige": {"studio": "fibre_beige", "optical": None, "milspec": None, "em": None},
    "fibre-aqua": {"studio": "fibre_aqua", "optical": None, "milspec": None, "em": None},
    "cable-band-black": {"studio": "cable_band_black", "optical": None, "milspec": None, "em": None},
    "cable-band-brown": {"studio": "cable_band_brown", "optical": None, "milspec": None, "em": None},
    "cable-band-red": {"studio": "cable_band_red", "optical": None, "milspec": None, "em": None},
    "cable-band-orange": {"studio": "cable_band_orange", "optical": None, "milspec": None, "em": None},
    "cable-band-yellow": {"studio": "cable_band_yellow", "optical": None, "milspec": None, "em": None},
    "cable-band-green": {"studio": "cable_band_green", "optical": None, "milspec": None, "em": None},
    "cable-band-blue": {"studio": "cable_band_blue", "optical": None, "milspec": None, "em": None},
    "cable-band-violet": {"studio": "cable_band_violet", "optical": None, "milspec": None, "em": None},
    "cable-band-grey": {"studio": "cable_band_grey", "optical": None, "milspec": None, "em": None},
    "cable-band-white": {"studio": "cable_band_white", "optical": None, "milspec": None, "em": None},
    # a patch cable's masking-tape cord label (bench_cables.cord_label)
    "masking-tape": {"studio": "masking_tape", "optical": None, "milspec": None, "em": None},
    # the connector parts bin (connector_bin): brass contacts, tinned wire,
    # a modular plug's clear body, nylon housings
    "brass": {"studio": "metal_brass", "optical": None, "milspec": None, "em": "copper"},
    "tinned-copper": {"studio": "metal_chrome", "optical": None, "milspec": None, "em": "copper"},
    "clear-polycarbonate": {"studio": "marble_clear_glass", "optical": None, "milspec": None, "em": None},
    # a monolight (flash_parts): its quartz flash tube and clear dome, its frosted modelling lamp
    "clear-quartz": {"studio": "marble_clear_glass", "optical": None, "milspec": None, "em": "glass"},
    "clear-glass": {"studio": "marble_clear_glass", "optical": None, "milspec": None, "em": "glass"},
    # a planned machine (planned_machine.py): clear blue, standing in for what is not built yet
    "planned-blue": {"studio": "planned_blue_glass", "optical": None, "milspec": None, "em": None},
    "frosted-glass": {"studio": "marble_milk_glass", "optical": None, "milspec": None, "em": "glass"},
    "natural-nylon": {"studio": "white_plaster", "optical": None, "milspec": None, "em": None},
    "black-nylon": {"studio": "black_matte_paint", "optical": None, "milspec": None, "em": None},
    # signal_ports.build_signal_jack's body until a jack part is chosen
    "elastomer": {"studio": "black_matte_paint", "optical": None, "milspec": None, "em": None},
    # Fictional soft-bodied game avatar. Its visual glass remains independent
    # of the synthetic material used for damage and circulation gameplay.
    "avatar-sim-tissue": {"studio": "marble_clear_glass", "optical": None, "milspec": None, "em": None},
    # the creature workshop's person: drawn with the finish its model gives it (avatar_body.finish)
    "avatar-hide": {"studio": "fibre_beige", "optical": None, "milspec": None, "em": None},
    "unresolved-polymer": {"studio": "black_gloss_paint", "optical": None, "milspec": None,
                           "em": None},
}


def entry(name: str) -> dict:
    if name not in BRIDGE:
        raise KeyError(f"material {name!r} is not declared in the Studio bridge; "
                       f"declared: {', '.join(sorted(BRIDGE))}")
    return BRIDGE[name]


def _studio_catalog():
    if str(MEOWDOKU) not in sys.path:
        sys.path.insert(0, str(MEOWDOKU))
    from material_catalog import MATERIAL_CATALOG
    return MATERIAL_CATALOG


def _optical_catalog():
    if str(SPECTRAL) not in sys.path:
        sys.path.insert(0, str(SPECTRAL))
    from camera_designer.optical_material import MATERIAL_CATALOG
    return MATERIAL_CATALOG


def studio_record(name: str) -> dict | None:
    key = entry(name)["studio"]
    return None if key is None else _studio_catalog()[key]


def optical_record(name: str):
    key = entry(name)["optical"]
    return None if key is None else _optical_catalog()[key]


def normal_reflectance(n: float, k: float, n_outside: float = 1.0) -> float:
    """Fresnel reflectance at normal incidence from a medium of index n_outside."""
    return ((n - n_outside) ** 2 + k * k) / ((n + n_outside) ** 2 + k * k)


def transport_row(name: str) -> dict:
    """The surface the Studio transport takes (`pbr_row` fields), plus `glass`:
    the glass-catalog key whose dispersion a volume document carries, or None."""
    e = entry(name)
    if e["optical"] is not None:
        rec = _optical_catalog()[e["optical"]]
        if rec.is_mirror:
            r = normal_reflectance(rec.n_d, rec.k)
            return dict(albedo=(r, r, r), rough=float(rec.roughness), metal=1.0, trans=0.0,
                        ior=float(rec.n_d), opacity=1.0, glass=None)
        if rec.is_opaque:
            a = float(rec.scatter_albedo)
            return dict(albedo=(a, a, a), rough=max(float(rec.roughness), 0.5), metal=0.0,
                        trans=0.0, ior=float(rec.n_d), opacity=1.0, glass=None)
        return dict(albedo=(1.0, 1.0, 1.0), rough=0.0, metal=0.0, trans=0.0,
                    ior=float(rec.n_d), opacity=0.0, glass=e["optical"])
    rec = studio_record(name)
    if rec is None:
        raise KeyError(f"material {name!r} has neither an optical nor a Studio record")
    return dict(albedo=tuple(float(v) for v in rec["albedo"]), rough=float(rec["roughness"]),
                metal=float(rec["metallic"]), trans=float(rec["transmission"]),
                ior=float(rec["ior"]), opacity=float(rec["opacity"]), glass=None)


def density_kg_m3(name: str) -> float | None:
    key = entry(name)["milspec"]
    if key is None:
        return None
    from milspec import MATERIAL_BY_KEY
    return float(MATERIAL_BY_KEY[key].density_kg_m3)

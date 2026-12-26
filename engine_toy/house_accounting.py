"""The accounting of everything in the house that is built or bought in, rather than made by a fabricator machine.

Every object of the house has a unit (manufacture.py): its make, model, version, lot, batch and serial. Where the
house's own fabricators make a thing, its definition declares it. What is left is of three kinds, declared here once:

* STRUCTURE and runs of service (shells, roofs, walls, floors, stairs, yards, pipe, wire, the data and fibre channels,
  the medium-voltage line): built by the house's building trades, make ``Studio-Build``, ``made_by`` the builders.
* BOUGHT-IN equipment (poles, transformers, panels, meters, fixtures, furniture, tools, fuel, cabinets, strips):
  make ``Studio-Supply`` (a placeholder until the owner names vendors), source purchased, the vendor's own lot and batch.
* CARDS and boards that sit on a rack's stack (the stack's backplane and every card on it) and the small boards the
  house's etcher and assembler make: make ``Studio``, ``made_by`` the assembler.

A product here is declared by CLASS NAME patterns (``manufacture.CLASS_MODEL``: each class is its own model). Classes
are the names ``object_address`` reads from the house's identities, so a new class of the same kind joins its group by
its name; a class that matches none is reported by the export (``units_undeclared``).
"""
import manufacture as m

BUILD = dict(make="Studio-Build", version="1", batch="build-1", made_by=m.FABRICATOR["builders"])
SUPPLY = dict(make=m.SUPPLIER, version="1", batch="0", source="purchased")
ASSEMBLED = dict(make="Studio", version="1", lot="pcb-blank-1", batch="0", made_by=m.FABRICATOR["assembler"])


def group(key, classes, base, **more):
    """One declaration for a group of classes, each class its own model."""
    return m.declare(key, model=m.CLASS_MODEL, classes=tuple(classes), **{**base, **more})


# ------------------------------------------------------------------------------------------------ built by the trades
group("build/structure", (
    "*-shell", "cutaway-shell", "*-roof", "gable-roof", "exterior-wall", "lab-retaining-wall", "projection-wall", "power-room-wall", "*-facade", "house-foundation",
    "house-site", "*-yard", "utility-court", "garden", "*-floor", "floor", "ceiling", "*-ceiling", "*-trench",
    "straight-flight", "stair-and-landing", "house-stair-bay", "*-partition", "*-gallery", "studio-arch",
    "studio-services", "rack_services_*", "utility-service-chase", "utility-vent-roof", "generator-extract",
    "ridge-tray", "office-west-return", "dyno-service-bay", "egg-crate", "power-room-conduit", "vestibule-decoration",
    "barn", "woodshop", "garden-shed", "master-bath", "equipment-portal-head"), BUILD, lot="site-stock-1")
group("build/service-runs", (
    "*-data", "*-audio", "city-coax", "coax-demarc", "house-network", "network-patch", "bath_feed", "bath_waste",
    "irrigation-header", "roof-gutter", "water-service", "barn-supply", "woodshop-supply", "studio-lighting-section"),
    BUILD, lot="pipe-and-wire-stock-1")
group("build/channels", (
    "ai_*", "blueprint_strand", "camera_*", "emissive_importance", "equipment_drop", "geometry_*", "house_fiber",
    "phong_*", "resident_*", "shadow_*", "trunk_*", "walk_override", "woodshop_drop", "compute_links", "timing_links"),
    BUILD, lot="fibre-stock-1")
group("build/mv-line", (
    "span-*", "*-span", "house-lateral", "house-primary", "chip-lab-primary", "plant-primary", "chip-lab-vault",
    "plant-lv-stub", "estate-mv-backbone"), BUILD, lot="mv-line-stock-1")

# ------------------------------------------------------------------------------------------------ bought in
group("supply/utility", (
    "pole-*", "city-pole", "*-padmount", "barn-can", "woodshop-can", "recloser", "service-switch", "primary-metering",
    "transformer-*", "barn-panel", "clinical-panel", "house-branch-panel", "studio-panel", "woodshop-panel", "branch-transfer", "transfer", "service-disconnect", "utility-junction",
    "meter-bracket", "fuel-cabinet", "outdoor-fuel-can", "pv-controller", "pv-combiner", "roof-solar",
    "roof-weather-station", "house-power-service", "battery-*", "battery-bank", "diesel", "gasoline",
    "ultra-low-sulfur-diesel", "pump-gasoline-87", "fill-box", "fuel-control-unit", "lan", "relay", "shelf", "rack",
    "ups", "isolated-lab-power", "divider-dimmer-*"), SUPPLY, lot="utility-vendor-1")
group("supply/fittings", (
    "ceiling-disc", "shop-*", "technical-pendant", "wall-clock", "laundry-sink", "bathroom-fittings",
    "sectional-garage-door", "draw-curtain", "bulletin-board", "house-safe", "utility-bench", "garden-shovel",
    "soil-wheelbarrow", "garden-junction-case", "irrigation-meter", "field-meter", "placement-tool", "room-tool",
    "sprinkler-programmer", "garage-dyno", "construction_stock", "starter-garage", "speaker-cabinet",
    "speaker-shelf", "lamp-table", "leg-lamp-feed", "product-stage", "patch-stand", "optics-patch", "positive",
    "negative", "light_table", "bracket", "head", "modifier", "fill_head", "fill_modifier", "nm-terminations",
    "bnc-patch-panel", "power-strip", "aux-strip-*", "ceiling-projector", "cat-plant", "meter", "electrostatic_tube",
    "angle-bracket", "geared-head", "panoramic-mount", "wedge-plate",
   ), SUPPLY, lot="fittings-vendor-1")
group("supply/rack-cabinet", ("rack-cabinet",), SUPPLY, lot="cabinet-vendor-1")

# ------------------------------------------------------------------------------------------------ made on the rack
# the stack's backplane and every card on it: one object (the stack) holds each card's class
m.declare("made/stack-card", make="Studio", model=m.CLASS_MODEL, version="1", lot="pcb-blank-1", batch="0",
          classes=("*",), objects=("stack",), made_by=m.FABRICATOR["assembler"])
group("made/boards", ("*-8228", "joystick-reader", "antenna-driver", "linear-amp", "light-controls",
                      "printer_wifi_peer", "scope_amplifier", "hv_supply", "matrix-cell", "linear_amp",
                      "antenna_driver", "joystick_reader"), ASSEMBLED)
group("made/printed", ("fume_fan_controller_knob", "terminal-mounts"), dict(
    make="Studio", version="1", lot="filament-spool-1", batch="0", made_by=m.FABRICATOR["printer"]))
group("made/sheet", ("fabricator-output",), dict(
    make="Studio", version="1", lot="aluminium-sheet-1", batch="0", made_by=m.FABRICATOR["cutter"]))

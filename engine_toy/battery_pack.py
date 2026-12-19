"""Rack battery expansion packs for the UPSes (ups_parts): more of the same
cells the UPS carries inside, in their own chassis, on the UPS's EXT
BATTERY port.

  pack-48-vrla  2U, 48 V: eight 12 V 9 Ah AGM blocks lying in two strings
                of four (18 Ah), for the 1500 VA's 48 V bus.
  pack-96-vrla  3U, 96 V: sixteen blocks standing in two strings of eight
                (18 Ah), for the 3000 VA's 96 V bus.
  pack-51-lfp   1U, 51.2 V: 48 LiFePO4 32700 cells, 16 in series three
                wide (18 Ah), a BMS board along its back. For the 1 kVA LFP
                UPS: only on a lithium bus (on a lead-acid one it would
                charge the lead-acid pack, sitting 2 V higher).

Each has no mains at all: its back carries two SB50 housings (one to the
UPS, one to chain the next pack: the two are in parallel inside), a DC
breaker between them and the string, the ground terminal block. Its front:
the pack's name and, by chemistry, its lamps: OK and REPLACE on a VRLA
pack; on an LFP pack the BMS's four charge LEDs and its FAULT lamp.

Each carries its battery as battery_cells names it, so the cells run in
the batched cell law (battery_harness.ExternalPacks).
"""
from __future__ import annotations

import battery_cells
import connector_bin as cbin
import cooling_parts as cool
import led_parts
import print_labels
import synth_rack_parts as srp
import ups_parts

PACKS = {
    "pack-48-vrla": dict(units=2, depth=0.50, chemistry="agm", bus_v=48.0, breaker=50,       # the SB50's 50 A
                         pack=dict(kind="blocks", count=8, across=2, rows=4, standing=False),
                         battery=("agm-9ah", 24, 2), for_ups="ups-1500-vrla"),
    "pack-96-vrla": dict(units=3, depth=0.70, chemistry="agm", bus_v=96.0, breaker=40,
                         pack=dict(kind="blocks", count=16, across=4, rows=4, standing=True),
                         battery=("agm-9ah", 48, 2), for_ups="ups-3000-vrla"),
    "pack-51-lfp": dict(units=1, depth=0.55, chemistry="lifepo4", bus_v=51.2, breaker=50,
                        pack=dict(kind="cells", series=16, parallel=3, across=12, rows=4),
                        battery=("lfp-32700", 16, 3), for_ups="ups-1000-lfp"),
}
for _name, _spec in PACKS.items():                 # each pack's battery in the cell law's terms
    _cell, _series, _parallel = _spec["battery"]
    battery_cells.BATTERIES.setdefault(_name, battery_cells.Battery(_name, _cell, _series, _parallel))


def battery_pack(model="pack-48-vrla", *, charge=0.97):
    """A rack battery pack of `PACKS[model]`; `charge` (0..1) what its lamps show."""
    spec = PACKS[model]
    bat = battery_cells.BATTERIES[model]
    ident = model
    units, depth = spec["units"], spec["depth"]
    wh = bat.nominal_v * bat.capacity_ah
    m, (cx, cy), face = srp.rack_chassis(
        ident, f"Battery pack {bat.nominal_v:.0f} V ({spec['chemistry']})",
        f"A {units}U external battery pack: {bat.nominal_v:.1f} V {bat.capacity_ah:.0f} Ah ({wh:.0f} Wh) "
        f"{spec['chemistry']}, for the {spec['for_ups']}'s EXT BATTERY port; two SB50s to chain packs, "
        "a DC breaker; no mains.", units=units, depth=0.5 * depth, rated_w=1.0, cooling="passive", full=True)
    # no mains: the chassis's inlet, rocker and supply go
    gone = {p.identity for p in m.parts if p.part_role in ("power-inlet", "power-supply")
            or p.identity.endswith((".power_bezel", ".power_switch"))}
    inlet_at = next(p.position for p in m.parts if p.part_role == "power-inlet")
    m.parts = [p for p in m.parts if p.identity not in gone]
    m.lines = [ln for ln in m.lines if not any(g in str(vars(ln)) for g in gone)]
    room = cool.interior(m)
    batt, (bx0, bx1, bz0, bz1), _top = ups_parts._batteries(ident, spec, room, -room["x"] + 0.004,
                                                            room["z_front"] - 0.004)
    m.parts += batt
    m.attributes = {**(getattr(m, "attributes", None) or {}),
                    "battery_pack": {"model": model, "battery": model, "nominal_v": bat.nominal_v,
                                     "capacity_ah": bat.capacity_ah, "wh": wh, "chemistry": spec["chemistry"],
                                     "for_ups": spec["for_ups"]}}
    m.parts[0].attributes["battery_pack"] = dict(m.attributes["battery_pack"])
    # ---- the front: its name, its lamps
    hy = 0.5 * units * 0.04445 - 0.010
    m.parts.append(print_labels.decal(f"{ident}.name", f"BATTERY PACK {spec['bus_v']:g}V {bat.capacity_ah:.0f}AH",
                                      (cx - 0.12, cy + min(hy, 0.012), face + 0.0002), (1.0, 0.0, 0.0),
                                      (0.0, 0.0, 1.0), 0.0045, ink="pad-white"))
    x = cx + 0.08
    if spec["chemistry"] == "agm":
        lamps = [("ok", "green", "OK", charge > 0.2), ("replace", "red", "REPLACE", False)]
    else:
        lamps = [(f"soc_{k}", "green", f"{25 * (k + 1)}%", charge >= 0.25 * k + 0.125) for k in range(4)]
        lamps.append(("fault", "red", "FAULT", False))
    for k, (name, colour, text, lit) in enumerate(lamps):
        part = led_parts.led(ident, name, x + k * 0.018, cy, face, colour,
                             {"column": f"{name}", "lit": bool(lit)}, label=text)
        m.parts += part if isinstance(part, list) else [part]
    # ---- the back: the breaker and the two SB50s, from the end the inlet was at
    back = -0.5 * depth
    y = room["y0"] + 0.5 * (room["y1"] - room["y0"])
    x = inlet_at[0]
    m.parts += cbin.magnetic_breaker(f"{ident}.dc_breaker", (x, y, back), (0.0, 0.0, -1.0),
                                     rating_a=spec["breaker"])
    m.parts[-1].attributes.setdefault("control_label", "DC BREAKER")
    for k, label in enumerate(("TO UPS", "CHAIN")):
        at = (x - 0.050 - k * 0.034, y, back)
        parts = cbin.anderson_sb50(f"{ident}.sb50_{k}", at, (0.0, 0.0, 1.0), colour="grey", cable=False)
        parts[0].attributes.update({"control_label": label, "dc_bus_v": spec["bus_v"],
                                    "battery_port": {"index": k, "pack": model}})
        m.parts += parts
    return m


BATTERY_PACK_PARTS = {name: (lambda name=name: battery_pack(name)) for name in PACKS}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("battery-pack", ("ups-1000-lfp", "ups-1500-vrla", "pack-51-lfp"),
                              make=manufacture.SUPPLIER, version="1", lot="vendor-stock-1", batch="vendor-run-1",
                              made_by="", source="purchased")

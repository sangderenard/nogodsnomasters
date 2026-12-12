# Plan: cable factory, exposed conduit, and a rack on battery and generator

The goal is one system shown end to end: a rack of instruments running from
a battery bank that a generator recharges, its power reaching the rack through
building wiring in exposed metal conduit. Every power law compiles ("lowers")
the way the rack strip's law already does, on the "power" canvas.

## What machine sim has today (survey, 2026-12)

- **Building wiring as data, with physics:** `electrical_distribution.py`
  has `ElectricalService` (dc, single, split and three phase),
  `BuildingCable` with NEC 310.16 ampacity (in conduit or not),
  `CircuitBreaker` (80 % continuous), `OutletBox` and `DistributionPanel`.
- **Built hardware:** `electrical_hardware.py` has `build_breaker_panel`,
  `build_duplex`, `build_cord` and `build_connector`, all as box previews.
  `hardware_catalogue.py` holds the construction records (NEMA 5-20, IEC
  60309, MIL Class L, NM-B, flexible cords).
- **Conduit:** only as graph lines (`MachineLine` with constraint
  `electrical-conduit`, material `steel-pipe`) in
  `station_powerplant.PowerplantBasic.machine()`, the desert turret
  station's generator → converter → switchboard → outlets chain. Nothing is
  drawn. `joints.py` registers the conduit joint, welded and routed.
- **Batteries and generators:** plain Python models only (`dc_power`,
  `battery_bank`, `electrical_network`, `station_powerplant.PowerplantRuntime`).
  There is no inverter or UPS model. The engine cycle sim does not lower
  yet (`HANDOFF_ENGINE_LOWERING_2026-09-16.md`: opaque state effects).
- **Laws that lower:** `circuit_law.nodal_law` and `complex_nodal_law` give
  one linear solve per law; `power_strip_law` and `mains_inlet_law` are the
  templates. The path is `bench_laws` → `bench_package` →
  `machine_origin.write_origin`, plus `native_package.pieces_from_equations`
  for native pieces.
- **Routing:** `fluid_routing.orthogonal_route` (A*, 90° elbows) and
  `duct_routing.lay_routed_pipe` for rigid runs, and
  `light_table_cabling.relaxed_cable_route` for slack cords.

## 1. Cable factory

One class that makes any cable from a declaration, so that patch cables,
mains cords, speaker wire, earth straps and anything later all come from one
place.

- **The declaration:** a stock (coax, zip cord, SJT 14/3, …), a length,
  ends A and B (a `connectors.ConnectorSpec`, or a bare-wire end: loop, hook,
  ferrule, ring lug), and an ordered list of **inline components** placed
  along it.
- **Inline components**, each a class with its drawing, its two ports and,
  where it has one, a law:
  - **union:** a barrel or coupler. No law, but it adds a contact
    resistance.
  - **adapter:** BNC↔RCA and the like. No law; it changes the family of
    the end.
  - **pad:** −N dB. A divider law at the line impedance.
  - **choke:** a clip-on ferrite. A common-mode impedance against
    frequency, read by the earth and hum work.
  - **Y split:** one node to two tails.
  - **chip:** an inline module (a DI box, a buffer, an isolation
    transformer) with its own law and supply.
- **Every inline component adds a node.** Its law sits between the two
  segments' columns, so a pad on a lab-to-receiver run really attenuates on
  the signal canvas.
- **Output:** the parts (ends, segments, inline bodies, relief, band,
  labels), the cable's line with its `connects`, and the laws the inline
  parts add. Baked and quick routes as today (`cable_bake`).
- **Migration:** `bench_cables.bnc_cable`, `speaker_wire`,
  `rack_power.power_cords` and `rack_ground._earth_lead` become thin calls
  into the factory. Their tests stay as they are.
- **Demo:** a tray of manufactured cables (an extension, a Y lead, a padded
  adapter run, a choked mains cord), each pictured with its node graph.

## 2. Exposed conduit and boxes (EMT)

Parts drawn in the style of the connector bin (full and simple versions),
using real trade sizes:

- **The tubing:** EMT ½", ¾", 1" (OD, wall, 10 ft sticks), factory 90°
  elbows and field bends at the bender's centreline radius, offsets and
  saddles.
- **Fittings:**
  - set-screw and compression couplings and connectors;
  - one- and two-hole straps;
  - unistrut with conduit clamps.
- **Boxes and covers:**
  - 4" square and 4-11/16" junction boxes with knockouts and blank covers;
  - handy boxes;
  - 1900 boxes with industrial raised covers, a duplex or a GFCI;
  - an LB conduit body.
- **Routing:** runs placed by the orthogonal router, then laid as sticks,
  couplings and bends, with straps every 10 ft and within 3 ft of each box
  (NEC 358.30). The conductors in the run come from the cable factory: THHN
  colours, and the fill checked against NEC chapter 9.
- **Fitting it to the outpost:** `station_powerplant`'s conduit lines
  become drawn runs between its switchboard and outlets, with outlet boxes
  holding `connector_bin.nema_receptacle` (5-20R). The rack's strip plugs
  into one of them.

## 3. The power chain as laws that lower

Each one is a `stage_laws()` module on `CANVAS = "power"`, checked against
a direct solve, as `power_strip_law` is checked against
`rack_power.solve_rack_power`.

- **Battery bank:** an open-circuit voltage against state of charge, with
  internal resistance and a charge integrator (state carried a frame, like
  the inlet's delayed volts). Parameters come from `battery_bank`.
- **Charger:** a current-limited supply into the bank, CC then CV.
- **Inverter:** DC bus → 120 V AC. Efficiency and a current limit, with a
  low-battery cutoff.
- **Generator:** a PMG or alternator at a set speed, its EMF behind a
  synchronous impedance, and a governor that settles under load. A simple
  first-order speed state, not the engine cycle.
- **Transfer switch:** generator or inverter to the panel, with a dwell
  time.
- **Panel and branch:** a `DistributionPanel` as a nodal law, with breakers
  reporting load and trip as a thermal integrator.
- **The rack strip** plugs into the branch's receptacle. Its law's `wall_v`
  and `wall_ohm` come from the branch instead of a constant.
- **Demo:**
  - the rack runs on the inverter while the bank discharges;
  - the generator starts and the charger recovers the bank;
  - the transfer switch hands the load over.

  Every column is plotted from the compiled package, and the rack's
  instruments show their supply sagging and recovering.
- **Lowering check:** build the package with all of these laws, compile
  through the operator's Turing path and compare against the Python
  reference solves step by step.

## Order of work

1. Cable factory core and its inline components; migrate the patch cables.
2. EMT parts and the conduit router; outlet boxes; the outpost fitted.
3. Battery, inverter, charger and generator laws with their reference
   checks; the panel; the strip fed from the branch.
4. The end-to-end demo and its photographs.

## Already done toward this

- **Mains connectors:** IEC C13 and C14 cord ends on every rack cord;
  NEMA 5-15 and 5-20, IEC 60309 and MIL Class L drawn and linked to
  `hardware_catalogue`.
- **The rack strip:** its 15 A breaker load is in its law, and
  `rack_power.power_budget` gives the rack's draw (300 W, 2.5 A today).
- **Catalogue parts:** a BNC-RCA adapter, a 20 dB pad and a ferrite clamp,
  drawn but with no laws yet.

## Status (2026-12-12, cloud)

| Item | State |
|---|---|
| Cable factory core | done: `cable_factory.build` from a `CableSpec`; ends post clamp, ring lug, SB50, RJ45, DE-9, DA-15, DIN-5, DB-25, BNC, breakout boot, Dupont, ferrule |
| Inline components | done: MIDI fuse, BNC barrel, 20 dB pad (50-ohm T arms), ferrite; each adds a node and its element; placed by length along the run; `cable-tray` demo |
| Y split, inline chip | not started |
| Migrating `bnc_cable`, `speaker_wire`, `power_cords`, `_earth_lead` | not started: they bake through `cable_bake` and carry tests; left for whoever owns those paths |
| EMT parts | done: `conduit_parts` tubes, bends, couplings, connectors, straps (NEC 358.30), 4" boxes, `conduit_run`, NEC chapter 9 fill checked per run |
| Outpost fitted | not done: `station_powerplant`'s conduit is graph lines with tests of their own; proposal: draw each `electrical-conduit` line as a `conduit_run` between the station's switchboard and outlets |
| Power chain law | done: `power_chain_law` (transfer with dwell; supply: panel volts, load, bank current, lamps), checked at three operating points |
| Battery bank, cells | done: `battery_cells.cell_row` (a row request, not compiled) |
| Panel and branch breakers, strip fed from the branch | not started |
| Power room | done: `power_room_parts` (transfer switch, inverter/charger, generator, the wall with EMT, bank and outlet) |
| Generator start | open: the generator's ON/OFF is read by the switch's law; a real ATS starts it over a two-wire start cable, which needs a cross-machine control binding |
| End-to-end run and plots from the compiled package | waiting for a compile |

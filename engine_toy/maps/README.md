# Blank map and coop

The map is an authored scene and a saved Nodus canvas. [The flat-plane scene](flat-plane.sdl.txt) declares a single support surface at Y = 0 and the existing Walk / Collide board. The `surface` record gives one corner and two adjacent corners. Pose zero is the identity placement. Use it for geometry with no specified placement. The `camera` record sets an eye of `(-5, 1.64, 7)` metres, aimed at `(0, 0.8, 0)`, and a 58° field of view. Walk / Collide applies its usual setback along the viewing axis. The standing player starts at `(-6.7, 1.65, 9.38)` metres.

The package adds the existing Turing world-physics law. Its gravity is 9.81 m/s² downwards. The board receives orders on `walk_order` and publishes on its normal receipt and state ports. Its graph lives under `Service cabinet`. The cabinet's closed exterior has a static collision box at its authored position. The template starts without occupants.

## From modules to a map

| What to author | Existing source | What the map supplies |
| --- | --- | --- |
| A machine or a machine made from smaller objects | [Machine graph](../machines.py), [assembly](../house_parts.py), and [board wiring](../pcb.py). Give parts and ports identities and declare the machine's own rows and connections. | A placement and any cables to other machines. A saved machine canvas can be mounted with `map_mount_canvas "label" "file.canvas"`. |
| An object that is a machine | [The coop](../chicken_coop.py) is a placed assembly of a shell, learning carrier and hens. [Its flock controller](../chicken_flock.py) owns the dynamic state and sends hen poses on its output. | The object's placement. Where an object has both geometry and a canvas, the geometry stays in its machine asset and the canvas is mounted under its declared name. |
| A basic building feature | [Room parts](../room_parts.py) and [building parts](../building_parts.py) author actual parts, materials and dimensions. | Coordinates of instances and the supporting surfaces or collision volumes the walker needs. Pose zero is available for geometry fixed in the map. |
| An outdoor feature | [The garden modules](../house_garden.py) author paths, beds and other outdoor geometry as separate assemblies. | Each assembly's position and its walkable surfaces. The template's one flat support already works with an empty outdoor object list. |

`map_mount_canvas` loads the existing coop save as a child canvas. Its controller, carrier, and `hen_poses` boundary keep their existing definitions. The mount sets the flock's origin to the floor of the imported coop. The original pose stream goes to Walk / Collide and drives the four hen mesh placements in the native renderer.

## Service cabinet

[The cabinet module](../map_service_cabinet.py) uses six opaque panels for the visible exterior and the stock 20U rack assembly for the equipment. The existing LiFePO4 UPS, twelve matching expansion packs, strip, and harness retain their own part identities. The combined battery nameplate capacity is 11.88 kWh. The equipment graph is exportable for authoring. The flat map currently runs the Walk / Collide board and its gravity law. The UPS assembly is an authored equipment model and does not yet supply live boards in this save.

For a fixed-setting board, keep the machine's PCB, law, and signal ports. A Fabricator revision can seat the fixed values in the corresponding chip settings and omit the panel-control connectors and the associated holes and knobs. Preserve fixed values in the revision record so a fabricated replacement reproduces the configuration. See [PCB chip settings](../pcb.py) and [the existing PCB-to-board layout path](../board_from_pcb.py).

## True Blank text player

The text lay takes the single support plane from `flat-plane.sdl.txt`. The cabinet fits the Player controller with its memory board and the Map server with its inventory board, Walk / Collide and the installed Pather card. The Player board supplies both eight-bit seat banks. Its Blank setting offers four public places and reserves four for accounts. The Safe uses the Blank purchase ledger. A Room editor and a Placement tool rest on the cabinet top.

With the native builder and the two existing compiled products installed, the base lay is reproducible from the workspace root.

```powershell
& srv/python/python.exe -B engine_toy/blank_map.py F:/scratch/true-blank/seat-check/text-map --text-only --map-product studio-game/actor-house/game/map-machine/product --physics-scene studio-game/actor-house/assembler-development/fabrication-template/blank-map.sdl.txt
```

The export writes `service-cabinet.machine.json`, `true-blank.sdl.txt`, the MapState package and `true-blank.canvas` with its modules. The single place has no crossings. The builder checks its spawn against the one traversal node and checks the edge count against the traversal canvas. No video head, renderer, data dish or VCR is declared. The assembly uses the uncabled rack option, so the installed UPS does not supply the running boards. The native Player boundaries still need their narrator and Safe connections on the final play canvas. The base lay does not start a host.

### Player Safe

The server holds the ledger. The seated narrator forwards the original order and the Safe checks that order against the admitted player and pending turn. The server supplies the mill price, geography, dates and saved entries. The compiled `player_safe` Nodus CPU law handles balances, duplicate receipts, tariffs, taxes, interest and spending approval. The gateway loads its DLL on startup and refuses a missing or mismatched product. From the workspace root, build it with the project's Turing environment.

```powershell
$env:PYTHONPATH = "$PWD/engine_toy;$PWD/turing"
python -B engine_toy/safe_chip.py studio-game/artifacts/true-blank/safe
```

Use `accounts` to list terms, `choose savings` to change plans and `balance` to read posted interest and available cash. The first visit assigns a random occupational credit union with basic member terms. All plans keep the same balance. Interest posts for elapsed UTC days using APR divided by 365. Simple interest excludes earnings since the last plan change. Daily compounding includes previously posted cents. Fractions carry forward. Switching settles the old terms before adopting the new terms.

Use `stock`, `quote 1 a36-sheet-16ga` and `buy 1 a36-sheet-16ga`. The editable [game schedules](true-blank-economy.json) use fictional locations and rates in basis points. The destination selects the tax code. The origin territory, destination territory and stock class select the tariff. The code specifies whether duty is taxable. Duty and tax round separately to the nearest cent, with half cents rounded up. Receipts retain their original amounts and the mill heat retains its source. Changes to the schedules take effect when the gateway next loads them. Existing accounts retain their accepted terms until the player chooses again.

## Build and open

From the workspace root, build the existing `nodus_house_build` target and run:

```powershell
python -B engine_toy/blank_map.py studio-game/artifacts/blank-map/play --coop-canvas studio-game/artifacts/chicken-coop/coop-only.canvas
```

[The packager](../blank_map.py) compiles the existing world law and produces the Studio Phong assets from the placed map parts. The two host saves are `blank-map.canvas` and `coop-map.canvas`, with corresponding `.head.canvas` device peers. Omitting `--coop-canvas` produces the base map alone. `--studio-cabinet` also exports the full equipment graph and an exterior-only Scene ZIP for importing into Marble Studio.

Open the saved map directly with the native Nodus host. Keep its `.canvas.modules` sidecar and the referenced row and physics libraries with it. Opening the save starts that graph. The authored scene and its module files are the inputs for a new save when the map changes.

## Play by instance name

```powershell
./studio-game/Play.ps1 --instance "blank map"
./studio-game/Play.ps1 --instance "chicken coop"
```

Play selects a running host by file title in `studio-game/instances`. Its receipt fields are `host_exe`, `host_canvas`, `host_pid`, `host_started`, `peer_exe`, and `peer_canvas`. Paths can be relative to `studio-game`. Play checks the process and start time before attaching. The map boundaries are declared in [the Play scene](flat-plane.play.sdl.txt). The compiler assigns separate loopback ports to the two host and device pairs. Keep each `.head.canvas` with its world.

The device sends keys, mouse motion, and window size. Game I/O sends movement to Walk / Collide. The Player Camera reads that walker, the Phong raster worker renders the placed geometry, and the device receives the video through the native transport. The map runs on its host clock. Use WASD to walk, the mouse to look, and Space to jump. Tool access and item creation still need the existing inventory and object-placement boards.

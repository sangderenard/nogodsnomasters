"""The photo studio's control cabinet: the gear that runs the lights, racked
behind a smoked glass door where the stage programmer's desk stood.

Top down: the rack sync distributor (eight outputs, the camera's PC cord
in at the front, the outputs wired from the back to the studio's sync
runs, each relayed by radio on its own channel) and the four-channel
dimmer pack for the tungsten hot lights (fed from its own 50 A feed, an
outlet per channel on its back), steel blanks under them, and a UPS on the
floor of the rack: the rack's strip plugs into its battery-backed outlets
(the sync distributor rides through an outage), an added strip on the rear
left rail into its pass-through outlet, and the UPS's own cord goes to the
wall. Each light is
dialled at the light; the cabinet holds what fans the trigger out and
what dims the tungsten.
"""
from dataclasses import asdict

import crt_bench
import flash_parts
import hot_light_parts
import pcb_studio
import ups_parts

UNITS = 12


def photo_cabinet(*, door_open_deg=0.0, cabled=True, levels=(0.85, 0.6, 0.3, 1.0), ups="ups-1500-vrla",
                  display="blue", batteries=0, packs=(), remote_wall=False):
    """The cabinet, its door open `door_open_deg` degrees; `ups` the UPS
    model at its bottom (ups_parts.MODELS), or None. `batteries`: a string
    of that many car batteries on a tray beside it, wired in series to the
    UPS's EXT BATTERY port by a home-made harness (battery_harness): 4 for
    the 1500's 48 V bus. `packs`: rack expansion packs (battery_pack.PACKS
    names) hung under the UPS, chained to its port by SB50 cables."""
    extras = None
    import battery_harness
    if batteries or packs:
        extras = lambda doc: [*(battery_harness.bank_and_harness(doc, count=batteries,
                                                                 port=battery_harness.last_open_port(doc))
                                if batteries else []),
                              *(battery_harness.pack_cables(doc, len(packs)) if packs else [])]
    floor = []
    if packs:
        import battery_pack
        floor += [[(f"pack_{k}", battery_pack.battery_pack(name))] for k, name in enumerate(packs)]
    if ups:
        floor.append([("ups", ups_parts.ups(ups, colour=display))])
    sync = flash_parts.sync_distributor(
        outputs=8, rack=True, channels=[1, 2, 3, 4, 5, 6, 7, 8],
        delays_ms=[0, 0, 0, 5, 10, 20, 40, 0], flashes=[1, 1, 1, 1, 2, 2, 3, 1])
    board = next(part for part in sync.parts if part.identity == f"{sync.identity}.board")
    board.attributes["pcb_machine"] = asdict(pcb_studio.distributor_board(sync, sync.identity))
    rows = [[("dimmer", hot_light_parts.dimmer_pack(levels=list(levels), modes=[1, 1, 1, 2]))],
            [("sync", sync)]]
    return crt_bench.racked_bench(
        "photo-cabinet", "Photo control cabinet",
        "The studio's control rack behind a smoked glass door: the rack sync distributor and the "
        "four-channel dimmer pack for the hot lights, a UPS at the bottom: the rack's strip on its "
        "battery-backed outlets, an added strip on its pass-through outlet for what needs no battery.",
        UNITS, rows, [], cabled=cabled, cabinet=door_open_deg,
        floor_rows=floor,
        aux_strips=("ups-bypass",) if ups else (), extras=extras, remote_wall=remote_wall)


PHOTO_CABINET_PARTS = {
    "sync-distributor-rack": lambda: flash_parts.sync_distributor(outputs=8, rack=True),
    "photo-cabinet": lambda: photo_cabinet(door_open_deg=0.0),
    "photo-cabinet/open": lambda: photo_cabinet(door_open_deg=100.0),
    "photo-cabinet/48v-string": lambda: photo_cabinet(door_open_deg=100.0, batteries=4),
    "photo-cabinet/two-packs": lambda: photo_cabinet(door_open_deg=100.0, packs=("pack-48-vrla", "pack-48-vrla")),
    "photo-cabinet/packs-and-string": lambda: photo_cabinet(door_open_deg=100.0, packs=("pack-48-vrla", "pack-48-vrla"),
                                                            batteries=4),
    "photo-cabinet/lithium": lambda: photo_cabinet(door_open_deg=100.0, ups="ups-1000-lfp", packs=("pack-51-lfp",)),
}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("photo-cabinet", PHOTO_CABINET_PARTS, make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                               made_by=manufacture.FABRICATOR["assembler"])

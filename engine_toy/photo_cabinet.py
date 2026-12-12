"""The photo studio's control cabinet: the gear that runs the lights, racked
behind a smoked glass door where the stage programmer's desk stood.

Top down: the rack sync distributor (eight outputs, the camera's PC cord
in at the front, the outputs wired from the back to the studio's sync
runs, each relayed by radio on its own channel) and the four-channel
dimmer pack for the tungsten hot lights (fed from its own 50 A feed, an
outlet per channel on its back), steel blanks under them. Each light is
dialled at the light; the cabinet holds what fans the trigger out and
what dims the tungsten.
"""
import crt_bench
import flash_parts
import hot_light_parts

UNITS = 12


def photo_cabinet(*, door_open_deg=0.0, cabled=True, levels=(0.85, 0.6, 0.3, 1.0)):
    """The cabinet, its door open `door_open_deg` degrees."""
    rows = [[("dimmer", hot_light_parts.dimmer_pack(levels=list(levels), modes=[1, 1, 1, 2]))],
            [("sync", flash_parts.sync_distributor(
                outputs=8, rack=True, channels=[1, 2, 3, 4, 5, 6, 7, 8],
                delays_ms=[0, 0, 0, 5, 10, 20, 40, 0], flashes=[1, 1, 1, 1, 2, 2, 3, 1]))]]
    return crt_bench.racked_bench(
        "photo-cabinet", "Photo control cabinet",
        "The studio's control rack behind a smoked glass door: the rack sync distributor and the "
        "four-channel dimmer pack for the hot lights, blanks under them.",
        UNITS, rows, [], cabled=cabled, cabinet=door_open_deg)


PHOTO_CABINET_PARTS = {
    "sync-distributor-rack": lambda: flash_parts.sync_distributor(outputs=8, rack=True),
    "photo-cabinet": lambda: photo_cabinet(door_open_deg=0.0),
    "photo-cabinet/open": lambda: photo_cabinet(door_open_deg=100.0),
}

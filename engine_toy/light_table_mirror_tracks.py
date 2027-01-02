"""Low-power teaching layout assembled from existing Dark Table hardware."""
from pathlib import Path
import math

import light_table_layout as table

NAME = "mirror-track-combiner"
MIRROR = "kinematic-mirror-mount"
PLATE = "plate-beamsplitter"
RAIL = "table-rail"
CARRIER = "table-rail-carrier"
FINE = "xyz-translation-stage"


def scene():
    s = table.new_scene(NAME,board_m=(1.25,1.00))
    face = table._port(MIRROR,"beam-front")
    offset = face.position[2]/math.sqrt(2)
    pitch = table.obp.lab_kit("breadboard_pitch_m6")
    for arm,col,return_col in (("a",-15,-13),("b",-2,0),("c",11,13)):
        s = table.place(s,RAIL,f"track_{arm}",hole=(col,-4))
        s = table.place(s,CARRIER,f"carriage_{arm}",on=f"track_{arm}")
        s = table.place(s,FINE,f"travel_{arm}",on=f"carriage_{arm}")
        s = table.place(s,RAIL+"/225mm",f"crossrail_{arm}",on=f"travel_{arm}",yaw_deg=90)
        for k,heading,position in (
            ("in",45.,-.055),
            ("return",-45.,pitch*(return_col-col)+offset*(2 if arm=="a" else 1)),
        ):
            carrier = f"mirror_{arm}_{k}_carrier"
            s = table.place(s,CARRIER+"/225mm",carrier,on=f"crossrail_{arm}")
            s = table.set_joint(s,carrier,"slide",position)
            s = table.place(s,MIRROR,f"mirror_{arm}_{k}",on=carrier,
                            yaw_deg=heading-90.,post=True)

    s = table.place(s,MIRROR,"output_fold",hole=(-13,12),yaw_deg=135.,post=True)
    for arm,col in (("b",0),("c",13)):
        stage = f"pickoff_{arm}_stage"
        s = table.place(s,FINE,stage,hole=(col,12))
        s = table.set_joint(s,stage,"translate_z",-offset)
        s = table.place(s,PLATE,f"pickoff_{arm}",on=stage,yaw_deg=90.,post=True)
    return s


def save(folder):
    path = Path(folder)/"tables"/f"{NAME}.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        table.save(scene(),path)
    return path

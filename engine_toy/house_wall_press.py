"""Wall press controls for the Studio property and its authoring worker."""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import mkdtemp

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT","1")

from building_parts import DWELLING_X, GRADE, dwelling_footprint
from house_config import HousePlan, MOVABLE_WALLS, SHARED_WALLS
from house_parts import HOUSE_BACK, HOUSE_FRONT
from house_terrain import surface_heave


@dataclass(frozen=True)
class Wall:
    room: str
    face: str
    cover: str
    label: str

    @property
    def key(self):
        return f"{self.room}/{self.face}"

    @property
    def dimension(self):
        return MOVABLE_WALLS[self.room,self.face]

    def coordinate(self, plan):
        if self.room=="clinical_lab":
            return dwelling_footprint(plan)[3]
        if self.room=="kitchen":
            return DWELLING_X+plan.kitchen_width
        return DWELLING_X+plan.kitchen_width+plan.living_width


WALLS = (
    Wall("clinical_lab","front","clinical_lab/shell/clinical-lab-shell.front_window","Clinical lab front wall"),
    Wall("kitchen","east","kitchen_living_portal/","Kitchen and living room partition"),
    Wall("living_room","east","living_stairs_portal/","Living room and stair partition"),
)


def controls(plan, nodes):
    """Assign poses to the placed wall parts and the lab slabs that reach them."""
    result = []
    for wall in WALLS:
        members = [name for name in nodes if name.startswith(wall.cover)]
        if not members:
            continue
        plane = wall.coordinate(plan)
        slabs, terrain = {}, []
        if wall.room=="clinical_lab":
            for name, node in nodes.items():
                if name.startswith("site/house-site.front_beyond_terrace"):
                    if node["reference_position"][1]>GRADE:
                        terrain.append(name)
                    continue
                if not name.startswith(("clinical_lab/shell/","clinical_lab/retaining_wall/",
                                        "estate_garden/garden.lab_terrace.")):
                    continue
                if name in members:
                    continue
                center = node["reference_position"][2]
                half = node.get("body_half_extent_m",(0,0,0))[2]
                if abs(center-plane)<.43 and half<.38:
                    members.append(name)
                elif abs(center+half-plane)<.5 and half>.5:
                    slabs[name] = center-half
            # The terrace edge is also accessible from grade.
            left,right = dwelling_footprint(plan)[2],dwelling_footprint(plan)[0][1]
            low, high = (left,0.,plane-.09),(right,GRADE+.90,plane+.13)
        else:
            low, high = (plane-.09,GRADE,HOUSE_BACK),(plane+.09,GRADE+3.14,HOUSE_FRONT)
        result.append({"key":wall.key,"label":wall.label,"axis":2 if wall.face=="front" else 0,
                       "plane":plane,"low":low,"high":high,"members":members,"slabs":slabs,"terrain":terrain})
    return result


def front_berm(plan):
    """Use the same berm tiles as the rebuilt yard, ahead of the lab terrace."""
    grounds,lot,left,face = dwelling_footprint(plan)
    right = grounds[1]
    cut_faces = [cut["footprint_m"][3] for cut in plan.basement_cuts if cut["region"]=="lab-front"]
    bank = max([face,*cut_faces])
    receiver = (left,right,bank,min(lot[3],bank+3.))
    lawn = (left,right,face,lot[3])
    return [(rect,GRADE-.006+rise) for rect,rise in surface_heave(plan.basement_cuts,{"lab-front":receiver},(lawn,))]


def press(plan, original, key, direction, elapsed):
    wall = next(wall for wall in WALLS if wall.key==key)
    changed = plan.move_wall(wall.room,wall.face,direction,elapsed_s=elapsed)
    movement = wall.coordinate(changed)-wall.coordinate(original)
    if changed==plan:
        status = "Occupied room at this partition" if direction>0 and wall.dimension in SHARED_WALLS else "Wall at its limit"
    else:
        status = ""
    return changed,movement,status,front_berm(changed) if wall.room=="clinical_lab" and movement else ()


def build_edition(plan, root, current, assets, engine, turing, nodus, spec):
    """Re-export the same property, including its placed utility graphs."""
    root.mkdir(parents=True,exist_ok=True)
    edition = Path(mkdtemp(prefix="edition-",dir=root))
    plan_path = edition/"house-plan.json"
    plan.save(plan_path)
    source, product = edition/"property",edition/"native"
    with (edition/"build.log").open("w",encoding="utf-8") as log:
        commands = [
            [sys.executable,os.fspath(engine/"studio_property.py"),os.fspath(source),
             "--native-physics","--plan",os.fspath(plan_path),"--programmer-nodus",os.fspath(nodus),
             "--programmer-turing",os.fspath(turing)],
            [sys.executable,"-m","src.compiler.machine_studio_property_target",
             os.fspath(source/"studio-property.json"),os.fspath(assets),os.fspath(product)],
        ]
        draft = current/"workbench"/"draft.json"
        if draft.is_file():
            commands[0].extend(("--workbench-draft",os.fspath(draft)))
        programmer = current/"programmer.nodus.txt"
        if programmer.is_file():
            # The live LINK listener already owns the port. Its canvas does not
            # depend on room layout, and the exporter revalidates the board.
            commands[0].extend(("--existing-programmer-canvas",os.fspath(programmer)))
        # Preserve explicit source inputs and the build's compiler environment.
        for key,flag in (("cable_bake","--cable-bake"),("fabricator_output","--fabricator-output"),
                         ("workbench_draft","--workbench-draft")):
            if path := spec.get(key):
                commands[0].extend((flag,path))
        generator = current/"generator-engine"/("generator-engine.exe" if os.name=="nt" else "generator-engine")
        if generator.is_file():
            commands[1].extend(("--generator-engine-product",os.fspath(generator)))
        for command in commands:
            try:
                subprocess.run(command,cwd=turing,check=True,stdout=log,stderr=subprocess.STDOUT)
            except subprocess.CalledProcessError as error:
                log.flush()
                path = edition/"build.log"
                lines = path.read_text(encoding="utf-8",errors="replace").splitlines()
                fatal = next((line.strip() for line in reversed(lines)
                              if "Error:" in line or "fatal error" in line),"")
                raise RuntimeError(f"Property rebuild failed. {fatal[-350:]} See {path}") from error
    target = product/"studio-property.sdl.txt"
    if not target.is_file():
        raise RuntimeError("Property rebuild failed to produce a playable edition")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("current",type=Path)
    parser.add_argument("editions",type=Path)
    parser.add_argument("assets",type=Path)
    parser.add_argument("turing",type=Path)
    parser.add_argument("nodus",type=Path)
    parser.add_argument("headless")
    args = parser.parse_args()
    engine = Path(__file__).resolve().parent
    os.environ["ENGINE_TOY_ROOT"] = os.fspath(engine)
    os.environ["TURING_ROOT"] = os.fspath(args.turing)
    os.environ["NODUS_ROOT"] = os.fspath(args.nodus)
    if args.headless:
        os.environ["NODUS_HEADLESS_LIB"] = args.headless
    python_path = [engine,args.turing,engine.parent]
    os.environ["PYTHONPATH"] = os.pathsep.join([*map(os.fspath,python_path),os.environ.get("PYTHONPATH","")])
    spec_path = args.current/"wall-press-authoring.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8")) if spec_path.is_file() else {}
    original = work = HousePlan.load(args.current/"house-plan.json")
    for line in sys.stdin:
        try:
            command,*fields = line.split()
            if command=="press":
                key, direction, elapsed = fields
                work,distance,status,tiles = press(work,original,key,int(direction),float(elapsed))
                beds = " ".join(str(value) for rect,height in tiles for value in (*rect,height))
                print(f"press {distance} {len(tiles)} {json.dumps(status)} {beds}",flush=True)
            elif command=="release":
                if work==original:
                    print("unchanged",flush=True)
                else:
                    target = build_edition(work,args.editions,args.current,args.assets,engine,args.turing,args.nodus,spec)
                    print("ready "+json.dumps(os.fspath(target),ensure_ascii=False),flush=True)
            elif command=="assemble":
                from construction_sheet import assemble_at

                order = json.loads(line.partition(" ")[2])
                work = assemble_at(original,spec.get("construction_rooms",{}),
                                   order["origin"],order["yaw_deg"],order["materials"],
                                   tool=order["tool"],fastener=order["fastener"],
                                   head_standout_mm=order["head_standout_mm"],joint=order["joint"])
                report, = [item["construction"] for room,items in work.items.items() for item in items
                           if item["name"] not in {entry["name"] for entry in original.items.get(room,())}]
                target = build_edition(work,args.editions,args.current,args.assets,engine,args.turing,args.nodus,spec)
                print("ready "+json.dumps(os.fspath(target),ensure_ascii=False)+
                      f' {report["work_seconds"]} {report["tool_wear"]}',flush=True)
            elif command=="cancel":
                work = original
                print("cancelled",flush=True)
        except (TypeError,KeyError,ValueError,RuntimeError,OSError,StopIteration) as error:
            work = original
            print("error "+json.dumps(str(error)),flush=True)


if __name__=="__main__":
    main()

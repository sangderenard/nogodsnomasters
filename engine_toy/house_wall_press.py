"""Wall press controls for the Studio property and its authoring worker."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import mkdtemp

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT","1")

from construction_sheet import project_wall
from house_config import HousePlan
from house_openings import edit_opening
from house_wall_geometry import press_wall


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
             "--programmer-turing",os.fspath(turing),"--rack-photo-source",os.fspath(current/"blueprint-library")],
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
        if (current/"learning").is_dir():
            table, = (current/"learning").glob("*.machine-table.txt")
            commands[1].extend(("--learning-table",os.fspath(table)))
        tone_table=current/"tone-generator"/"tone-generator.machine-table.txt"
        if tone_table.is_file():
            commands[0].extend(("--existing-tone-table",os.fspath(tone_table)))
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
                raise RuntimeError(f"Property rebuild failed. See {edition/'build.log'}") from error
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
    sys.path[:0]=list(map(os.fspath,python_path))
    os.environ["PYTHONPATH"] = os.pathsep.join([*map(os.fspath,python_path),os.environ.get("PYTHONPATH","")])
    spec_path = args.current/"wall-press-authoring.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8")) if spec_path.is_file() else {}
    original=HousePlan.load(args.current/"house-plan.json")
    controls = json.loads((args.current/"wall-press-layout.json").read_text(encoding="utf-8"))
    walls = {wall["key"]:wall for wall in controls}
    for line in sys.stdin:
        try:
            command,*fields = line.split()
            if command=="commit":
                key,distance=fields
                work,accepted=press_wall(original,walls[key],float(distance))
            elif command=="opening":
                key,center,style,material,stud_width,stud_depth=fields
                if key not in walls:
                    raise ValueError("No editable room face")
                work=edit_opening(original,key,center=None if style=="remove" else float(center),
                                  style=style,material=material,stud=(float(stud_width),float(stud_depth)))
                accepted=work!=original
            elif command=="construction":
                request=json.loads(line.partition(" ")[2])
                if not isinstance(request,dict):
                    raise ValueError("Expected a wall construction work order")
                work=project_wall(original,walls.values(),request)
                accepted=True
            elif command=="aquarium":
                work=original.install_pond_aquarium(json.loads(line.partition(" ")[2]))
                accepted=True
            else:
                raise ValueError("Expected a released wall press")
            if accepted:
                target=build_edition(work,args.editions,args.current,args.assets,engine,args.turing,args.nodus,spec)
                if command=="construction":
                    job, = (item["construction"] for items in work.items.values() for item in items
                            if item["name"]==request["site"])
                    (target.parent/"construction-work.txt").write_text(
                        f"{job['work_seconds']} {job['tool_wear']}\n",encoding="utf-8")
                print("ready "+json.dumps(os.fspath(target),ensure_ascii=False),flush=True)
            else:
                print("unchanged",flush=True)
        except (KeyError,ValueError,RuntimeError,OSError) as error:
            print("error "+json.dumps(str(error)),flush=True)


if __name__=="__main__":
    main()

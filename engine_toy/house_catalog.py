"""Build selectable house lots, each with its Machine Sim blueprint and recipe."""
import argparse
from dataclasses import asdict
from html import escape
import json
from pathlib import Path

from building_parts import studio_house
from house_blueprint import blueprint
from house_config import HousePlan
from house_inventory import house_inventory
from house_walk import house_walk


def catalogue(output, plans):
    output.mkdir(parents=True,exist_ok=True)
    lots=[]
    street_cursor=0
    for index,plan in enumerate(plans,1):
        identity=f"house-{index}"
        document=studio_house(plan=plan).document
        walk=house_walk(document)
        lot=walk["site"]["lot_m"]
        (x0,z0),_,(x1,z1),_=lot
        width,depth=x1-x0,z1-z0
        offset=(street_cursor-x0,-z1)
        grade=walk["site"]["grade_y_m"]
        footprints=[{"space":space,"polygon_xz_m":[[x+offset[0],z+offset[1]] for x,_,z in floor["polygon_m"]]}
                    for space,floors in walk["floor_surfaces"].items() for floor in floors
                    if abs(floor["polygon_m"][0][1]-grade)<.1]
        inventory=house_inventory(document)
        lots.append({"id":identity,"name":plan.name,"site_offset_xz_m":offset,
                     "lot_xz_m":[[x+offset[0],z+offset[1]] for x,z in lot],
                     "frontage_m":width,"depth_m":depth,"footprints":footprints,
                     "recipe":asdict(plan),"room_hierarchy":inventory["room_hierarchy"]})
        street_cursor+=width+2
        (output/f"{identity}.svg").write_text(blueprint(walk),encoding="utf-8")
        (output/f"{identity}-walk.json").write_text(json.dumps(walk,indent=2)+"\n",encoding="utf-8")
        (output/f"{identity}-recipe.json").write_text(json.dumps(asdict(plan),indent=2)+"\n",encoding="utf-8")
        (output/f"{identity}-inventory.json").write_text(json.dumps(inventory,indent=2)+"\n",
                                                        encoding="utf-8")
    (output/"lots.json").write_text(json.dumps({"lots":[{k:v for k,v in lot.items()
        if k not in {"recipe","room_hierarchy"}} for lot in lots]},indent=2)+"\n",encoding="utf-8")
    (output/"index.html").write_text(_selection_page(lots),encoding="utf-8")


def _selection_page(lots):
    span=max(lot["lot_xz_m"][1][0] for lot in lots)
    depth=max(lot["depth_m"] for lot in lots)
    map_buttons=[]
    plans=[]
    for index,lot in enumerate(lots):
        identity,name=lot["id"],escape(lot["name"])
        left=100*lot["lot_xz_m"][0][0]/span
        width=100*lot["frontage_m"]/span
        height=100*lot["depth_m"]/depth
        pressed="true" if index==0 else "false"
        view=f'{lot["lot_xz_m"][0][0]:.4f} {-lot["depth_m"]:.4f} {lot["frontage_m"]:.4f} {lot["depth_m"]:.4f}'
        shapes=[]
        for footprint in lot["footprints"]:
            label=footprint["space"]
            points=" ".join(f"{x:.4f},{z:.4f}" for x,z in footprint["polygon_xz_m"])
            style="path" if label in {"rear_path","front_path","driveway"} else "building"
            shapes.append(f'<polygon class="{style}" points="{points}"/>')
        map_buttons.append(f'<button aria-pressed="{pressed}" aria-controls="{identity}" '
                           f'style="left:{left:.4f}%;width:{width:.4f}%;height:{height:.4f}%">'
                           f'<svg viewBox="{view}" preserveAspectRatio="none" aria-hidden="true">'
                           f'{"".join(shapes)}</svg><span>{name}</span></button>')
        hidden="" if index==0 else " hidden"
        room_rows=[]
        for room,modules in lot["room_hierarchy"].items():
            entries=[]
            for path,items in sorted(modules.items()):
                for kind,record in sorted(items.items()):
                    title=kind.replace("-"," ").replace("_"," ").title()
                    materials=", ".join(sorted(record["materials"]))
                    parent=path.rsplit("/",1)[-1].replace("_"," ")
                    entries.append(f'<li><strong>{escape(title)}</strong> · {escape(parent)}'
                                   f' <small>{escape(materials)}</small></li>')
            label={"living_room":"Dining room","site_and_shared":"Site and shared services"}.get(
                room,room.replace("_"," ").title())
            room_rows.append(f'<details class="inventory-room"><summary>{escape(label)}</summary>'
                             f'<ul>{"".join(entries)}</ul></details>')
        view_data=escape(json.dumps(lot["recipe"]),quote=True)
        clip_depth=lot["recipe"]["clip_depth_m"]
        layers=" ".join(
            f'<label><input type="checkbox" name="layer" value="{layer}"'
            f'{(" checked" if layer in lot["recipe"]["service_layers"] else "")}> {layer.title()}</label>'
            for layer in ("electrical","water","ventilation"))
        plans.append(f'''<section id="{identity}"{hidden}>
<h2>{name}</h2>
<p><a href="{identity}.svg">Blueprint SVG</a>
<a href="{identity}-walk.json">Walk map</a>
<a href="{identity}-recipe.json" download>Editable house recipe</a>
<a href="{identity}-inventory.json">Part inventory</a></p>
<details class="inventory"><summary>Search installed parts by room</summary>
<input type="search" aria-label="Search installed parts" placeholder="Search by room, part or material">
{"".join(room_rows)}</details>
<details class="view"><summary>Architectural view settings</summary>
<form data-recipe="{view_data}">
<label>Clip depth from front (m) <input name="depth" type="number" min="0" step=".01"
value="{clip_depth if clip_depth is not None else ""}" placeholder="Use default cutaway"></label>
<fieldset><legend>Visible service layers</legend>{layers}</fieldset>
<button type="submit">Save view recipe</button></form></details>
<img src="{identity}.svg" alt="{name} floor plans">
</section>''')
    return f'''<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Machine Sim house lots</title>
<style>
body{{margin:auto;max-width:880px;padding:24px;font:16px system-ui,sans-serif;background:#10263b;color:#e9f3f8}}
h1{{font-size:26px}} h2{{font-size:20px}} a{{color:#a1ecdc;margin-right:1.1em}}
.map{{padding:16px 16px 0;border:1px solid #6e93a8;background:#183a46}}
.lots{{position:relative;height:clamp(100px,25vw,180px)}}
.lots button{{position:absolute;bottom:0;border:2px solid #8baeb1;background:#315a55;color:#fff;
  font:inherit;padding:6px;cursor:pointer;border-radius:2px;text-align:left}}
.lots button svg{{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}}
.lots button span{{position:absolute;top:6px;left:8px;padding:2px 5px;background:#183a46}}
.building{{fill:#adcacc;stroke:#38596a;stroke-width:.08}} .path{{fill:#d4cba8}}
button[aria-pressed=true]{{border-color:#e4fbf4;background:#3c746b}}
button:focus-visible{{outline:3px solid #f4d98a;outline-offset:-6px}}
.street{{margin:14px 0 0;padding:8px;text-align:center;border-top:2px dashed #8099a0}}
img{{width:100%;height:auto;border:1px solid #577d96}}
details{{padding:.40rem 0}} summary{{cursor:pointer}} input,form button{{font:inherit;padding:.28rem}}
input[type=search]{{width:min(350px,95%);margin:.42rem 0}}
.inventory-room{{margin-left:.75rem}} .inventory small{{display:block;color:#a2bdca}}
fieldset{{border:0;margin:.5rem 0;padding:0}} fieldset label{{display:inline-block;margin-right:.8rem}}
</style>
<main><h1>Machine Sim house lots</h1>
<div class="map" aria-label="Lot map">
<div class="lots">{"".join(map_buttons)}</div><p class="street">Street</p></div>
{"".join(plans)}
</main>
<script>
const buttons=[...document.querySelectorAll('button[aria-controls]')];
for(const button of buttons)button.addEventListener('click',()=>{{
  for(const lot of buttons){{
    const selected=lot===button;
    lot.setAttribute('aria-pressed',String(selected));
    document.getElementById(lot.getAttribute('aria-controls')).hidden=!selected;
  }}
}});
for(const inventory of document.querySelectorAll('.inventory')){{
  const search=inventory.querySelector('input');
  search.addEventListener('input',()=>{{
    const terms=search.value.trim().toLowerCase().split(/\\s+/).filter(Boolean);
    for(const room of inventory.querySelectorAll('.inventory-room')){{
      const title=room.querySelector('summary').textContent;
      let matches=0;
      for(const item of room.querySelectorAll('li')){{
        const text=(title+' '+item.textContent).toLowerCase();
        item.hidden=!terms.every(term=>text.includes(term));
        if(!item.hidden)matches++;
      }}
      room.hidden=!matches;
      room.open=Boolean(terms.length&&matches);
    }}
  }});
}}
for(const form of document.querySelectorAll('form[data-recipe]'))form.addEventListener('submit',event=>{{
  event.preventDefault();
  const recipe=JSON.parse(form.dataset.recipe), values=new FormData(form);
  recipe.clip_depth_m=values.get('depth')===''?null:Number(values.get('depth'));
  recipe.service_layers=values.getAll('layer');
  const href=URL.createObjectURL(new Blob([JSON.stringify(recipe,null,2)],{{type:'application/json'}}));
  const link=document.createElement('a');link.href=href;link.download='house-view-recipe.json';link.click();
  setTimeout(()=>URL.revokeObjectURL(href),0);
}});
</script>
</html>'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--plan",type=Path,action="append",help="JSON recipe, one per lot")
    args=parser.parse_args()
    if args.plan:
        plans=[HousePlan(**json.loads(path.read_text(encoding="utf-8-sig"))) for path in args.plan]
    else:
        plans=[
            HousePlan(),
            HousePlan(name="Wide studio house",living_width=6.1,garage_width=5.1,roof_overhang=.62,
                      windows={"living_rear":"twin","bedroom_west_side":"clerestory",
                               "bedroom_east_front":"picture"},
                      finishes={"living_room":{"floor":"studio-carpet"},"bedroom_west":{"walls":"white-stucco"}},
                      items={"living_room":[{"name":"dining","machine":"dining-table","at_m":[2.1,0,1.2]},
                                            {"name":"books","machine":"bookcase","at_m":[.72,0,-2.8]}],
                             "bedroom_east":[{"name":"books","machine":"bookcase","at_m":[1.9,0,-1.0],
                                              "yaw_deg":90}]})]
    catalogue(args.output,plans)


if __name__=="__main__":
    main()

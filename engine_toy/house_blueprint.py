"""Draw a vector plan directly from Machine Sim walk geometry."""
from html import escape

import numpy as np


def _storeys(floors):
    by_height=sorted(floors.items(),key=lambda room:min(p["polygon_m"][0][1] for p in room[1]))
    storeys=[]
    for name,polygons in by_height:
        height=min(p["polygon_m"][0][1] for p in polygons)
        if not storeys or height-storeys[-1][0]>.10:
            storeys.append((height,{}))
        storeys[-1][1][name]=polygons
    return storeys


def _footprint(box, plane):
    center=np.asarray(box["center_m"])
    half=np.asarray(box["half_extent_m"])
    x,y,z=np.asarray(box["axes"])
    if abs(y[1])<.999 or abs(center[1]-plane)>half[1]:
        return None
    return [center+a*x*half[0]+b*z*half[2] for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]


def blueprint(walk):
    """Return a scale-consistent SVG reflecting the supplied assembly's floors and walls."""
    storeys=_storeys(walk["floor_surfaces"])
    vertices=np.asarray([point for _,rooms in storeys for surfaces in rooms.values()
                         for surface in surfaces for point in surface["polygon_m"]])
    low,high=vertices.min(axis=0),vertices.max(axis=0)
    site=walk.get("site")
    if site:
        corners=np.asarray(site["lot_m"])
        low[[0,2]]=np.minimum(low[[0,2]],corners.min(axis=0))
        high[[0,2]]=np.maximum(high[[0,2]],corners.max(axis=0))
    scale=41
    width=round((high[0]-low[0])*scale+88)
    storey_height=round((high[2]-low[2])*scale+94)
    height=62+len(storeys)*storey_height+32
    elements=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
              f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">',
              f'<title id="title">{escape(walk.get("home_name","Machine Sim house"))}</title>',
              '<style>text{font:13px system-ui,sans-serif;fill:#eff6fe}.title{font-size:27px;font-weight:650}'
              '.level{font-size:16px;font-weight:600}.meta{fill:#a6c7e7}.room{fill:#1c4264;stroke:#87a9c9}'
              '.wall{fill:#e4edf9}.ground{fill:#193651;stroke:#54718d}.furniture{fill:#5d83a7}'
              '.glazing{fill:#8ee8f3}.lot{fill:#244b43;stroke:#91b5a4;stroke-dasharray:5 4}'
              '.route{stroke:#8de6e1;stroke-width:2}.trench{fill:#e5ac66;fill-opacity:.32;stroke:#e5ac66;stroke-dasharray:4 3}'
              '.service{fill:none;stroke:#e5ac66;stroke-width:1.8;stroke-dasharray:4 3}.sump{fill:#e5ac66}'
              '.door{fill:#8de6e1}.stairs{fill:none;stroke:#8de6e1;stroke-width:.65}</style>',
              f'<rect width="{width}" height="{height}" fill="#10263f"/>',
              f'<text class="title" x="44" y="36">{escape(walk.get("home_name","Machine Sim house"))}</text>']

    for index,(level,rooms) in enumerate(storeys):
        top=62+index*storey_height

        def point(p):
            return 44+(p[0]-low[0])*scale,top+34+(p[2]-low[2])*scale

        def polygon(points, style, part=None):
            coords=" ".join(f"{x:.2f},{y:.2f}" for x,y in map(point,points))
            title=f"<title>{escape(part)}</title>" if part else ""
            elements.append(f'<polygon class="{style}" points="{coords}">{title}</polygon>')

        elements.append(f'<text class="level" x="44" y="{top+15}">Level {index+1}'
                        f' <tspan class="meta">· {level:.2f} m</tspan></text>')
        if site and abs(site["grade_y_m"]-level)<.1:
            polygon([(x,level,z) for x,z in site["lot_m"]],"lot","Lot boundary")
        for surfaces in rooms.values():
            for surface in surfaces:
                polygon(surface["polygon_m"],"room",surface["part"])
        for box in walk["collision_boxes"]:
            if box["moves"] or box["role"] in {"yard-grade","yard-soil"}:
                continue
            if box["item"]:
                bottom=box["center_m"][1]-box["half_extent_m"][1]
                if level-.06<=bottom<=level+.80:
                    footprint=_footprint(box,box["center_m"][1])
                    if footprint is not None:
                        polygon(footprint,"furniture",box["item"])
                continue
            wall=_footprint(box,level+1.27)
            if wall is not None:
                style="ground" if box["part"].startswith("foundation_and_yard/") else "wall"
                if box["role"]=="window-glazing":
                    style="glazing"
                polygon(wall,style,box["part"])
            elif "/bed/bed.frame" in box["part"]:
                bed=_footprint(box,level+.28)
                if bed is not None:
                    polygon(bed,"furniture",box["part"])
        for connection in walk["connections"]:
            if connection["kind"]=="stair":
                if connection["from"] in rooms:
                    for tread in connection["treads"]:
                        polygon(tread["polygon_m"],"stairs",tread["part"])
                    approach=connection["path_m"]
                    path=" ".join(f"{x:.2f},{y:.2f}" for x,y in map(point,approach))
                    elements.append(f'<polyline class="route" fill="none" points="{path}"/>')
                    x,y=point(approach[-1])
                    elements.append(f'<circle class="door" cx="{x:.2f}" cy="{y:.2f}" r="3.3">'
                                    f'<title>{escape(connection["id"])}, upper end</title></circle>')
                continue
            if not {connection["from"],connection["to"]}&rooms.keys():
                continue
            (x0,y0),(x1,y1)=map(point,connection["approaches_m"])
            x,y=point(connection["threshold_m"])
            title=escape(connection["id"])
            elements.append(f'<g><title>{title} · {connection["clear_width_m"]:.2f} m clear</title>'
                            f'<path class="route" d="M{x0:.2f} {y0:.2f}L{x1:.2f} {y1:.2f}"/>'
                            f'<circle class="door" cx="{x:.2f}" cy="{y:.2f}" r="2.8"/></g>')
        for name,surfaces in rooms.items():
            footprints=[np.asarray(surface["polygon_m"]) for surface in surfaces]
            label_at=max(footprints,key=lambda p:np.linalg.norm(np.cross(p[1]-p[0],p[3]-p[0]))).mean(axis=0)
            x,y=point(label_at)
            label=escape("Dining Room" if name=="living_room" else name.replace("_"," ").title())
            if name in {"bedroom_stairs_bottom","bedroom_stairs_top","entry_gallery","rear_path"}:
                elements.append(f'<text text-anchor="middle" transform="translate({x:.2f} {y:.2f}) '
                                f'rotate(-90)">{label}</text>')
            else:
                elements.append(f'<text text-anchor="middle" x="{x:.2f}" y="{y:.2f}">{label}</text>')
        if trench:=walk.get("trench_contract"):
            if "generator" in rooms:
                a,b,c,d=trench["floor_bounds_xz_m"]
                polygon([(x,level,z) for x,z in ((a,c),(b,c),(b,d),(a,d))],"trench","Covered basement service trench")
                x,y=point(trench["drain_m"])
                elements.append(f'<circle class="sump" cx="{x:.2f}" cy="{y:.2f}" r="3.4"><title>Trench low-point drain</title></circle>')
            for run in trench.get("rack_paths",()):
                if run["room"] not in rooms:
                    continue
                x0=run["spine_x_m"]
                lo,hi=run["span_z_m"]
                title=escape(f'{run["level"].title()} {run["medium"]} · {run["room"].replace("_"," ")}')
                for a,b,c,d in [(x0,lo,x0,hi),*((a,z,b,z) for a,b,z in run["rows_xxz_m"])]:
                    x,y=point((a,level,b))
                    u,v=point((c,level,d))
                    elements.append(f'<path class="service" d="M{x:.2f} {y:.2f}L{u:.2f} {v:.2f}">'
                                    f'<title>{title}</title></path>')
            if "master_bedroom" in rooms:
                a,b=trench["ridge_span_x_m"]
                _,_,z=trench["roof_ridge_m"]
                (x,y),(end,_)=map(point,((a,level,z),(b,level,z)))
                elements.append(f'<path class="service" d="M{x:.2f} {y:.2f}H{end:.2f}"><title>Roof ridge service gutter</title></path>')
    elements.extend((f'<path class="route" d="M44 {height-31}h{2*scale}"/>',
                     f'<text class="meta" x="{52+2*scale}" y="{height-27}">2 m</text>','</svg>'))
    return "\n".join(elements)+"\n"


def console_blueprint(walk, pixels, *, fit_floors=False):
    """The LCD's plan image and the metre-to-pixel transform for each floor."""
    from PIL import Image, ImageDraw, ImageFont

    width, height = pixels
    storeys = _storeys(walk["floor_surfaces"])
    vertices = np.asarray([p for _, rooms in storeys for surfaces in rooms.values()
                           for surface in surfaces for p in surface["polygon_m"]])
    low, high = vertices.min(axis=0), vertices.max(axis=0)
    cols = min(3, len(storeys))
    rows = (len(storeys)+cols-1)//cols
    tile_w, tile_h = (width-32)/cols, (height-76)/rows
    print_scale = width/1920
    image = Image.new("RGB", pixels, "#10263f")
    draw = ImageDraw.Draw(image)
    try:
        title, header, room_font = (ImageFont.truetype("DejaVuSans.ttf", round(size*print_scale))
                                    for size in (31, 19, 12))
    except OSError:
        title = header = room_font = ImageFont.load_default()
    draw.text((24, 12 if fit_floors else 18), walk.get("home_name", "Machine Sim house"), font=title, fill="#eff6fe")
    levels = []
    for index, (level, rooms) in enumerate(storeys):
        left, top = 16+index%cols*tile_w, 64+index//cols*tile_h
        bounds = (low, high)
        if fit_floors:
            floor = np.asarray([p for surfaces in rooms.values() for surface in surfaces for p in surface["polygon_m"]])
            bounds = floor.min(axis=0), floor.max(axis=0)
        lo, hi = bounds
        x_extent, z_extent = hi[0]-lo[0], hi[2]-lo[2]
        scale = min((tile_w-44*print_scale)/x_extent, (tile_h-76*print_scale)/z_extent)
        origin_x = left+(tile_w-x_extent*scale)/2-lo[0]*scale
        origin_y = top+(tile_h-z_extent*scale)/2+8*print_scale-lo[2]*scale
        levels.append([level, origin_x, origin_y, scale, left, top, tile_w, tile_h])

        def point(p):
            return (p[0]*scale+origin_x, p[2]*scale+origin_y)

        def polygon(points, fill, outline=None):
            draw.polygon([point(p) for p in points], fill=fill, outline=outline)

        draw.rectangle((left+3, top+3, left+tile_w-3, top+tile_h-3), outline="#405d7b", width=1)
        draw.text((left+18, top+14), f"Level {index+1}  {level:.2f} m", font=header, fill="#a6c7e7")
        for name, surfaces in rooms.items():
            for surface in surfaces:
                polygon(surface["polygon_m"], "#1c4264", "#87a9c9")
        for box in walk["collision_boxes"]:
            if box["moves"] or box["role"] in {"yard-grade", "yard-soil"}:
                continue
            if box["item"]:
                bottom = box["center_m"][1]-box["half_extent_m"][1]
                if level-.06 <= bottom <= level+.8 and (outline := _footprint(box, box["center_m"][1])):
                    polygon(outline, "#5d83a7")
            elif (wall := _footprint(box, level+1.27)) is not None:
                if fit_floors and (np.any(np.asarray(wall).max(axis=0)[[0,2]] < lo[[0,2]]) or
                                   np.any(np.asarray(wall).min(axis=0)[[0,2]] > hi[[0,2]])):
                    continue
                pigment = "#8ee8f3" if box["role"] == "window-glazing" else "#d1dfed"
                polygon(wall, pigment)
        for link in walk["connections"]:
            if not {link["from"], link["to"]} & rooms.keys():
                continue
            if link["kind"] == "stair":
                if link["from"] in rooms:
                    for tread in link["treads"]:
                        polygon(tread["polygon_m"], None, "#8de6e1")
            else:
                draw.line([point(p) for p in link["approaches_m"]], fill="#8de6e1", width=round(2*print_scale))
        for name, surfaces in rooms.items():
            polys = [np.asarray(s["polygon_m"]) for s in surfaces]
            largest = max(polys, key=lambda p: np.linalg.norm(np.cross(p[1]-p[0], p[3]-p[0])))
            label = "Dining Room" if name == "living_room" else name.replace("_", " ").title()
            draw.text(point(largest.mean(axis=0)), label, font=room_font, anchor="mm", fill="#eff6fe",
                      stroke_width=1, stroke_fill="#10263f")
        x, y = left+18, top+tile_h-13*print_scale
        draw.line((x, y, x+2*scale, y), fill="#8de6e1", width=round(2*print_scale))
        draw.text((x+2*scale+6, y), "2 m", anchor="lm", font=room_font, fill="#a6c7e7")
    return image, levels

import shlex,sys,collections
P="F:/nogodsnomasters/studio-game/lit-full-house/game/studio-property.sdl.txt"
rock,boards=set(),{}
owner=lambda s:s.rsplit("/",1)[0]
rows=[]
for l in open(P,encoding="utf-8",errors="replace"):
    k=l.split(" ",1)[0]
    if k in("face_control","map_sheet_motion","map_panel_order","map_freight_board","map_hal_panel","map_resident_rack","map_avatar_learning"): rows.append((k,shlex.split(l)))
start={}
for k,w in rows:
    if k=="face_control":
        if w[4]=="power": rock.add(w[1]); start[w[1]]=w[5]
    elif k=="map_avatar_learning": boards[owner(w[2])]=k
    else: boards[owner(w[1])]=k
live={o:boards[o] for o in rock if o in boards}
print(len(rock),"machines with a rear rocker;",len(live),"switch a board")
for o in sorted(rock): print(("LIVE " if o in live else "dead "),start[o],o,live.get(o,""))

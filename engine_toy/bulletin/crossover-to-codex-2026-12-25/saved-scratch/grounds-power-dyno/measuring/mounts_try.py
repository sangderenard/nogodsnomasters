import sys,time,pickle; sys.path.insert(0,".")
import studio_mounts as s
for k,v in s.loads().items(): print(k,{a:(round(b,3) if not isinstance(b,str) else b) for a,b in v.items()})
import part_motion, studio_room_parts as r
g=s.geared_head().build_graph()
for n in g["nodes"]: n.setdefault("placement",None)
a=part_motion.articulation(g)
for j in a["joints"]: print(j["name"],"<-",j["parent"],len(j["parts"]),[p.split("head.")[1] for p in j["parts"]][:9])
t=time.time(); import building_parts as b
room=b.photo_studio(east_wall=False,studio_service=True,inset_panel=True,front_extension=(6.96,6.83),back=b.DARK_BACK)
print("room",time.time()-t); pickle.dump(room.document,open("F:/scratch/house-next-lay/studio.pkl","wb"))
for u in b.studio_units(room.document,room=""): print(u["unit"],[round(v,3) for v in u["at"]],u["yaw_deg"],len(u["members"]))

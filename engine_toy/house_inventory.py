"""Inventory of placed Machine Sim modules derived directly from the house graph."""
from collections import Counter, defaultdict


def house_inventory(document):
    modules=defaultdict(lambda:{"part_count":0,"materials":Counter(),"components":Counter()})
    stock=defaultdict(set)
    hierarchy=defaultdict(lambda:defaultdict(dict))
    for node in document["nodes"]:
        placement,_,component=node["identity"].rpartition("/")
        kind=node.get("home_module") or component.partition(".")[0]
        part=modules[placement]
        part["part_count"]+=1
        part["materials"][node.get("material") or "unspecified"]+=1
        part["components"][kind]+=1
        owner=node.get("home_room") or node.get("room_id") or "site_and_shared"
        if owner=="stairwell":
            owner="laundry" if any(word in placement for word in ("washer","dryer","freezer","workbench","laundry")) else "stairwell"
        item=hierarchy[owner][placement].setdefault(kind,{"part_count":0,"materials":Counter()})
        item["part_count"]+=1
        item["materials"][node.get("material") or "unspecified"]+=1
        if node.get("home_module"):
            stock[kind].add(node["identity"])
        else:
            stock[kind].add(placement)
    return {
        "home":document.get("home_name",document["identity"]),
        "rooms":{name:{"machine":room["machine"],"at_m":room["at_m"],"contents":room["contents"]}
                 for name,room in document["rooms"].items()},
        "placements":dict(sorted(modules.items())),
        "room_hierarchy":{room:dict(placements) for room,placements in sorted(hierarchy.items())},
        "module_stock":{kind:len(instances) for kind,instances in sorted(stock.items())},
        "utility_connections":[{key:e[key] for key in ("identity","a","b","circuit_identity")}
                               for e in document["edges"]
                               if not e.get("rest_work") and
                               e["identity"].startswith(("home-service/","water/","air/"))],
    }

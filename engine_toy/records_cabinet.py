"""The house's records cabinet: a four-drawer steel filing cabinet that is, in the Nodus house, a small database
(nodus/module_library/source/tools/house/records_cabinet.h; the machine is laid by nodus/tools/house_build/build_records.cpp).

Its drawers are the database's pages: the top drawer holds the unit files (every manufactured or purchased part, filed by
serial), the second the stock files (every heat/lot of stock with its mill test certificate), the third the indexes
(serial, lot/heat, batch, make, model, made_by, time), the bottom the journal. The part carrying `records_cabinet` names
the machine for the export; the export writes `map_records_cabinet` for it.
"""
import manufacture

#: what each drawer holds, top to bottom (the export carries it with the part, so the mesh and the database agree)
DRAWERS = ("units", "stock", "indexes", "journal")
NAME = "records-cabinet"


def records_cabinet():
    import connector_bin as cbin
    from light_table_parts import _machine
    from print_labels import decal
    from room_parts import _box

    cabinet = _machine(NAME, "Records cabinet", "Files every unit and every lot of stock the house holds, with its certificate.")
    w, d, h, t = 0.19, 0.31, 1.32, 0.012          # half width, half depth, height, sheet thickness (m)
    cabinet.parts.extend((
        _box(f"{NAME}.base", (-w, 0, -d), (w, 0.06, d), "steel-plate"),
        _box(f"{NAME}.top", (-w, h - t, -d), (w, h, d), "steel-plate"),
        _box(f"{NAME}.left", (-w, 0.06, -d), (-w + t, h - t, d), "steel-plate"),
        _box(f"{NAME}.right", (w - t, 0.06, -d), (w, h - t, d), "steel-plate"),
        _box(f"{NAME}.back", (-w + t, 0.06, -d), (w - t, h - t, -d + t), "steel-plate",
             records_cabinet={"machine": "Records cabinet", "drawers": list(DRAWERS)}),
    ))
    pitch = (h - 0.06 - t) / len(DRAWERS)
    for k, kind in enumerate(DRAWERS):
        low = 0.06 + k * pitch + 0.008
        high = 0.06 + (k + 1) * pitch - 0.008
        front = d + 0.02
        cabinet.parts.extend((
            _box(f"{NAME}.drawer_{k}", (-w + t + 0.004, low, -d + t), (w - t - 0.004, high, d), "steel-plate",
                 role="drawer", cabinet_drawer={"index": k, "holds": kind, "travel_m": 0.45}),
            _box(f"{NAME}.drawer_{k}_face", (-w + 0.004, low, d), (w - 0.004, high, front), "steel-plate"),
            _box(f"{NAME}.drawer_{k}_pull", (-0.07, high - 0.045, front), (0.07, high - 0.025, front + 0.028), "stainless-sheet"),
            _box(f"{NAME}.drawer_{k}_card", (-0.06, low + 0.03, front), (0.06, low + 0.075, front + 0.003), "bond-paper"),
        ))
        cabinet.parts.append(decal(f"{NAME}.drawer_{k}_legend", kind.upper(), (0.0, low + 0.0525, front + 0.004),
                                   (1., 0., 0.), (0., 1., 0.), .009, ink="pad-black"))
    return cabinet


# ---- the product: a purchased steel filing cabinet (the vendor's own lot and batch)
manufacture.declare("machine/records-cabinet", make=manufacture.SUPPLIER, model=NAME, version="1", lot="cabinet-vendor-1",
                    batch="vendor-run-1", classes=(NAME,), source="purchased")

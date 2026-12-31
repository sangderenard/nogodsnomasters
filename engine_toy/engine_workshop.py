"""Order and fit a custom engine on the generator shop's assembly stand.

The workshop finishes an engine work order. A card is a manufactured board
from the Fabricator, with the chip links derived from the board's declared
connections.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
from uuid import uuid4

import graph_physics  # Make the Living Map inventory visible.
from src.compiler.abstract_ui_tools import EntityInventory

from engine_builder import build_from_block
from engine_harm import DESIGN_BORE_TEMP_K, DESIGN_PISTON_TEMP_K, cold_clearance_m, running_fit
from engines import CAM_PROFILE_PRESETS, get
from generator_engine_chip import GENSET_ENGINE
from stock import collect_delivery, deliver_order


@dataclass(frozen=True)
class EnginePart:
    key: str
    role: str
    what: str
    block_family: str = GENSET_ENGINE
    bore_m: float = 0.0
    stroke_m: float = 0.0
    rod_length_m: float = 0.0
    skirt_m: float = 0.0
    profile: str = ""


# The stand works from the same generator engine used in the shop. The
# unmodified interfaces (journals, head and exhaust faces, and service
# connections) are matched by their exact donor family.
REQUIRES = {
    "block": (),
    "crank": ("block",),
    "rod": ("crank",),
    "piston": ("rod",),
    "cam": ("block",),
    "gasket": ("piston",),
    "head": ("gasket", "cam"),
    "exhaust": ("head",),
    "services": ("head",),
}


def part_offers(stroke_mm: float | None = None, cam: str = "stock") -> dict[str, EnginePart]:
    """Only the requested crank/rod size and cam occupy this order's catalogue."""
    if cam != "stock" and cam not in CAM_PROFILE_PRESETS:
        raise ValueError(f"Unknown cam profile {cam!r}")
    donor = get(GENSET_ENGINE)
    # A crank/rod pair is sold at this dimensional resolution. The stock
    # pair preserves the donor's full authored dimensions.
    if stroke_mm is not None:
        if not math.isfinite(stroke_mm):
            raise ValueError("Stroke must be finite")
        stroke_mm = round(stroke_mm, 6)
    fitted = build_from_block("workshop-fit", "Engine workshop fit", donor, stroke_mm=stroke_mm,
                              cam_profile=CAM_PROFILE_PRESETS.get(cam))
    arch = fitted.architecture
    bore = arch.bore_m
    stroke = arch.stroke_m
    stroke_key = str(round(stroke * 1e9))
    bore_key = str(round(bore * 1e9))
    parts = (
        EnginePart("420-ohv-block", "block", f"420 OHV block, {bore * 1000:.3f} mm bore", bore_m=bore),
        EnginePart(f"420-ohv-crank-{stroke_key}", "crank", f"420 OHV crank, {stroke * 1000:.3f} mm stroke",
                   stroke_m=stroke),
        EnginePart(f"420-ohv-rod-{stroke_key}", "rod", f"420 OHV rod, {arch.rod_length_m * 1000:.3f} mm",
                   stroke_m=stroke, rod_length_m=arch.rod_length_m),
        EnginePart(f"420-ohv-piston-{bore_key}", "piston", f"420 OHV piston, rings and wrist pin for {bore * 1000:.3f} mm bore",
                   bore_m=bore, skirt_m=bore - cold_clearance_m(bore)),
        EnginePart(f"420-ohv-cam-{cam}", "cam", f"420 OHV {cam} cam and lifters", profile=cam),
        EnginePart(f"420-ohv-gasket-{bore_key}", "gasket", f"420 OHV head gasket for {bore * 1000:.3f} mm bore", bore_m=bore),
        EnginePart("420-ohv-head", "head", "420 OHV head with valves, springs and fasteners", bore_m=bore),
        EnginePart("420-ohv-exhaust", "exhaust", "420 OHV exhaust and flange hardware"),
        EnginePart("420-ohv-services", "services",
                   "420 OHV covers, lubrication, induction, ignition, fuel, starter and generator set"),
    )
    return {part.key: part for part in parts}


def _check_contacts(parts):
    if any(role not in REQUIRES or part.role != role or part.block_family != GENSET_ENGINE
           for role, part in parts.items()):
        raise ValueError("Parts must match the 420 OHV block and their assembly positions")
    block = parts.get("block")
    if block is None:
        return
    if any(parts[role].bore_m != block.bore_m for role in ("piston", "gasket", "head") if role in parts):
        raise ValueError("Piston, head and gasket must match the block bore")
    if piston := parts.get("piston"):
        if not 0 < piston.skirt_m < block.bore_m or running_fit(
                block.bore_m, DESIGN_PISTON_TEMP_K, DESIGN_BORE_TEMP_K,
                clearance_frac=(block.bore_m - piston.skirt_m) / block.bore_m).seized:
            raise ValueError("The piston has insufficient running clearance")
    if "rod" in parts and parts["rod"].stroke_m != parts["crank"].stroke_m:
        raise ValueError("The connecting rod does not match the installed crank throw")


def assembled_engine(parts: dict[str, EnginePart], identity: str, title: str):
    """Resolve the fitted parts to one existing Engine Sim machine specification."""
    missing = REQUIRES.keys() - parts.keys()
    if missing:
        raise ValueError("Fit the missing parts first: " + ", ".join(sorted(missing)))
    _check_contacts(parts)
    block, crank, rod = (parts[role] for role in ("block", "crank", "rod"))
    cam = parts["cam"].profile
    if cam != "stock" and cam not in CAM_PROFILE_PRESETS:
        raise ValueError(f"Unknown cam profile {cam!r}")
    engine = build_from_block(identity, title, get(block.block_family), bore_mm=block.bore_m * 1000,
                              stroke_mm=crank.stroke_m * 1000, cam_profile=CAM_PROFILE_PRESETS.get(cam))
    if abs(engine.architecture.rod_length_m - rod.rod_length_m) > 1e-9:
        raise ValueError("The connecting rod will not retain the block's piston height")
    return engine


class EngineWorkOrder:
    """Office mail, the player's carried parcels, and parts seated on the stand."""

    def __init__(self, stroke_mm=None, cam="stock"):
        self.ticket = uuid4().hex[:12]
        self.catalogue = {}
        self.select_parts(stroke_mm, cam)
        scope = f"engine-workshop/{self.ticket}"
        self.mail = EntityInventory(f"{scope}/mail", "office")
        self.carried = EntityInventory(f"{scope}/carried", "player")
        self.stand = EntityInventory(f"{scope}/stand", "engine-shop")
        self.order_number = 0

    def select_parts(self, stroke_mm, cam):
        self.offers = part_offers(stroke_mm, cam)
        self.catalogue.update(self.offers)

    def order(self, keys):
        number = self.order_number + 1
        self.mail = deliver_order(self.mail, f"{self.ticket}-{number}", dict.fromkeys(keys, 1), catalogue=self.catalogue)
        self.order_number = number

    def collect(self, parcel_id):
        self.mail, self.carried = collect_delivery(self.mail, self.carried, parcel_id)

    def fit(self, parcel_id):
        item = self.carried.item(parcel_id)
        part = self.part_for(item)
        seated = self.fitted
        if part.role in seated:
            raise ValueError(f"The stand already holds a {part.role}")
        missing = [role for role in REQUIRES[part.role] if role not in seated]
        if missing:
            raise ValueError(f"Fit {', '.join(missing)} before {part.role}")
        _check_contacts({**seated, part.role: part})
        stand = self.stand.add(item)
        self.carried = self.carried.remove(parcel_id)
        self.stand = stand

    def unfit(self, role):
        for item in self.stand.items:
            if self.part_for(item).role != role:
                continue
            dependents = [installed for installed in self.fitted if role in REQUIRES[installed]]
            if dependents:
                raise ValueError(f"Remove {', '.join(dependents)} before {role}")
            carried = self.carried.add(item)
            self.stand = self.stand.remove(item.identity)
            self.carried = carried
            return
        raise ValueError(f"The stand does not hold a {role}")

    def part_for(self, item):
        return self.catalogue[dict(item.properties)["catalogue_key"]]

    @property
    def fitted(self):
        parts = (self.part_for(item) for item in self.stand.items)
        return {part.role: part for part in parts}

    def manifest(self, title):
        assembled_engine(self.fitted, "workshop-fit", title)
        installed = {}
        for item in self.stand.items:
            props = dict(item.properties)
            part = self.part_for(item)
            installed[part.role] = {"part": asdict(part), "entity": item.entity, "lot": props["lot"]}
        payload = {"schema": "engine-work-order.v1", "title": title, "installed": installed}
        digest = sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        return {**payload, "engine_id": "workshop-" + digest[:20]}


def model_from_manifest(manifest):
    if manifest["schema"] != "engine-work-order.v1":
        raise ValueError("Unsupported engine work order")
    parts = {role: EnginePart(**line["part"]) for role, line in manifest["installed"].items()}
    return assembled_engine(parts, manifest["engine_id"], manifest["title"])


def save_work_order(order: EngineWorkOrder, title: str, destination: Path):
    """Save the fitted lots and export the assembled Engine Sim model."""
    from machine_object_export import write_engine_definition

    manifest = order.manifest(title)
    model = model_from_manifest(manifest)
    folder = Path(destination).resolve() / model.identity
    receipt = folder / "work-order.json"
    if folder.exists():
        if not receipt.is_file() or json.loads(receipt.read_text(encoding="utf-8")) != manifest:
            raise ValueError(f"An unrelated engine build already occupies {folder}")
    else:
        folder.mkdir(parents=True, exist_ok=False)
        receipt.write_text(json.dumps(manifest, allow_nan=False, sort_keys=True) + "\n", encoding="utf-8")
    write_engine_definition(folder / "catalogue", model)
    return model, receipt



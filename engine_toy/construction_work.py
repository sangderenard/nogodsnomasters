"""Authored game work rates for fastening the timber frame of a build sheet."""

from dataclasses import asdict, dataclass
from math import isfinite


@dataclass(frozen=True)
class Fastener:
    label: str
    drive: str
    profile: str
    length_mm: float
    diameter_mm: float
    root_mm: float
    head_mm: float
    profiled_mm: float = 0.
    pitch_mm: float = 0.
    collation: str = ""
    point_mm: float = 0.

    def __post_init__(self):
        sizes = (self.length_mm,self.diameter_mm,self.root_mm,self.head_mm,self.profiled_mm,self.pitch_mm,self.point_mm)
        if not all(isfinite(size) and size>=0 for size in sizes) or not (
                0<self.root_mm<=self.diameter_mm<=self.head_mm and 0<self.length_mm and
                self.profiled_mm+self.point_mm<=self.length_mm):
            raise ValueError("Invalid fastener geometry")
        if self.profile not in {"smooth","ring","helical"} or (self.profile!="smooth" and
                not (self.profiled_mm>0 and self.pitch_mm>0 and self.root_mm<self.diameter_mm)):
            raise ValueError("A ring or helical profile needs its root, pitch and working length")
        if self.drive=="phillips" and self.profile!="helical":
            raise ValueError("A screw driven by turns needs a helical thread")

    def estimate(self, tool, count, entry_thickness_mm, head_standout_mm):
        if tool not in DRIVES:
            raise ValueError("Unknown installation tool")
        acceptable,seconds,wear = DRIVES[tool]
        if self.drive not in acceptable or (tool=="pneumatic" and self.collation!="framing-strip"):
            raise ValueError("The equipped tool does not fit this fastener or feed")
        if not isfinite(head_standout_mm) or head_standout_mm>=self.length_mm:
            raise ValueError("Invalid installed head position")
        penetration = max(0.,self.length_mm-head_standout_mm-entry_thickness_mm)
        travel_m = count*(self.length_mm-head_standout_mm)*.001
        actions = count
        if self.drive=="phillips":
            actions = round(travel_m*1000/self.pitch_mm)
            work = actions*seconds
            damage = actions*wear
        else:
            work = travel_m*seconds
            damage = travel_m*wear
        return {
            "fastening":asdict(self),
            "tool":tool,
            "count":count,
            "entry_thickness_mm":entry_thickness_mm,
            "head_standout_mm":head_standout_mm,
            "engagement_mm":penetration,
            "profile_engagement_mm":max(0.,min(penetration-self.point_mm,self.profiled_mm)),
            "profile_depth_mm":(self.diameter_mm-self.root_mm)*.5,
            "work_seconds":7*3600+round(work),
            "tool_wear":round(damage),
        }


# Authored simulation rates. Impact tools use driven travel, while a hand driver
# uses turns calculated from the selected pitch. These belong to the shop job,
# separate from the load-bearing test results on the resulting connection.
DRIVES = {
    "hammer": (("impact",),800,40),
    "pneumatic": (("impact",),140,18),
    "phillips": (("phillips",),18,.45),
}

FAILURE_MODES = ("withdrawal","lateral","head_pull_through","wood_splitting","adhesive_shear")


def test_loads(demands_n, design_resistances_n):
    """Compare supplied design resistances with like-for-like demands."""
    ratios,unrated,exceeded = {},[],[]
    for mode,demand in demands_n.items():
        if mode not in FAILURE_MODES or not isfinite(demand) or demand<0:
            raise ValueError("Invalid fastener failure-test demand")
        resistance = design_resistances_n.get(mode)
        if resistance is None:
            unrated.append(mode)
        elif not isfinite(resistance) or resistance<0:
            raise ValueError("Expected a nonnegative design resistance")
        else:
            ratios[mode] = demand/resistance if resistance else (None if demand else 0.)
            if demand>resistance:
                exceeded.append(mode)
    return {"ratios":ratios,"unrated":unrated,"exceeded":exceeded}


FRAMING = {
    "framing-nail-75": Fastener("75 mm framing nails","impact","smooth",75,3.3,3.3,7.5,
                              collation="framing-strip"),
    "framing-ring-nail-75": Fastener("75 mm ring-shank nails","impact","ring",75,3.3,2.9,7.5,
                                   profiled_mm=50,pitch_mm=1.2,collation="framing-strip"),
    "wood-screw-50": Fastener("50 mm wood screws","phillips","helical",50,4.5,3.1,8.5,32,2.2),
    "wood-screw-80": Fastener("80 mm wood screws","phillips","helical",80,4.5,3.1,8.5,52,2.2),
}
DEFAULT_FRAMING = "framing-nail-75"


@dataclass(frozen=True)
class JointTreatment:
    clamped: bool = False
    glued: bool = False
    adhesive: str = ""
    clamp_pressure_pa: float = 0.
    cure_seconds: float = 0.

    def __post_init__(self):
        if not all(isfinite(value) and value>=0 for value in (self.clamp_pressure_pa,self.cure_seconds)):
            raise ValueError("Invalid joint pressure or cure time")
        if (not self.clamped and self.clamp_pressure_pa) or (
                not self.glued and (self.adhesive or self.cure_seconds)):
            raise ValueError("Joint treatment readings require the corresponding treatment")

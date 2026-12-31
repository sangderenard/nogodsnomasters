"""python -m creature out.glb [--seed 7] [--mode everyday] [--lock hairstyle="Messy bun"] [--from other.glb]"""
import argparse

from . import Creature

parser = argparse.ArgumentParser(prog="creature", description="Draw a look, pose it and write a character file.")
parser.add_argument("out", help=".glb or .vrm")
parser.add_argument("--seed", type=int)
parser.add_argument("--mode", choices=("everyday", "editorial"))
parser.add_argument("--lock", action="append", default=[], metavar="CATEGORY=OPTION")
parser.add_argument("--from", dest="source", help="start from a humanoid .glb or .vrm instead of a drawn look")
parser.add_argument("--pose")
a = parser.parse_args()
c = Creature.load(a.source) if a.source else Creature(seed=a.seed, mode=a.mode, locks=dict(x.split("=", 1) for x in a.lock))
if a.pose:
    c.pose(a.pose)
c.save(a.out)
print(c.concept() if c.look else f"{len(c.stands_for)} bones recognised")

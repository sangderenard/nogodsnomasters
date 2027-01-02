#!/bin/sh
# Everything a board needs, into build/gradient. Needs what export.py needs (TURING, CREATURES, WORKSPACE, PY), its output in build/, and EXAMPLES: the folder
# creature/motion_examples.py wrote. About four minutes an animal; the reverse chips go one at a time, for their memory.
set -e; cd "$(dirname "$0")/.."; mkdir -p build/gradient/meshes build/gradient/brains; cp -u build/creatures.bin build/creatures.txt build/gradient/meshes/; cp -u build/SDL3.dll build/gradient/; cd build/gradient; G=../../gradient; ${PY:=python} -B -W ignore $G/adam.py > adam.log 2>&1
for a in ${*:-Dog Hen Horse Cat}; do $PY -B -W ignore $G/forces.py $a > forces_$a.log 2>&1 & for w in loss ahead; do $PY -B -W ignore $G/card.py $a $w > card_${a}_$w.log 2>&1 & done; wait; $PY -B -W ignore $G/card.py $a back > card_${a}_back.log 2>&1; done
$PY -B -W ignore $G/board.py; grep -hE "baked|off|OFF" card_*.log

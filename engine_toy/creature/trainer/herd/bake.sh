#!/bin/sh
# Everything the window needs, into build/herd: the poses, their forces, the chips and the board. Needs TURING, CREATURES, WORKSPACE and PY, as export.py does.
# About ten minutes. `bake.sh chips` or `bake.sh poses` does only that part, and then the board.
set -e; cd "$(dirname "$0")/.."; mkdir -p build/herd/brains; cd build/herd; H=../../herd; export PYTHONPATH=../../gradient; : ${PY:=python}; export PY H; $PY -B -W ignore $H/kin.py > kin.log 2>&1
each() { echo "Dog Horse Hen Person Theropod Frog Lizard Elephant Bear Hare Cartoon-fox Cartoon-hare" | tr ' ' '\n' | xargs -P ${HANDS:-7} -I{} sh -c "\$PY -B -W ignore \$H/$1.py {} > $1_{}.log 2>&1"; }
if [ "$1" != chips ]; then each library; each forces; fi
if [ "$1" != poses ]; then for w in pose loss ahead; do $PY -B -W ignore $H/card.py $w > card_$w.log 2>&1 & done; $PY -B -W ignore $H/adam.py > adam.log 2>&1; wait; $PY -B -W ignore $H/card.py back > card_back.log 2>&1; fi
$PY -B -W ignore $H/board.py; grep -hE "baked|off |OFF|unpaid" card_*.log adam.log forces_*.log

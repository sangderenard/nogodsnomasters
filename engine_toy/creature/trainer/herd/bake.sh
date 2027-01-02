#!/bin/sh
# Everything the window needs, into build/herd: the poses, their forces, the chips and the board. Needs TURING, CREATURES, WORKSPACE and PY, as export.py does.
# About ten minutes. `bake.sh chips` or `bake.sh poses` does only that part, and then the board.
# Eigen multiplies the chips' matrices (Turing's work contract `eigen`): a whole try took about half the time. TURING_WORK_CONTRACT=develop leaves it out.
: ${TURING_WORK_CONTRACT:=eigen}; : ${TURING_EIGEN_INCLUDE:=$WORKSPACE/turing/build/third_party/eigen-master}; export TURING_WORK_CONTRACT TURING_EIGEN_INCLUDE
set -e; cd "$(dirname "$0")/.."; mkdir -p build/herd/brains; cd build/herd; H=../../herd; export PYTHONPATH="../../herd;../../gradient"; : ${PY:=python}; export PY H; $PY -B -W ignore $H/kin.py > kin.log 2>&1
each() { echo "Dog Horse Hen Person Theropod Frog Lizard Elephant Bear Hare Cartoon-fox Cartoon-hare" | tr ' ' '\n' | xargs -P ${HANDS:-7} -I{} sh -c "\$PY -B -W ignore \$H/$1.py {} > $1_{}.log 2>&1"; }
if [ "$1" != chips ]; then each library; each forces; fi
if [ "$1" != poses ]; then for w in pose loss mind swing; do $PY -B -W ignore $H/card.py $w > card_$w.log 2>&1 & done; $PY -B -W ignore $H/adam.py > adam.log 2>&1; wait; for w in will move "mind back"; do $PY -B -W ignore $H/card.py $w > card_$(echo $w | tr " " _).log 2>&1 & done; wait
  for w in will move; do $PY -B -W ignore $H/card.py $w back > card_${w}_back.log 2>&1 & done; wait; fi
if [ "$1" != poses ]; then for w in linear layers gru attention rhythm evolved; do echo "mind net=$w"; [ $w = evolved ] || { echo "mind back net=$w"; echo "adam net=$w"; }; done |      # the other network cards (nets.py), two at a time
  xargs -P 2 -I{} sh -c 'j="{}"; n=${j##*=}; case "$j" in adam*) $PY -B -W ignore $H/adam.py net=$n > adam_$n.log 2>&1;; *back*) $PY -B -W ignore $H/card.py mind back net=$n > card_mind_${n}_back.log 2>&1;; *) $PY -B -W ignore $H/card.py mind net=$n > card_mind_$n.log 2>&1;; esac'; fi
$PY -B -W ignore $H/board.py; grep -hE "baked|off |OFF|unpaid" card_*.log adam*.log forces_*.log

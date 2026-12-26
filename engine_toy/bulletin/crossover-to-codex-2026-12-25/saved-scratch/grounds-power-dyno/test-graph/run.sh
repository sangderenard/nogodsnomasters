#!/bin/bash
# Runs a program made by build.ps1 (Git Bash). The first run in a new work folder builds the rows it needs into <work>/lib, one by one,
# for ten minutes or more. If it is stopped by the time limit (LIMIT, seconds), run it again: finished rows are kept.
# One run at a time in a work folder: two would build the same row into the same file, and they share their ports.
#   run.sh <work folder> keys <0..3>     run.sh <work folder> keys 4 <Nodus checkout>      (4: with a head and its carried page)
#   run.sh <work folder> visit <1|2> <Nodus checkout>                                    (1: at a wall, 2: in the garden)
#   run.sh <work folder> rockers [file to save to and load again]
W=$(cd "$1" && pwd -W); U=$(cd "$1" && pwd); P=$2; A=$3; T=$4; G=F:/nogodsnomasters/studio-game; PACKAGE=${PACKAGE:-$G/lit-full-house/game}
export PATH="$PATH:/f/nogodsnomasters/studio-game/build-next/Release"; HERE=$(cd "$(dirname "$0")" && pwd); cd "$U/press" || exit 1; LOG=$P${A:+_$(basename "$A")}.log
[ -n "$T" ] && { python -B "$HERE/listen.py" "$T/tools" > "listen_$A.txt" 2>&1 & }
case $P in
 keys)    timeout ${LIMIT:-2400} ./keys.exe     $PACKAGE $W/lib 1.5 $A ${T:+head} > $LOG 2>&1;;
 visit)   timeout ${LIMIT:-2400} ./visit.exe    $PACKAGE $W/lib 1.5 $A > $LOG 2>&1;;
 rockers) timeout ${LIMIT:-2400} ./rockers.exe  $PACKAGE $W/lib $A > $LOG 2>&1;;
esac
echo "exit $?" >> $LOG; wait
grep -a '^PASS\|^FAIL\|^REFUSED\|^wrong\|^exit\|^laid\|^circuit\|^TV\|^paddles\|^no table\|doubled\|refused' $LOG | cut -c1-260
echo "whole log: $W/press/$LOG"; [ -n "$T" ] && cut -c1-240 "listen_$A.txt"; true

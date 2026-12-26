#!/usr/bin/env bash
# A full lay from the current sources: next-lay.sh <label> [export|same]
#   export: write the property again first (needed when engine_toy's rooms, machines or studio changed; about 10 minutes).
#           Without it the package is made from the property written last time.
#   same:   only Nodus changed: lay the package that is already there (about 3 minutes instead of 5).
# Order: property, stop the house, package, the Room Edit chip put back, lay, start. Visitors see "the house is down" meanwhile.
# Every step stops the script when it fails; the house's last save stays where it is.
T=$(dirname "$(readlink -f "$0")"); LABEL=${1:?a label for the logs, such as vine5}; G=/f/nogodsnomasters/studio-game
mkdir -p /f/scratch; date +%T
if [ "$2" = export ]; then bash "$T/export-only.sh" || { echo "EXPORT FAILED, nothing was stopped"; exit 1; }; fi
bash "$T/stop.sh" || exit 1
if [ "$2" != same ]; then
bash "$T/package-only.sh" | tee /f/scratch/package.txt; grep -q 'package rc=0' /f/scratch/package.txt || { echo "PACKAGE FAILED, the house is down: start the old one with up.ps1"; exit 1; }
# A new package loses the chips compiled by hand: the Room Edit card's product goes back in before the lay.
CHIP=$G/lit-plant-house/game/workbench/chips/clinical_lab/resident_rack/edit_clearance/edit-clearance.clearance/edit-card/room_edit
if [ -d $G/inputs/room-edit-chip/product ]; then mkdir -p "$CHIP" && cp -r $G/inputs/room-edit-chip/product "$CHIP/" && echo "Room Edit chip in place"; else echo "NO ROOM EDIT CHIP: walls will not move"; fi
fi
bash "$T/lay-full.sh" > /f/scratch/lay.txt 2>&1; cut -c1-260 /f/scratch/lay.txt
grep -q 'lay rc=0' /f/scratch/lay.txt || { echo "LAY FAILED, the house is down: start the old save with up.ps1"; exit 1; }
grep -a 'no chip in its socket\|cannot adopt' $G/logs/house-lay.log | cut -c1-200
pwsh -NoProfile -File "$(cygpath -w "$T/up.ps1")" -Label "$LABEL" < /dev/null > /f/scratch/up.txt 2>&1; tail -4 /f/scratch/up.txt; date +%T

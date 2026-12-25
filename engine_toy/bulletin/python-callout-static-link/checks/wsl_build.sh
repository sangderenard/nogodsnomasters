#!/bin/bash
# usage: wsl_build.sh FORM_NAME [extra contract_build.py arguments]
# Builds one node library through the call-out contract inside WSL, two-minute limit.
S=/mnt/c/Users/alber/AppData/Local/Temp/claude/s/665465805327/scratchpad/contract
T=/mnt/c/dev/Powershell/turing
form=$1; shift
cd $T || exit 1
rm -rf ~/callout-link/$form
start=$(date +%s.%N)
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$T timeout 120 ~/callout-link/venv/bin/python -u $S/contract_build.py ~/callout-link/$form --library "$@" > ~/callout-link/$form.log 2>&1
echo "exit=$? wall=$(echo "$(date +%s.%N) - $start" | bc) s"
grep -v '^\[compiler\]\|RuntimeWarning\|_nodus_arena\|source-evidence' ~/callout-link/$form.log | tail -60

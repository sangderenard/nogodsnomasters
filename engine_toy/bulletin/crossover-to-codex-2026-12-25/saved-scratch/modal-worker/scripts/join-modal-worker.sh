#!/usr/bin/env bash
# The CPU worker on Modal, joined to the running house. IT COSTS MONEY (about 13 cents an hour) and builds the image when
# the Nodus commit is new. Ask the owner first. It ends by itself after the seconds given (at most 3300).
#   bash join-modal-worker.sh <seconds> [--jobs-cable modalwork]
# Needs a Modal client; make it once (this downloads the package `modal`):
#   python -m venv F:/scratch/modal/venv && F:/scratch/modal/venv/Scripts/python.exe -m pip install modal==1.7.1
# The login is the one in the user's home folder. The broker's key is only read here, never sent.
set -u
W=${NODUS:-F:/nogodsnomasters/nodus}                    # the checkout whose HEAD is built and run there
V=${MODAL_VENV:-F:/scratch/modal/venv}
KEY=${BROKER_KEY:-C:/Users/alber/.nodus/links/work.key}
LOG=${LOG:-F:/scratch/modal/join.log}
[ "${1:-0}" -ge 30 ] && [ "$1" -le 3300 ] || { echo "seconds, 30 to 3300"; exit 2; }
mkdir -p F:/scratch/modal/tmp
export TMP=F:/scratch/modal/tmp TEMP=F:/scratch/modal/tmp PYTHONUTF8=1 PYTHONIOENCODING=utf-8
LAWS=F:/scratch/modal/laws; mkdir -p "$LAWS"              # the image takes this whole folder: only the law and its record
cp F:/nogodsnomasters/turing/build/nodus_laws/linux-amd64/light_sum.so F:/nogodsnomasters/turing/build/nodus_laws/linux-amd64/light_sum.program.json "$LAWS/" || exit 1
export NODUS_MODAL_LAWS=$LAWS
"$V/Scripts/modal.exe" run "$W/tools/modal/nodus_worker.py::join" --broker stichka.duckdns.org:47710 --prefix nodus-modal \
  --key-file "$KEY" --turing-root F:/nogodsnomasters/turing --rows-cable modalrows --view Home --seconds "$1" "${@:2}" > "$LOG" 2>&1
echo "join exit $?, log $LOG"
"$V/Scripts/modal.exe" container list --json            # [] : nothing is running

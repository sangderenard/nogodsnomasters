# bash join-house.sh <seconds> : the CPU worker at the house's first link set, with the law library in its image
S="C:/Users/alber/AppData/Local/Temp/claude/s/193172788856/scratchpad"; W="C:/dev/Powershell/srv/state/content/checkouts/17/nodus/claude__modal-worker"
export TMP="$S/tmp" TEMP="$S/tmp" PYTHONUTF8=1 PYTHONIOENCODING=utf-8 NODUS_MODAL_LAWS="C:/Users/alber/AppData/Local/Temp/claude/s/193172788856/scratchpad/laws"
cd "$S" && ./modal-venv/Scripts/modal.exe run "$W/tools/modal/nodus_worker.py::join" --broker stichka.duckdns.org:47710 --prefix nodus-modal2 --key-file C:/Users/alber/.nodus/links/work.key --turing-root C:/dev/Powershell/turing --rows-cable modal2rows --view Home --seconds "$1" "${@:2}" > join-second.log 2>&1; echo "join exit $?"

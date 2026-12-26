S="C:/Users/alber/AppData/Local/Temp/claude/s/193172788856/scratchpad"; W="C:/dev/Powershell/srv/state/content/checkouts/17/nodus/claude__modal-worker"; PY="$S/modal-venv/Scripts/python.exe"
export TMP="$S/tmp" TEMP="$S/tmp" PYTHONUTF8=1 PYTHONIOENCODING=utf-8
J="$S/modal-venv/Scripts/modal.exe run $W/tools/modal/nodus_worker.py::join --broker stichka.duckdns.org:47710 --key-file C:/Users/alber/.nodus/links/work.key --turing-root C:/dev/Powershell/turing"
for i in $(seq 1 150); do grep -aq "waiting at the broker\|Stopping app" "$S/tests-run6.log" && break; sleep 5; done
cd "$S"
( $J --prefix nodus-nobody --seconds 20 > join-nobody.log 2>&1; echo "nobody join exit $?" ) &
( $J --prefix nodus-standin --rows-cable modalrows --view Home --seconds 170 > join-redial.log 2>&1; echo "redial join exit $?" ) &
( "$PY" standin/standin.py nodus-standin 75 > standin-a.log 2>&1; echo "home end stopped $(date +%T)"; sleep 5; "$PY" standin/standin.py nodus-standin 110 > standin-b.log 2>&1 ) &
wait

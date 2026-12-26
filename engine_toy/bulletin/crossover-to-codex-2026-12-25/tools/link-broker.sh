#!/usr/bin/env bash
# The UDP meeting place Oracle and Modal dial. It ends whenever Meowdoku restarts (`stm restart`) and must be started again
# by hand. Runs until stopped; start it as a long-running background process, never twice (check port 47710 first).
S=${BROKER_STATE:-/c/Users/alber/.nodus/link-broker}; mkdir -p "$S"
netstat -ano | grep -qE 'UDP .*:47710 ' && { echo "a broker already holds port 47710"; exit 0; }
for i in $(seq 1 30); do netstat -ano | grep -q '127.0.0.1:47699 .*LISTEN' && break; sleep 2; done
cd /c/dev/Powershell/turing/examples/meowdoku && exec /c/dev/Powershell/srv/python/python.exe link_broker.py --state-dir "$(cygpath -m "$S")" --port 47710

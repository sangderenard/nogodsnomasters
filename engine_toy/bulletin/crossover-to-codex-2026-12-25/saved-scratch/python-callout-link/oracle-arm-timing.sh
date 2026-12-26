#!/bin/bash
# Times one Python call-out node on Oracle's ARM machine, Python-calling against statically linked.
# usage: bash oracle-arm-timing.sh      (as user ubuntu, in ~/python-callout-timing, with the kit in ./kit)
# Installs nothing and uses no sudo. gfortran is not installed there, so Ubuntu's own packages of it are downloaded
# and unpacked under ./tools. Everything is written below the folder it is started in. Lowest priority, one core.
set -e
W=$PWD; M=$(uname -m)-linux-gnu; CORE=${CORE:-3}
case $W in /srv*|/) echo "start this in a folder of your own, not $W"; exit 1;; esac
[ -f kit/time_forms.sh ] || { echo "missing $W/kit"; exit 1; }
echo "load before: $(cut -d' ' -f1-3 /proc/loadavg)"
if [ ! -x tools/usr/libexec/gcc/$M/13/f951 ]; then
  mkdir -p debs tools
  (cd debs && nice -n 19 apt-get download gfortran-13-${M//_/-} libgfortran-13-dev libgfortran5)
  for d in debs/*.deb; do nice -n 19 dpkg-deb -x "$d" tools; done
fi
ln -sf $M-gfortran-13 tools/usr/bin/gfortran
export PATH=$W/tools/usr/bin:/usr/bin:/bin
export COMPILER_PATH=/usr/libexec/gcc/$M/13
export LIBRARY_PATH=$W/tools/usr/lib/gcc/$M/13:$W/tools/usr/lib/$M:/usr/lib/gcc/$M/13
gfortran --version | head -1
nice -n 19 ionice -c 3 taskset -c $CORE timeout 300 bash kit/time_forms.sh kit/callout_node.c kit/callout_node.f90 work
echo "load after: $(cut -d' ' -f1-3 /proc/loadavg)"
for f in dyn static; do echo "$f needs: $(objdump -p work/$f/callout_node.so | awk '/NEEDED/{printf $2" "}')"; done

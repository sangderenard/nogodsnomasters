# The held files set aside, then the core, the host, the house tools and the copy test.
export TMP='F:\scratch\tmp' TEMP='F:\scratch\tmp'; cd /f/nogodsnomasters/studio-game; R=build-next/Release; now=$(date +%H%M%S)
for f in $R/*.dll $R/frontend_shell.exe; do case $f in *.running-*) continue;; esac; ( exec 3>>"$f" ) 2>/dev/null || { mv "$f" "${f%.*}.running-$now.${f##*.}" && cp "${f%.*}.running-$now.${f##*.}" "$f"; }; done
cmake --build build-next --config Release --target ${*:-nodus_headless frontend_shell nodus_house_build nodus_house_load instance_copy_test} -- -m -v:m -nologo > logs/core-build.log 2>&1; r=$?
grep -E ' error |: error|fatal' logs/core-build.log | sort -u | head -12 | cut -c1-260; echo "build rc=$r $(date +%T)"
exit $r

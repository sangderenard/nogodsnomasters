export TMP='F:\scratch\tmp' TEMP='F:\scratch\tmp' NODUS_PORT_SHIFT=3000; cd /f/nogodsnomasters/studio-game; G=lit-full-house/game; R=build-next/Release; W=F:/nogodsnomasters; C=studio-house-full-native.canvas
SECONDS=0; $R/nodus_house_build.exe $W/studio-game/$G/studio-property.sdl.txt $W/studio-game/$G $W/nodus/module_library $W/studio-game/actor-house/$C --network-head > logs/full-lay.log 2>&1; r=$?; echo "lay rc=$r in ${SECONDS}s"
grep -av DEBUG logs/full-lay.log | grep -a 'house build\|refused\|did not build\|error C\|error LNK\|LoadLibrary' | tail -10 | cut -c1-260; [ $r = 0 ] || exit 1
SECONDS=0; timeout 300 $R/nodus_house_load.exe $W/studio-game/actor-house/$C > logs/full-load.log 2>&1; echo "load rc=$? in ${SECONDS}s"; grep -a 'goes without\|no registered\|unresolved\|Error\|threw' logs/full-load.log | cut -c1-200 | sort -u | head -8
ls -la -d actor-house/studio-house-full* actor-house/native-head/studio-house-full* | cut -c25-

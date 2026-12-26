# rb.sh ROW.pyabi [options]: nodus_row_build with the folders it needs. Run it in Git Bash. It compiles: ask first.
R=C:/dev/Powershell; B=/c/dev/Powershell/studio-game
export PATH="$B/build-next/Release:$B/inputs/vcpkg/x64-windows/bin:$PATH" PYTHONPATH="$R/engine_toy"
exec "$B/build-next/Release/nodus_row_build.exe" "$@"

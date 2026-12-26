# -File build.ps1 -src <your nodus checkout> -out <your build folder>; forward slashes, no spaces
param([Parameter(Mandatory)][string]$src, [Parameter(Mandatory)][string]$out)
# Configures and builds the timing checkout in its own tree.
# The shared vcpkg folder is only read: VCPKG_MANIFEST_INSTALL is off, or configuring would install into it.
$ErrorActionPreference = 'Stop'
$game = 'C:/dev/Powershell/studio-game'; $main = 'C:/dev/Powershell/nodus'
New-Item -ItemType Directory -Force F:/scratch/tmp | Out-Null
$env:TMP = $env:TEMP = 'F:\scratch\tmp'
$free = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB
if ($free -lt 8) { throw "only $([math]::Round($free,1)) GB of memory free: wait, and tell the coordinator" }
cmake -S $src -B $out -G 'Visual Studio 17 2022' -A x64 `
  "-DCMAKE_TOOLCHAIN_FILE=C:/vcpkg/scripts/buildsystems/vcpkg.cmake" "-DVCPKG_TARGET_TRIPLET=x64-windows" `
  "-DVCPKG_INSTALLED_DIR=$game/inputs/vcpkg" "-DVCPKG_MANIFEST_INSTALL=OFF" "-DCMAKE_PREFIX_PATH=$game/inputs/vcpkg/x64-windows" `
  "-DNODUS_ENABLE_TORCH=OFF" "-DNODUS_NO_DEPS=ON" "-DNODUS_FAST_GL=ON" "-DENABLE_EIGEN_SIM=OFF" `
  "-DNODUS_OPENSSL_ROOT=$main/dev_bundle/deps/openssl-4.0.3" "-DEigen3_DIR=C:/dev/Powershell/fftfree/build/_deps/eigen-build" `
  "-DNODUS_PYTHON_EXECUTABLE=C:/Users/alber/AppData/Local/Programs/Python/Python311/python.exe" "-DCMAKE_INSTALL_PREFIX=$out/install"
if ($LASTEXITCODE) { throw 'configure failed' }
# No output may point into the main nodus folder or studio-game.
Select-String "$out/CMakeCache.txt" -Pattern '(BINARY_DIR|SOURCE_DIR|HOME_DIRECTORY|INSTALL_PREFIX|OUTPUT|TOOL_BIN)[^=]*=.*(studio-game|Powershell/nodus)' |
  ForEach-Object { throw "an output points outside: $($_.Line)" }
cmake --build $out --config Release --target mock_network_test sound_network_test graph_solver_test edge_meter_test canvas_timing_snapshot_packet_test graph_solver_test graph_view_row_test nodus_headless_runtime_test canvas_row_test bench_rack_test fuse_test -- /m:4 /p:CL_MPCount=1

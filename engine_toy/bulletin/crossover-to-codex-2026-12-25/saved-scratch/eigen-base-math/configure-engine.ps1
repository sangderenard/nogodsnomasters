# Configures a Nodus checkout in a build tree of its own: -Source <checkout> -Work <scratch folder>, both with /.
param([Parameter(Mandatory)][string]$Source, [Parameter(Mandatory)][string]$Work)
$ErrorActionPreference = 'Stop'
$src = $Source
$out = "$Work/build-engine"
$game = 'C:/dev/Powershell/studio-game'; $main = 'C:/dev/Powershell/nodus'
New-Item -ItemType Directory -Force "$Work/tmp" | Out-Null
$env:TMP = $env:TEMP = "$Work/tmp"
cmake -S $src -B $out -G 'Visual Studio 17 2022' -A x64 `
  "-DCMAKE_TOOLCHAIN_FILE=C:/vcpkg/scripts/buildsystems/vcpkg.cmake" "-DVCPKG_TARGET_TRIPLET=x64-windows" `
  "-DVCPKG_INSTALLED_DIR=$game/inputs/vcpkg" "-DVCPKG_MANIFEST_INSTALL=OFF" "-DCMAKE_PREFIX_PATH=$game/inputs/vcpkg/x64-windows" `
  "-DNODUS_ENABLE_TORCH=OFF" "-DNODUS_NO_DEPS=ON" "-DNODUS_FAST_GL=ON" "-DENABLE_EIGEN_SIM=OFF" `
  "-DNODUS_OPENSSL_ROOT=$main/dev_bundle/deps/openssl-4.0.3" "-DEigen3_DIR=C:/dev/Powershell/fftfree/build/_deps/eigen-build" `
  "-DNODUS_PYTHON_EXECUTABLE=C:/Users/alber/AppData/Local/Programs/Python/Python311/python.exe" "-DCMAKE_INSTALL_PREFIX=$out/install"
if ($LASTEXITCODE) { throw 'configure failed' }
Select-String "$out/CMakeCache.txt" -Pattern '(BINARY_DIR|SOURCE_DIR|HOME_DIRECTORY|INSTALL_PREFIX|OUTPUT|TOOL_BIN)[^=]*=.*(studio-game|Powershell/nodus)' |
  ForEach-Object { throw "an output points outside: $($_.Line)" }

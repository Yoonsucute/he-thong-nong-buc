# vosk_flutter_fixed 0.1.4 declares its web file as "lib/src/..." instead of
# "src/...", so Flutter imports lib/lib/src/... and every web build fails.
# Add a one-line forwarding file at that path in the pub cache. Android is not affected.
$ErrorActionPreference = 'Stop'
$config = Join-Path (Split-Path -Parent $PSScriptRoot) '.dart_tool\package_config.json'
$package = (Get-Content -LiteralPath $config -Raw -Encoding UTF8 | ConvertFrom-Json).packages |
    Where-Object { $_.name -eq 'vosk_flutter_fixed' }
if (-not $package) { exit 0 }
$root = ([Uri]$package.rootUri).LocalPath
if (-not (Select-String -LiteralPath (Join-Path $root 'pubspec.yaml') -Pattern 'fileName: lib/src/' -SimpleMatch -Quiet)) { exit 0 }
$shim = Join-Path $root 'lib\lib\src\vosk_flutter_web.dart'
if (Test-Path -LiteralPath $shim) { exit 0 }
New-Item -ItemType Directory -Force (Split-Path -Parent $shim) | Out-Null
[IO.File]::WriteAllText($shim, "export 'package:vosk_flutter_fixed/src/vosk_flutter_web.dart';`n")
Write-Host 'Da va goi vosk_flutter_fixed cho ban web.'

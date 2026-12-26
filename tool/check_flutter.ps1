param(
    [ValidateSet('test', 'web-location-test', 'web', 'apk', 'release-apk', 'ui-apk', 'format', 'preview', 'map-preview')]
    [string]$Task = 'test'
)

$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$previousDirectory = Get-Location
$aliasDrive = $null
$flutterCommand = 'C:\sr\Flutter\flutter\bin\flutter.bat'
try {
    # Flutter's generated test listener does not escape apostrophes in paths.
    # Use a temporary drive alias without changing or copying the project.
    foreach ($letter in @('Z', 'Y', 'X', 'W', 'V')) {
        if (-not (Test-Path -LiteralPath "${letter}:\")) {
            $aliasDrive = "${letter}:"
            break
        }
    }
    if (-not $aliasDrive) { throw 'No available drive letter for Flutter checks.' }
    & subst.exe $aliasDrive $projectDirectory
    if ($LASTEXITCODE -ne 0) { throw 'Could not create temporary Flutter drive alias.' }
    Set-Location -LiteralPath "$aliasDrive\"
    if ($Task -in 'web', 'web-location-test') { & (Join-Path $PSScriptRoot 'va_vosk_web.ps1') }
    switch ($Task) {
        'test' { & $flutterCommand test --no-pub }
        'web-location-test' { & $flutterCommand test --no-pub --platform chrome test/location_web.dart }
        # CanvasKit đóng gói kèm bản build, không phải tải từ CDN khi mở app.
        'web' {
            & $flutterCommand build web --release --no-pub --no-web-resources-cdn --no-wasm-dry-run
            # Bộ nhớ đệm build cũ có thể bỏ sót plugin web (micro, giọng đọc):
            # bản web thiếu nhận dạng giọng nói thì xóa bộ nhớ đệm, build lại.
            if ($LASTEXITCODE -eq 0 -and (
                -not (Select-String -LiteralPath 'build\web\main.dart.js' -Pattern 'webkitSpeechRecognition' -SimpleMatch -Quiet) -or
                -not (Test-Path -LiteralPath 'build\web\assets\FontManifest.json') -or
                -not (Test-Path -LiteralPath 'build\web\assets\fonts\MaterialIcons-Regular.otf')
            )) {
                Write-Host 'Ban web thieu plugin hoac font icon: xoa .dart_tool\flutter_build va build lai.'
                Remove-Item -Recurse -Force '.dart_tool\flutter_build'
                & $flutterCommand build web --release --no-pub --no-web-resources-cdn --no-wasm-dry-run
            }
        }
        'apk' { & $flutterCommand build apk --debug --no-pub }
        'release-apk' { & $flutterCommand build apk --release --no-pub }
        'ui-apk' { & $flutterCommand build apk --debug --no-pub -t tool/ui_preview.dart }
        'format' { & 'C:\sr\Flutter\flutter\bin\cache\dart-sdk\bin\dart.exe' format lib test }
        'preview' { & $flutterCommand test --no-pub --dart-define=CAPTURE_PREVIEWS=true test/mobile_preview_test.dart }
        'map-preview' { & $flutterCommand test --no-pub --dart-define=CAPTURE_ISLAND_MAPS=true test/island_map_test.dart }
    }
    $taskExit = $LASTEXITCODE
} finally {
    Set-Location -LiteralPath $previousDirectory.Path
    if ($aliasDrive) { & subst.exe $aliasDrive /D }
}
exit $taskExit

@echo off
cd /d "%~dp0"
echo === Build APK voi link ngrok co dinh ===
rem Duong dan co dau nhay ' (Due'bass) lam Gradle loi, nen build qua o dia ao.
set "DRV="
if exist Z:\pubspec.yaml set "DRV=Z:"
if not defined DRV if not exist Y:\ (subst Y: "%~dp0." & set "DRV=Y:")
if not defined DRV (echo Khong tao duoc o dia ao. & pause & exit /b 1)
cd /d %DRV%\
echo Dung cac Gradle daemon cu de giai phong RAM...
call android\gradlew.bat -p android --stop >nul 2>&1
echo Tim dia chi IP Wi-Fi cua may tinh...
set "LANIP="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "$c = Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -ne $null -and $_.NetAdapter.Status -eq 'Up' }; ($c | Where-Object { $_.InterfaceAlias -match 'Wi-Fi|Wireless|WLAN' } | Select-Object -First 1).IPv4Address.IPAddress; if (-not ($c | Where-Object { $_.InterfaceAlias -match 'Wi-Fi|Wireless|WLAN' })) { ($c | Where-Object { $_.InterfaceAlias -notmatch 'ZeroTier|vEthernet|WSL|VMware|VirtualBox|Tailscale' } | Select-Object -First 1).IPv4Address.IPAddress }"`) do set "LANIP=%%i"
if not defined LANIP (echo Khong tim thay IP Wi-Fi. & pause & exit /b 1)
echo IP may tinh: %LANIP%  (app thu Wi-Fi truoc, khong duoc thi dung ngrok)
echo Dang build tai %DRV%\ ...
call flutter build apk --release --dart-define=API_BASE_URL=http://%LANIP%:5000 --dart-define=API_FALLBACK_URL=https://epiphloedal-lovably-charise.ngrok-free.dev > "%~dp0build_apk.log" 2>&1
set "KQ=%errorlevel%"
type "%~dp0build_apk.log"
echo.
if "%KQ%"=="0" (echo === BUILD THANH CONG: build\app\outputs\flutter-apk\app-release.apk ===) else (echo === BUILD LOI - gui anh man hinh nay cho Claude ===)
pause
exit /b %KQ%

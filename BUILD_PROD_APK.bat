@echo off
cd /d "%~dp0"
echo === Build APK Android goi thang Backend 24/24 (tu bat ky dau qua 4G/5G/Wi-Fi) ===
set "API_URL=%~1"
if "%API_URL%"=="" (
  set /p API_URL=Nhap URL Backend 24/24 [mac dinh https://epiphloedal-lovably-charise.ngrok-free.dev]: 
)
if "%API_URL%"=="" set "API_URL=https://epiphloedal-lovably-charise.ngrok-free.dev"

set "DRV="
if exist Z:\pubspec.yaml set "DRV=Z:"
if not defined DRV if not exist Y:\ (subst Y: "%~dp0." & set "DRV=Y:")
if not defined DRV (echo Khong tao duoc o dia ao. & pause & exit /b 1)
cd /d %DRV%\
call android\gradlew.bat -p android --stop >nul 2>&1
echo Dang build APK tro ve: %API_URL% ...
call flutter build apk --release --dart-define=API_BASE_URL=%API_URL% > "%~dp0build_apk.log" 2>&1
set "KQ=%errorlevel%"
type "%~dp0build_apk.log"
echo.
if "%KQ%"=="0" (echo === BUILD THANH CONG: build\app\outputs\flutter-apk\app-release.apk ===) else (echo === BUILD LOI ===)
pause
exit /b %KQ%

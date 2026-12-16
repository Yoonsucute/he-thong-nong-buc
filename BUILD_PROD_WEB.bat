@echo off
cd /d "%~dp0"
echo === Build Flutter Web (static) goi thang Backend 24/24 ===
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
echo Dang build Flutter Web tro ve: %API_URL% ...
call flutter build web --release --dart-define=API_BASE_URL=%API_URL%
set "KQ=%errorlevel%"
echo.
if "%KQ%"=="0" (echo === BUILD WEB THANH CONG: build\web ===) else (echo === BUILD WEB LOI ===)
pause
exit /b %KQ%

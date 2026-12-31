@echo off
cd /d "%~dp0"
echo === 1. Khoi dong lai Flask (ap dung sua giong doc) ===
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":5000 " ^| findstr LISTENING') do taskkill /pid %%p /f >nul 2>&1
timeout /t 2 /nobreak >nul
start "HeatWatch Flask" cmd /k "python backend\app.py > flask.log 2>&1"
echo === 2. Build APK va cai len dien thoai ===
call BUILD_APK.bat
if errorlevel 1 (echo Build loi nen khong cai len dien thoai. & pause & exit /b 1)
call CAI_APK_DIEN_THOAI.bat

@echo off
cd /d "%~dp0"
call BUILD_APK.bat
if errorlevel 1 (echo Build loi nen khong cai len dien thoai. & pause & exit /b 1)
call CAI_APK_DIEN_THOAI.bat

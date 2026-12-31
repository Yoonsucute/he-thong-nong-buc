@echo off
cd /d "%~dp0"
echo === HeatWatch OTA: Tang phien ban -> Build APK -> Day len Server ===
set /p CHANGELOG=Nhap noi dung cap nhat (de trong neu khong ghi): 
if "%CHANGELOG%"=="" set "CHANGELOG=Cai thien hieu nang va sua loi."

echo [1/3] Tang so build trong pubspec.yaml...
python tool\publish_apk.py --bump
if errorlevel 1 (echo Loi tang phien ban! & pause & exit /b 1)

echo [2/3] Dang build APK release...
call BUILD_APK.bat < nul
if errorlevel 1 (echo Build APK loi! & pause & exit /b 1)

echo [3/3] Day APK len server (backend\instance\releases)...
python tool\publish_apk.py --changelog "%CHANGELOG%"
if errorlevel 1 (echo Loi phat hanh ban cap nhat! & pause & exit /b 1)

echo.
echo === XONG! Dien thoai mo app se tu thong bao cap nhat online ===
pause

@echo off
cd /d "%~dp0"
set "ADB=adb"
where adb >nul 2>nul || set "ADB=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"
(
echo === Dien thoai dang cam:
"%ADB%" devices -l
echo === Cai APK moi - giu du lieu app:
"%ADB%" install -r "build\app\outputs\flutter-apk\app-release.apk"
echo === Mo app HeatWatch:
"%ADB%" shell am start -n com.example.he_thong_nong_buc/.MainActivity
) > cai_apk.log 2>&1
type cai_apk.log
pause

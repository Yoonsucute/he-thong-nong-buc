@echo off
cd /d "%~dp0"
set "ADB=adb"
where adb >nul 2>nul || set "ADB=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"
"%ADB%" logcat -c
echo.
echo ===================================================
echo  BAY GIO hay noi vao dien thoai: "xin chao tro ly"
echo  (noi 2-3 lan, cach nhau vai giay). Dang ghi 40 giay...
echo ===================================================
start "" /b "%ADB%" logcat -v time > log_dien_thoai.log 2>&1
timeout /t 40 /nobreak >nul
taskkill /im adb.exe /f >nul 2>&1
(
echo === Dich vu nhan dang giong noi mac dinh:
"%ADB%" shell settings get secure voice_recognition_service
echo === Cac app nhan dang giong noi:
"%ADB%" shell cmd package query-services -a android.speech.RecognitionService
echo === Quyen micro cua HeatWatch:
"%ADB%" shell dumpsys package com.example.he_thong_nong_buc | findstr /i "RECORD_AUDIO"
) > thong_tin_dien_thoai.log 2>&1
echo Xong! Nhan phim bat ky de dong.
pause

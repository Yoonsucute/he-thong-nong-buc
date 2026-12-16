@echo off
cd /d "%~dp0"
set "LOG=%~dp0phat_hanh.log"
echo === HeatWatch: kiem tra, build va day ban cap nhat len server === > "%LOG%"
echo [1/6] Chay test Flutter...
echo [1/6] flutter test >> "%LOG%"
powershell -NoProfile -ExecutionPolicy Bypass -File tool\check_flutter.ps1 -Task test > flutter_test.log 2>&1
if errorlevel 1 (echo FLUTTER TEST LOI >> "%LOG%" & echo Test Flutter loi, xem flutter_test.log & timeout /t 15 >nul & exit /b 1)
echo FLUTTER TEST OK >> "%LOG%"
echo [2/6] Chay test may chu...
python -m unittest backend.test_live_transcription backend.test_cloud_voice backend.test_app_updates > backend_test.log 2>&1
if errorlevel 1 (echo BACKEND TEST LOI >> "%LOG%" & timeout /t 15 >nul & exit /b 1)
echo BACKEND TEST OK >> "%LOG%"
echo [3/6] Khoi dong lai Flask...
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":5000 " ^| findstr LISTENING') do taskkill /pid %%p /f >nul 2>&1
timeout /t 2 /nobreak >nul
start "HeatWatch Flask" cmd /k "python backend\app.py > flask.log 2>&1"
echo FLASK RESTART >> "%LOG%"
echo [4/6] Tang so phien ban...
python tool\publish_apk.py --bump >> "%LOG%" 2>&1
if errorlevel 1 (echo BUMP LOI >> "%LOG%" & timeout /t 15 >nul & exit /b 1)
echo [5/6] Build APK...
call BUILD_APK.bat < nul
if errorlevel 1 (echo BUILD LOI >> "%LOG%" & timeout /t 15 >nul & exit /b 1)
echo BUILD OK >> "%LOG%"
echo [6/6] Day APK len server...
python tool\publish_apk.py --changelog "Tro ly Gemini Live: noi 'Xin chao tro ly' la tu mo tro ly va chao 'Xin chao ban!'; noi cau khac thi khong mo." >> "%LOG%" 2>&1
if errorlevel 1 (echo PUBLISH LOI >> "%LOG%" & timeout /t 15 >nul & exit /b 1)
timeout /t 6 /nobreak >nul
curl -s -m 10 http://127.0.0.1:5000/api/app/version >> "%LOG%" 2>&1
echo. >> "%LOG%"
curl -s -m 15 -H "ngrok-skip-browser-warning: true" https://epiphloedal-lovably-charise.ngrok-free.dev/api/app/version >> "%LOG%" 2>&1
echo. >> "%LOG%"
echo === XONG HET === >> "%LOG%"
echo XONG! Dien thoai mo app se thay thong bao cap nhat.
timeout /t 10 >nul

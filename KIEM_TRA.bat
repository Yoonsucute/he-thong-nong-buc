@echo off
cd /d "%~dp0"
echo Dang kiem tra Flask, ngrok, MySQL...
(
echo === Flask may nay:
curl -s -m 5 http://127.0.0.1:5000/api/assistant/status
echo.
echo === Link ngrok co dinh:
curl -s -m 10 -H "ngrok-skip-browser-warning: true" https://epiphloedal-lovably-charise.ngrok-free.dev/api/assistant/status
echo.
echo === Cong MySQL 3306:
netstat -ano | findstr ":3306 " | findstr LISTENING
echo === Cac tien trinh:
tasklist | findstr /i "python ngrok mysqld"
) > kiem_tra.log 2>&1
type kiem_tra.log
pause

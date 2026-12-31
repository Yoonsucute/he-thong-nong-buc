@echo off
cd /d "%~dp0"
echo Dang kiem tra Flask, Tailscale, MySQL...
(
echo === Flask may nay:
curl -s -m 5 http://127.0.0.1:5000/api/assistant/status
echo.
echo === Link cong khai (Tailscale):
curl -s -m 10 -H "ngrok-skip-browser-warning: true" https://heatwatch.tail74c864.ts.net/api/assistant/status
echo.
echo === Cong MySQL 3307:
netstat -ano | findstr ":3307 " | findstr LISTENING
echo === Cac tien trinh:
tasklist | findstr /i "python tailscale mysqld"
) > kiem_tra.log 2>&1
type kiem_tra.log
pause

@echo off
cd /d "%~dp0"
echo === HeatWatch: bat Flask ===
(where python & where ngrok & where flutter) > kiem_tra_cong_cu.log 2>&1
rem Du lieu nam o MySQL Laragon cong 3307 (MySQL80 o cong 3306 la ban cu).
set "MYSQL_DIR=C:\laragon\bin\mysql\mysql-8.4.3-winx64"
set "MYSQL_PORT=3307"
netstat -an | findstr /r /c:":%MYSQL_PORT% .*LISTENING" >nul && goto mysql_ok
if not exist "%MYSQL_DIR%\bin\mysqld.exe" goto mysql_loi
echo Dang bat MySQL Laragon...
powershell -NoProfile -Command "Start-Process -WindowStyle Hidden -FilePath ($env:MYSQL_DIR + '\bin\mysqld.exe') -ArgumentList ('--defaults-file=\"' + $env:MYSQL_DIR + '\my.ini\"')"
set /a LAN_CHO=0
:cho_mysql
netstat -an | findstr /r /c:":%MYSQL_PORT% .*LISTENING" >nul && goto mysql_ok
set /a LAN_CHO+=1
if %LAN_CHO% geq 30 goto mysql_loi
ping -n 2 127.0.0.1 >nul
goto cho_mysql
:mysql_loi
echo LOI: chua bat duoc MySQL cong %MYSQL_PORT%. Hay mo Laragon, bat MySQL roi chay lai tep nay.
pause
exit /b 1
:mysql_ok
echo MySQL cong %MYSQL_PORT% da san sang.
start "HeatWatch Flask" cmd /k "python backend\app.py > flask.log 2>&1"
timeout /t 6 >nul
rem Flask tu bat ngrok chay ngam (backend\ngrok_tunnel.py), khong can mo cua so ngrok rieng.
rem Link cong khai do Tailscale Funnel giu, tu chay cung Windows. Lenh nay chi bat lai neu bi tat.
"C:\Program Files\Tailscale\tailscale.exe" funnel --bg --yes 5000 > tailscale_status.log 2>&1
timeout /t 8 >nul
curl -s http://127.0.0.1:4040/api/tunnels > ngrok_status.log 2>&1
curl -s -m 10 -H "ngrok-skip-browser-warning: true" https://heatwatch.tail74c864.ts.net/api/assistant/status > kiem_tra_link.log 2>&1
echo Da bat xong. Co the dong cua so nay.
timeout /t 5 >nul

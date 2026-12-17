@echo off
cd /d "%~dp0"
echo === HeatWatch: bat Flask (ngrok tu chay ngam) ===
(where python & where ngrok & where flutter) > kiem_tra_cong_cu.log 2>&1
start "HeatWatch Flask" cmd /k "python backend\app.py > flask.log 2>&1"
timeout /t 6 >nul
rem Flask tu bat ngrok chay ngam (backend\ngrok_tunnel.py), khong can mo cua so ngrok rieng.
timeout /t 8 >nul
curl -s http://127.0.0.1:4040/api/tunnels > ngrok_status.log 2>&1
curl -s -m 10 -H "ngrok-skip-browser-warning: true" https://epiphloedal-lovably-charise.ngrok-free.dev/api/assistant/status > kiem_tra_link.log 2>&1
echo Da bat xong. Co the dong cua so nay.
timeout /t 5 >nul

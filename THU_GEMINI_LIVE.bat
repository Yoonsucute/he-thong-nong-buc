@echo off
cd /d "%~dp0"
echo === Cai thu vien can cho Gemini Live ===
python -m pip install -q -r backend\requirements.txt > tool\test_live_pip.log 2>&1
echo === Thu Gemini Live nhan cau goi ===
python tool\test_live_wake.py
echo.
echo Xong. Ket qua trong tool\test_live_wake.log
timeout /t 8 >nul

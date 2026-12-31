@echo off
cd /d "%~dp0"
start "HeatWatch Flask" cmd /k "python backend\app.py > flask.log 2>&1"

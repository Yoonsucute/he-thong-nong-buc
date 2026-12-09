@echo off
rem Chay boi Windows Task Scheduler (tac vu "HeatWatch Auto Finetune", moi Chu nhat 21:00).
rem Script tu kiem tra chu ky 30 ngay; chi thay mo hinh khi mo hinh moi tot hon. Nhat ky: backend\ml\auto_finetune.log
cd /d "%~dp0..\backend"
python ml\auto_finetune.py >> ml\auto_finetune.log 2>&1

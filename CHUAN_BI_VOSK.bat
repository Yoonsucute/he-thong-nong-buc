@echo off
cd /d "%~dp0"
set "DRV="
if exist Z:\pubspec.yaml set "DRV=Z:"
if not defined DRV if not exist Y:\ subst Y: "%~dp0."
if not defined DRV set "DRV=Y:"
echo === 1. Them thu vien vosk_flutter_fixed > chuan_bi_vosk.log
pushd %DRV%\
call flutter pub add vosk_flutter_fixed >> "%~dp0chuan_bi_vosk.log" 2>&1
popd
echo === 2. Tai model tieng Viet 32 MB >> chuan_bi_vosk.log
if not exist assets\models mkdir assets\models
if not exist assets\models\vosk-model-small-vn-0.4.zip curl -L --fail -o assets\models\vosk-model-small-vn-0.4.zip https://alphacephei.com/vosk/models/vosk-model-small-vn-0.4.zip >> chuan_bi_vosk.log 2>&1
dir assets\models >> chuan_bi_vosk.log 2>&1
echo === 3. Chep ma nguon thu vien de Claude doc API >> chuan_bi_vosk.log
if exist _vosk_src rmdir /s /q _vosk_src
for /d %%d in ("%LOCALAPPDATA%\Pub\Cache\hosted\pub.dev\vosk_flutter_fixed-*") do (
  xcopy /e /i /q "%%d\lib" "_vosk_src\lib" >> chuan_bi_vosk.log 2>&1
  xcopy /e /i /q "%%d\android" "_vosk_src\android" >> chuan_bi_vosk.log 2>&1
  copy "%%d\pubspec.yaml" "_vosk_src\" >> chuan_bi_vosk.log 2>&1
)
echo === Xong >> chuan_bi_vosk.log
type chuan_bi_vosk.log
pause

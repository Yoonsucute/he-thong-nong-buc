@echo off
rem Cho dien thoai cung Wi-Fi vao Flask cong 5000 (can quyen Administrator).
net session >nul 2>&1
if errorlevel 1 (
  powershell -NoProfile -Command "Start-Process -FilePath \"%~f0\" -Verb RunAs"
  exit /b
)
netsh advfirewall firewall delete rule name="HeatWatch Flask 5000" >nul 2>&1
netsh advfirewall firewall add rule name="HeatWatch Flask 5000" dir=in action=allow protocol=TCP localport=5000 profile=private,public
echo Da mo cong 5000 cho HeatWatch. Muon dong lai: xoa rule "HeatWatch Flask 5000" trong Windows Defender Firewall.
pause

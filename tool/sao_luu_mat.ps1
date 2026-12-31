# Backs up the MySQL database and private files into one AES-256 encrypted 7z file.
# The password is typed at a hidden prompt; it is never stored, logged or put on a command line.
#
# Restore:
#   1. Open the .7z file with 7-Zip and enter the password.
#   2. mysql --host=127.0.0.1 --port=3307 --user=root -p -e "source iot_db.sql"
#   3. Copy the "backend" folder over the project's backend folder.
param(
    [string]$Output = (Join-Path (Split-Path -Parent $PSScriptRoot) 'sao_luu\heatwatch_du_lieu_mat.7z'),
    [securestring]$Password
)
$typedByHand = -not $Password

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$mysqlDir = 'C:\laragon\bin\mysql\mysql-8.4.3-winx64'
$sevenZip = 'C:\Program Files\7-Zip\7z.exe'
foreach ($program in "$mysqlDir\bin\mysqldump.exe", $sevenZip) {
    if (-not (Test-Path -LiteralPath $program)) { throw "Missing program: $program" }
}

function ConvertTo-PlainText([securestring]$Value) {
    (New-Object System.Net.NetworkCredential('', $Value)).Password
}
if (-not $Password) {
    Write-Host 'Tu dat mat khau, it nhat 12 ky tu, khong dau. QUEN LA KHONG MO LAI DUOC.'
    $Password = Read-Host 'Mat khau' -AsSecureString
    $again = Read-Host 'Go lai mat khau' -AsSecureString
    if ((ConvertTo-PlainText $Password) -cne (ConvertTo-PlainText $again)) { throw 'Hai lan go mat khau khong giong nhau. Hay chay lai.' }
}
$plain = ConvertTo-PlainText $Password
# ASCII only, so 7-Zip reads the piped password exactly as a person would type it.
if ($plain -cnotmatch '^[\x21-\x7E]{12,}$') { throw 'Mat khau phai tu 12 ky tu, khong dau va khong co khoang trang.' }
$OutputEncoding = New-Object System.Text.ASCIIEncoding
# In a UTF-8 console, Windows PowerShell puts a hidden BOM before piped text, which
# would become part of the password. An ASCII console input encoding has no BOM.
$previousInputEncoding = [Console]::InputEncoding
[Console]::InputEncoding = New-Object System.Text.ASCIIEncoding

function Test-Database {
    [bool](Get-NetTCPConnection -LocalPort 3307 -State Listen -ErrorAction SilentlyContinue)
}
if (-not (Test-Database)) {
    Write-Host 'Dang bat MySQL Laragon (cong 3307)...'
    Start-Process -WindowStyle Hidden -FilePath "$mysqlDir\bin\mysqld.exe" -ArgumentList "--defaults-file=`"$mysqlDir\my.ini`""
    for ($i = 0; $i -lt 30 -and -not (Test-Database); $i++) { Start-Sleep -Seconds 1 }
    if (-not (Test-Database)) { throw 'MySQL did not start on port 3307.' }
}

$staging = Join-Path ([IO.Path]::GetTempPath()) ('heatwatch_' + [guid]::NewGuid().ToString('N'))
$partial = "$Output.moi"
try {
    New-Item -ItemType Directory -Path "$staging\backend\instance", "$staging\backend\ml\datasets" -Force | Out-Null
    # Same password as the app: DB_PASSWORD in backend\.env, else the default in app.py.
    $match = Select-String -LiteralPath "$project\backend\.env" -Pattern '^\s*DB_PASSWORD\s*=\s*(.*)$' | Select-Object -First 1
    if (-not $match) { $match = Select-String -LiteralPath "$project\backend\app.py" -Pattern 'getenv\("DB_PASSWORD",\s*"([^"]*)"' | Select-Object -First 1 }
    if ($match) { $env:MYSQL_PWD = $match.Matches[0].Groups[1].Value.Trim().Trim('"', "'") }
    & "$mysqlDir\bin\mysqldump.exe" --host=127.0.0.1 --port=3307 --user=root --single-transaction --routines --triggers --events --hex-blob --default-character-set=utf8mb4 --result-file="$staging\iot_db.sql" --databases iot_db
    if ($LASTEXITCODE -ne 0) { throw 'mysqldump failed.' }

    Copy-Item -LiteralPath "$project\backend\.env" -Destination "$staging\backend"
    # APK files in instance\releases are skipped: large, and can be rebuilt.
    Get-ChildItem -LiteralPath "$project\backend\instance" -File | Copy-Item -Destination "$staging\backend\instance"
    Get-ChildItem -LiteralPath "$project\backend\ml\datasets" -Filter *.csv -File | Copy-Item -Destination "$staging\backend\ml\datasets"
    Get-ChildItem -LiteralPath "$project\backend\ml" -Filter *.csv -File | Copy-Item -Destination "$staging\backend\ml"

    New-Item -ItemType Directory -Path (Split-Path -Parent $Output) -Force | Out-Null
    if (Test-Path -LiteralPath $partial) { Remove-Item -LiteralPath $partial }
    Push-Location -LiteralPath $staging
    try { $plain | & $sevenZip a -t7z -mhe=on -mx=7 -bso0 -bsp0 -p $partial '*' } finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) { throw '7-Zip failed.' }

    # Must open with the right password and stay closed with a wrong one.
    $plain | & $sevenZip t -bso0 -bsp0 $partial
    if ($LASTEXITCODE -ne 0) { throw 'The archive could not be opened again.' }
    & $sevenZip l '-pkiem-tra-sai-mat-khau' -bso0 -bse0 -bsp0 $partial
    if ($LASTEXITCODE -eq 0) { throw 'The archive is not encrypted.' }
    if ($typedByHand) {
        # Real check: 7-Zip reads this one straight from the keyboard, as it will on restore.
        Write-Host 'Go mat khau lan cuoi de thu mo file (go vao se KHONG hien gi):'
        & $sevenZip t $partial
        if ($LASTEXITCODE -ne 0) { throw 'Khong mo duoc file bang mat khau vua go. File cu van giu nguyen, hay chay lai.' }
    }
    Move-Item -LiteralPath $partial -Destination $Output -Force
    Write-Host ('Xong: {0} ({1:N1} MB)' -f $Output, ((Get-Item -LiteralPath $Output).Length / 1MB))
} finally {
    [Console]::InputEncoding = $previousInputEncoding
    Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $partial) { Remove-Item -LiteralPath $partial }
    if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force }
}

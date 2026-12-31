# Đo chữ thật trong từng khung bằng PowerPoint: báo khung nào chữ cao/rộng hơn khung, hoặc nằm ngoài slide.
# Chạy: powershell -ExecutionPolicy Bypass -File bao_ve_do_an\cong_cu\kiem_tra_tran_chu.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$deck = Join-Path $root "Bao_Cao_Bao_Ve_Do_An.pptx"
$pp = New-Object -ComObject PowerPoint.Application
$loi = 0
try {
    $p = $pp.Presentations.Open($deck, $true, $false, $false)
    $W = $p.PageSetup.SlideWidth; $H = $p.PageSetup.SlideHeight
    foreach ($s in $p.Slides) {
        foreach ($sh in $s.Shapes) {
            if ($sh.Left -lt -1 -or $sh.Top -lt -1 -or ($sh.Left + $sh.Width) -gt ($W + 1) -or ($sh.Top + $sh.Height) -gt ($H + 1)) {
                # Hình trang trí (oval nền) được phép tràn mép.
                if ($sh.AutoShapeType -ne 9) { "Slide {0}: '{1}' nằm ngoài slide" -f $s.SlideIndex, $sh.Name; $loi++ }
            }
            if (-not $sh.HasTextFrame) { continue }
            $tf = $sh.TextFrame2
            if (-not $tf.HasText) { continue }
            $r = $tf.TextRange
            $txtH = $r.BoundHeight; $txtW = $r.BoundWidth
            $boxH = $sh.Height - $tf.MarginTop - $tf.MarginBottom
            $boxW = $sh.Width - $tf.MarginLeft - $tf.MarginRight
            if ($txtH -gt $boxH + 1.5 -or $txtW -gt $boxW + 1.5) {
                "Slide {0}: chữ tràn khung ({1:N1}x{2:N1} pt > {3:N1}x{4:N1} pt): {5}" -f $s.SlideIndex, $txtW, $txtH, $boxW, $boxH, ($r.Text -replace "\s+", " ").Substring(0, [Math]::Min(60, $r.Text.Length))
                $loi++
            }
        }
    }
    $p.Close()
} finally {
    $pp.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($pp) | Out-Null
}
"Số lỗi: $loi"

# Xuất Bao_Cao_Bao_Ve_Do_An.pptx ra PDF và ảnh PNG từng slide bằng PowerPoint (COM) để soát lỗi.
# Chạy: powershell -ExecutionPolicy Bypass -File bao_ve_do_an\cong_cu\xuat_anh_slide.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$deck = Join-Path $root "Bao_Cao_Bao_Ve_Do_An.pptx"
$pdf = Join-Path $root "Bao_Cao_Bao_Ve_Do_An.pdf"
$dir = Join-Path $root "xem_truoc_slide"
New-Item -ItemType Directory -Force $dir | Out-Null
Get-ChildItem $dir -Filter *.png | Remove-Item -Force

$pp = New-Object -ComObject PowerPoint.Application
try {
    # ReadOnly, Untitled, WithWindow = false
    $p = $pp.Presentations.Open($deck, $true, $false, $false)
    $p.SaveAs($pdf, 32)  # ppSaveAsPDF
    foreach ($s in $p.Slides) {
        $f = Join-Path $dir ("slide_{0:D2}.png" -f $s.SlideIndex)
        $s.Export($f, "PNG", 1600, 900)
    }
    "Slides: " + $p.Slides.Count
    $p.Close()
} finally {
    $pp.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($pp) | Out-Null
}

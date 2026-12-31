param([string]$In, [string]$Out, [string]$Pdf)
# Mở báo cáo trong Word, định dạng + cập nhật Mục lục và Danh mục bảng, lưu .docx và xuất .pdf.
# Không tắt Word nếu người dùng đang mở tài liệu khác trong cùng phiên Word.
$w = New-Object -ComObject Word.Application
$oldAlerts = $w.DisplayAlerts
$w.DisplayAlerts = 0
$doc = $null
try {
  $doc = $w.Documents.Open($In, $false, $false, $false)
  [single]$textW = 439.4   # bề rộng vùng chữ 15,5 cm (pt)
  # Kiểu Mục lục như mẫu: chữ đậm, cấp 2 và 3 thụt vào, dấu chấm dẫn tới số trang
  $levels = @(@(-20, 0), @(-21, 14.2), @(-22, 28.4))
  foreach ($lv in $levels) {
    $st = $doc.Styles.Item($lv[0])
    $st.Font.Name = "Times New Roman"; $st.Font.Size = 14; $st.Font.Bold = $true; $st.Font.Italic = $false
    $pf = $st.ParagraphFormat
    $pf.LeftIndent = [single]$lv[1]; $pf.FirstLineIndent = [single]0; $pf.RightIndent = [single]0
    $pf.SpaceBefore = [single]0; $pf.SpaceAfter = [single]6; $pf.LineSpacingRule = 5; $pf.LineSpacing = [single]15.2
    $pf.Alignment = 0
    $pf.TabStops.ClearAll(); $null = $pf.TabStops.Add($textW, 2, 1)
  }
  # Danh mục bảng/hình như mẫu: nghiêng, nhãn "Bảng x.y:" đậm (giữ từ chú thích)
  $st = $doc.Styles.Item(-36)
  $st.Font.Name = "Times New Roman"; $st.Font.Size = 14; $st.Font.Bold = $false; $st.Font.Italic = $true
  $pf = $st.ParagraphFormat
  $pf.LeftIndent = [single]0; $pf.FirstLineIndent = [single]0; $pf.RightIndent = [single]0
  $pf.SpaceBefore = [single]0; $pf.SpaceAfter = [single]6; $pf.LineSpacingRule = 5; $pf.LineSpacing = [single]15.2; $pf.Alignment = 0
  $pf.TabStops.ClearAll(); $null = $pf.TabStops.Add($textW, 2, 1)

  $null = $doc.Fields.Update()   # đánh lại số Bảng/Hình (trường SEQ)
  $doc.Repaginate()
  foreach ($t in $doc.TablesOfContents) { $t.Update() }
  foreach ($t in $doc.TablesOfFigures) { $t.Update() }   # danh mục bảng và danh mục hình
  $doc.Repaginate()
  foreach ($t in $doc.TablesOfContents) { $t.UpdatePageNumbers() }
  foreach ($t in $doc.TablesOfFigures) { $t.UpdatePageNumbers() }
  $doc.SaveAs2($Out, 16)
  $doc.ExportAsFixedFormat($Pdf, 17)
  "pages: " + $doc.ComputeStatistics(2)
} finally {
  if ($doc -ne $null) { $doc.Close([ref]0) }
  $w.DisplayAlerts = $oldAlerts
  if ($w.Documents.Count -eq 0) { $w.Quit() }
}

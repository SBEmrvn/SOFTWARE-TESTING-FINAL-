param([string]$docx)
$pdf = [IO.Path]::ChangeExtension($docx, ".pdf")
$w = New-Object -ComObject Word.Application; $w.Visible = $false
try {
  $d = $w.Documents.Open($docx)
  $d.Fields.Update() | Out-Null
  foreach ($t in $d.TablesOfContents) { $t.Update() }
  $d.Save()
  $d.ExportAsFixedFormat($pdf, 17)
  "pages: " + $d.ComputeStatistics(2)
  $d.Close()
} finally { $w.Quit() }
"pdf: $pdf"

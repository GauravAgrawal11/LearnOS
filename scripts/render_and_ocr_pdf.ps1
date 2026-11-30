param (
    [string]$PdfPath = "c:\Users\vs715\OneDrive\Desktop\LearnOS\Business Semester 1.pdf",
    [string]$OutputDir = "c:\Users\vs715\OneDrive\Desktop\LearnOS\data\pdf_extracted"
)

Add-Type -AssemblyName System.Runtime.WindowsRuntime
Add-Type -AssemblyName System.Drawing

[Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Media.Ocr, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime] | Out-Null

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

$fileTask = [Windows.Storage.StorageFile]::GetFileFromPathAsync($PdfPath)
$asTaskGeneric = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and $_.IsGenericMethod
} | Select-Object -First 1

$asTaskFile = $asTaskGeneric.MakeGenericMethod([Windows.Storage.StorageFile])
$file = $asTaskFile.Invoke($null, @($fileTask)).GetAwaiter().GetResult()

$pdfDocTask = [Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)
$asTaskPdf = $asTaskGeneric.MakeGenericMethod([Windows.Data.Pdf.PdfDocument])
$pdfDoc = $asTaskPdf.Invoke($null, @($pdfDocTask)).GetAwaiter().GetResult()

$pageCount = $pdfDoc.PageCount
Write-Output "PDF loaded successfully with $pageCount pages."

$ocrEngine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $ocrEngine) {
    Write-Output "OCR engine not found for current profile."
} else {
    Write-Output "OCR engine active: $($ocrEngine.RecognizerLanguage.DisplayName)"
}

$allExtractedText = @()

for ($i = 0; $i -lt $pageCount; $i++) {
    $page = $pdfDoc.GetPage($i)
    $pageNumber = $i + 1
    
    $stream = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    $renderTask = $page.RenderToStreamAsync($stream)
    $asTaskRender = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and -not $_.IsGenericMethod
    } | Select-Object -First 1
    $asTaskRender.Invoke($null, @($renderTask)).GetAwaiter().GetResult()
    
    $decoderTask = [Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)
    $asTaskDecoder = $asTaskGeneric.MakeGenericMethod([Windows.Graphics.Imaging.BitmapDecoder])
    $decoder = $asTaskDecoder.Invoke($null, @($decoderTask)).GetAwaiter().GetResult()
    
    $bitmapTask = $decoder.GetSoftwareBitmapAsync()
    $asTaskBitmap = $asTaskGeneric.MakeGenericMethod([Windows.Graphics.Imaging.SoftwareBitmap])
    $bitmap = $asTaskBitmap.Invoke($null, @($bitmapTask)).GetAwaiter().GetResult()
    
    $pageText = ""
    if ($ocrEngine) {
        $ocrTask = $ocrEngine.RecognizeAsync($bitmap)
        $asTaskOcr = $asTaskGeneric.MakeGenericMethod([Windows.Media.Ocr.OcrResult])
        $ocrResult = $asTaskOcr.Invoke($null, @($ocrTask)).GetAwaiter().GetResult()
        $pageText = $ocrResult.Text
    }
    
    Write-Output "--- Page $pageNumber ($($pageText.Length) chars) ---"
    if ($pageText.Length -gt 0) {
        $preview = $pageText.Substring(0, [Math]::Min(120, $pageText.Length)).Replace("`n", " ")
        Write-Output "  Preview: $preview..."
    }
    
    $pageObj = [PSCustomObject]@{
        page_number = $pageNumber
        text = $pageText
    }
    $allExtractedText += $pageObj
}

$jsonPath = Join-Path $OutputDir "extracted_pages.json"
$allExtractedText | ConvertTo-Json -Depth 3 | Set-Content -Encoding UTF8 -Path $jsonPath
Write-Output "Extraction complete! Saved to $jsonPath"

param(
    [string]$Source = (Join-Path $PSScriptRoot '..\docs\TZ.md'),
    [string]$Output = (Join-Path $PSScriptRoot '..\docs\TZ.docx'),
    [string]$Reference = (Join-Path $PSScriptRoot '..\docs\reference.docx')
)

$pandoc = Get-Command pandoc -ErrorAction SilentlyContinue
if (-not $pandoc) {
    throw 'Pandoc not found. Install it from https://pandoc.org/installing.html'
}

& $pandoc.Source $Source `
    --output $Output `
    --reference-doc $Reference `
    --toc `
    --toc-depth 2

if ($LASTEXITCODE -ne 0) {
    throw "Pandoc failed with exit code $LASTEXITCODE"
}

Write-Output "Saved: $Output"

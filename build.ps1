$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
$python = if (Test-Path -LiteralPath $venvPython) { $venvPython } else { "python" }

& $python -m PyInstaller --noconfirm --clean ClickerChallenge.spec

$releaseDirectory = Join-Path $projectRoot "releases"
$archivePath = Join-Path $releaseDirectory "ClickerChallenge-Windows.zip"
New-Item -ItemType Directory -Path $releaseDirectory -Force | Out-Null

if (Test-Path -LiteralPath $archivePath) {
    Remove-Item -LiteralPath $archivePath -Force
}

Compress-Archive `
    -Path (Join-Path $projectRoot "dist\ClickerChallenge\*") `
    -DestinationPath $archivePath `
    -CompressionLevel Optimal

Write-Output "Created $archivePath"

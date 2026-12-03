param(
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^#?[0-9a-fA-F]{6}$')]
    [string]$Color,
    [string]$JdDir = 'C:\Program Files\JDownloader'
)
$ErrorActionPreference = 'Stop'
$pythonScript = Join-Path $PSScriptRoot 'Change-JDownloaderProgressColor.py'
$jar = Join-Path $JdDir 'JDownloader.jar'
if (-not (Test-Path -LiteralPath $pythonScript)) {
    throw "Required patcher not found: $pythonScript (keep the .py file beside this .ps1 file)"
}
if (-not (Test-Path -LiteralPath $jar)) {
    throw "JDownloader.jar not found: $jar"
}
$python = Get-Command py -ErrorAction SilentlyContinue
if ($python) {
    & $python.Source -3 $pythonScript $Color --jar $jar
} else {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if (-not $python) { throw 'Python 3 is required. Install Python or add the py launcher to PATH.' }
    & $python.Source $pythonScript $Color --jar $jar
}
if ($LASTEXITCODE -ne 0) { throw "Colour patcher failed with exit code $LASTEXITCODE" }

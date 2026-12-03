param(
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^#?[0-9a-fA-F]{6}$')]
    [string]$Color,
    [string]$JdDir = 'C:\Program Files\JDownloader'
)

$ErrorActionPreference = 'Stop'

# JDownloader.jar is under Program Files, so elevation is required.
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host 'Requesting Administrator permission...'
    $args = @(
        '-NoProfile',
        '-ExecutionPolicy', 'Bypass',
        '-File', "`"$PSCommandPath`"",
        '-Color', "`"$Color`"",
        '-JdDir', "`"$JdDir`""
    )
    $proc = Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList $args -Wait -PassThru
    exit $proc.ExitCode
}

$jar = Join-Path $JdDir 'JDownloader.jar'
$pythonScript = Join-Path $PSScriptRoot 'Change-JDownloaderProgressColor.py'

if (-not (Test-Path -LiteralPath $jar)) {
    throw "JDownloader.jar not found: $jar"
}
if (-not (Test-Path -LiteralPath $pythonScript)) {
    throw "Required patcher not found: $pythonScript. Keep both files in the same folder."
}

Write-Host 'IMPORTANT: Exit JDownloader completely before patching (including its tray icon).'

$launcher = Get-Command py -ErrorAction SilentlyContinue
if ($launcher) {
    & $launcher.Source -3 $pythonScript $Color --jar $jar
} else {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if (-not $python) { throw 'Python 3 is required. Install Python 3 and enable it on PATH.' }
    & $python.Source $pythonScript $Color --jar $jar
}
if ($LASTEXITCODE -ne 0) {
    throw "JDownloader progress-bar patch failed (exit code $LASTEXITCODE)."
}

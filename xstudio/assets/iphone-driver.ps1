# Installs Apple Mobile Device Support (the iPhone driver) from Apple's own iTunes installer.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$folder = Join-Path $env:APPDATA 'XStudio'
New-Item -ItemType Directory -Force -Path $folder | Out-Null
$report = Join-Path $folder 'iphone-report.txt'
$log = Join-Path $folder 'iphone-driver.log'
Set-Content -Path $report -Value "iPhone driver report $(Get-Date)" -Encoding UTF8
function Say([string]$text, [string]$color = 'White') {
    Write-Host $text -ForegroundColor $color
    Add-Content -Path $report -Value $text -Encoding UTF8
}
function Show-State([string]$title) {
    Say "== $title" 'Cyan'
    $svc = Get-Service | Where-Object { $_.DisplayName -like 'Apple Mobile Device*' }
    if ($svc) { Say (($svc | Format-Table Name, Status, StartType -AutoSize | Out-String -Width 160).Trim()) } else { Say 'Apple service: missing' }
    $dev = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'USB\VID_05AC*' }
    if ($dev) { Say (($dev | Format-Table Status, Class, FriendlyName, Problem -AutoSize | Out-String -Width 160).Trim()) } else { Say 'iPhone over USB: not seen' }
}

$tmp = Join-Path $env:TEMP ('xstudio-itunes-' + [guid]::NewGuid().ToString('N'))
try {
    Show-State 'Before'
    New-Item -ItemType Directory -Path $tmp | Out-Null
    $setup = Join-Path $tmp 'iTunes64Setup.exe'
    Say '== Downloading the iTunes installer from Apple (about 200 MB, no progress bar)' 'Cyan'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri 'https://www.apple.com/itunes/download/win64' -OutFile $setup -UseBasicParsing

    $sig = Get-AuthenticodeSignature $setup
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'O="?Apple Inc') {
        throw "The signature is not valid: $($sig.Status) $($sig.SignerCertificate.Subject)"
    }
    Say 'Signed by Apple: OK' 'Green'

    $out = Join-Path $tmp 'out'
    New-Item -ItemType Directory -Path $out | Out-Null
    $seven = Join-Path $env:ProgramFiles '7-Zip\7z.exe'
    if (Test-Path $seven) { & $seven x $setup "-o$out" -y | Out-Null }
    else { Start-Process $setup -ArgumentList '/extract', "`"$out`"" -Wait }
    $msi = Get-ChildItem $out -Recurse -Filter 'AppleMobileDeviceSupport64.msi' | Select-Object -First 1
    if (-not $msi) { throw 'AppleMobileDeviceSupport64.msi not found in the installer.' }

    Get-Process iTunes, iTunesHelper -ErrorAction SilentlyContinue | Stop-Process -Force
    Say '== Installing the driver' 'Cyan'
    $p = Start-Process msiexec.exe -ArgumentList '/i', "`"$($msi.FullName)`"", '/passive', '/norestart', '/l*v', "`"$log`"" -Wait -PassThru
    Say "msiexec exitcode $($p.ExitCode)"
    if ($p.ExitCode -notin 0, 1641, 3010) { throw "Installation failed (code $($p.ExitCode))." }

    $svc = Get-Service | Where-Object { $_.DisplayName -like 'Apple Mobile Device*' } | Select-Object -First 1
    if ($svc -and $svc.Status -ne 'Running') { Start-Service $svc.Name -ErrorAction SilentlyContinue }
    pnputil.exe /scan-devices | Out-Null
    Start-Sleep 5
    Show-State 'After'
    if ($svc) { Say 'OK: the driver is installed. Restart your PC.' 'Green' } else { Say 'FAILED: the Apple service is still missing.' 'Red' }
} catch {
    Say "FAILED: $($_.Exception.Message)" 'Red'
} finally {
    Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
Read-Host 'Press Enter to close'

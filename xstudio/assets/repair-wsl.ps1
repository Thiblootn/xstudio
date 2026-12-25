# Updates WSL and checks why its virtual machine cannot start. Asks before it changes anything.
param([string]$Distro = 'Ubuntu')
$ErrorActionPreference = 'Continue'
$env:WSL_UTF8 = '1'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$report = Join-Path $env:APPDATA 'XStudio\wsl-report.txt'
New-Item -ItemType Directory -Force -Path (Split-Path $report) | Out-Null
Set-Content -Path $report -Value "WSL report $(Get-Date)" -Encoding UTF8

function Section([string]$name, [scriptblock]$code) {
    Write-Host "== $name" -ForegroundColor Cyan
    try { $out = (& $code 2>&1 | Out-String).Trim() } catch { $out = "ERROR: $_" }
    Write-Host $out
    Add-Content -Path $report -Value "`r`n== $name`r`n$out" -Encoding UTF8
}
function Get-Start([string]$svc) {
    (Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Services\$svc" -ErrorAction SilentlyContinue).Start
}
function Test-Vhd {
    $vhd = Join-Path $env:ProgramFiles 'WSL\tools\modules.vhd'
    try {
        Mount-DiskImage -ImagePath $vhd -Access ReadOnly -NoDriveLetter -ErrorAction Stop | Out-Null
        Dismount-DiskImage -ImagePath $vhd | Out-Null
        'OK: Windows can open the file'
    } catch { "FAILED: $($_.Exception.Message)" }
}

Section 'Update WSL' { wsl.exe --update; wsl.exe --version }
Section 'Drivers (Start: 0=boot 3=on demand 4=off)' {
    foreach ($s in 'vdrvroot', 'FsDepends', 'vhdmp', 'storvsp', 'vmbusr', 'Vid', 'spaceport') {
        "{0}: Start={1} file={2} status={3}" -f $s, (Get-Start $s),
            (Test-Path "$env:SystemRoot\System32\drivers\$s.sys"),
            (Get-CimInstance Win32_SystemDriver -Filter "Name='$s'").State
    }
}
Section 'Virtual devices' {
    Get-PnpDevice | Where-Object { $_.InstanceId -match 'vdrvroot|vhdmp|spaceport' -or $_.Service -in 'vdrvroot', 'vhdmp' } |
        Format-Table Status, Problem, FriendlyName, InstanceId -AutoSize | Out-String -Width 200
}
Section 'Test: open a virtual disk' { Test-Vhd }
Section 'Filter drivers' { fltmc.exe filters }
Section 'VHDMP errors' {
    Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-VHDMP-Operational'; Level = 1, 2, 3 } -MaxEvents 8 -ErrorAction SilentlyContinue |
        Format-List TimeCreated, Id, Message
}

# Only undo things that are switched off or differ from the Windows default.
$todo = @()
$dev = @(Get-PnpDevice | Where-Object { $_.InstanceId -match 'vdrvroot' -and $_.Problem -match 'DISABLED' })
foreach ($d in $dev) { $todo += [pscustomobject]@{ Kind = 'dev'; Id = $d.InstanceId; Value = $null; Text = "Enable device: $($d.FriendlyName)" } }
foreach ($w in @(@('vdrvroot', 0), @('FsDepends', 0), @('vhdmp', 3))) {
    $cur = Get-Start $w[0]
    $wrong = if ($w[0] -eq 'vhdmp') { $cur -eq 4 } else { $null -ne $cur -and $cur -ne $w[1] }
    if ($wrong -and (Test-Path "$env:SystemRoot\System32\drivers\$($w[0]).sys")) {
        $todo += [pscustomobject]@{ Kind = 'svc'; Id = $w[0]; Value = $w[1]; Text = "Driver $($w[0]): Start from $cur to $($w[1])" }
    }
}

if ($todo.Count -eq 0) {
    Section 'Repair' { 'Nothing is switched off. Nothing was changed.' }
} else {
    Write-Host "`nSwitched off, and safe to turn back on:" -ForegroundColor Yellow
    $todo | ForEach-Object { Write-Host "  - $($_.Text)" }
    if ((Read-Host 'Repair these? (Y/N)') -match '^[jJyY]') {
        Section 'Repair' {
            foreach ($t in $todo) {
                if ($t.Kind -eq 'dev') { Enable-PnpDevice -InstanceId $t.Id -Confirm:$false }
                else { Set-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Services\$($t.Id)" -Name Start -Value $t.Value }
                "Done: $($t.Text)"
            }
        }
        Section 'Test after repair: open a virtual disk' { Test-Vhd }
    } else {
        Section 'Repair' { "Skipped: $($todo.Text -join '; ')" }
    }
}
Section 'Test: start Linux' {
    wsl.exe -d $Distro --exec true
    if ($LASTEXITCODE -eq 0) { 'OK: Linux starts. Go back to XStudio and press Check again.' } else { "FAILED (exit code $LASTEXITCODE). Restart your PC and try once more." }
}
Write-Host "`nReport: $report" -ForegroundColor Green
Read-Host 'Press Enter to close'

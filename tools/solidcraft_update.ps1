# Per-user sign-in check. Only the native Windows installer requests elevation.
param([switch]$Register, [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$homeDir = Join-Path $env:LOCALAPPDATA 'SolidCraft\maintenance'
$app = Join-Path $env:LOCALAPPDATA 'Programs\SolidCraft'
$exe = Join-Path $app 'solidcraft.exe'
$log = Join-Path $homeDir 'last-check.txt'
New-Item -ItemType Directory -Path $homeDir -Force | Out-Null
function Write-UpdateResult([string]$Message) {
    "$(Get-Date -Format s) $Message" | Set-Content -LiteralPath $log
    Write-Output $Message
}
if ($Register) {
    $script = Join-Path $homeDir 'update.ps1'
    Copy-Item -LiteralPath $PSCommandPath -Destination $script -Force
    $shell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
    Set-ItemProperty -LiteralPath $run -Name 'SolidCraftMaintenance' -Value (
        '"{0}" -NoProfile -NonInteractive -WindowStyle Hidden -File "{1}"' -f $shell,$script
    )
}
function Test-SolidCraftBusy {
    return [bool](Get-Process -Name solidcraft,solidcraft-cli -ErrorAction SilentlyContinue)
}
try {
    $version = [version](Get-Item -LiteralPath $exe).VersionInfo.FileVersion
    $source = 'https://api.github.com/repos/tangency-labs/solidcraft/releases/latest'
    $release = Invoke-RestMethod -Uri $source -TimeoutSec 20
    if ($release.draft -or $release.prerelease -or $release.tag_name -cnotmatch '^v(\d+\.\d+\.\d+)$') {
        throw 'Unexpected stable release metadata'
    }
    $next = $Matches[1]
    if ([version]$next -le $version) { Write-UpdateResult "Current $version"; return }
    $name = "solidcraft-$next-windows-x64.msi"
    $url = "https://github.com/tangency-labs/solidcraft/releases/download/v$next/$name"
    $assets = @($release.assets | Where-Object { $_.name -ceq $name -and $_.browser_download_url -ceq $url })
    if ($assets.Count -ne 1 -or $assets[0].digest -cnotmatch '^sha256:([0-9a-f]{64})$') {
        throw 'Missing stable x64 MSI or SHA-256'
    }
    $expected = $Matches[1]
    if ($CheckOnly -or (Test-SolidCraftBusy)) {
        Write-UpdateResult "Available $next, deferred while checking or in use"
        return
    }
    $msi = Join-Path $homeDir $name
    try {
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $msi -TimeoutSec 300
        if ((Get-FileHash -LiteralPath $msi -Algorithm SHA256).Hash -ne $expected) {
            throw 'Release hash mismatch'
        }
        if (Test-SolidCraftBusy) { Write-UpdateResult "Deferred $next, SolidCraft started"; return }
        $argsList = "/i ""$msi"" INSTALLFOLDER=""$app"" /qn /norestart MSIRESTARTMANAGERCONTROL=Disable REBOOT=ReallySuppress"
        $install = Start-Process "$env:SystemRoot\System32\msiexec.exe" -ArgumentList $argsList -Verb RunAs -WindowStyle Hidden -Wait -PassThru
        if ($install.ExitCode -ne 0) { throw "Installer returned $($install.ExitCode)" }
        $cli = & "$app\solidcraft-cli.exe" --version
        if ($cli -ne "solidcraft-cli $next" -or [version](Get-Item $exe).VersionInfo.FileVersion -ne [version]$next) {
            throw 'Check installed desktop and CLI versions'
        }
        Write-UpdateResult "Updated $version to $next"
    } finally {
        if (Test-Path -LiteralPath $msi) { Remove-Item -LiteralPath $msi }
    }
} catch {
    Write-UpdateResult "Update skipped. $($_.Exception.Message)"
    exit 1
}

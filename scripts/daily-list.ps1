<#
FrostLine, list K, item K1: start the day's live list on the master laptop, in its own window.

    powershell -NoProfile -File scripts\daily-list.ps1                # checks, then opens the list's window
    powershell -NoProfile -File scripts\daily-list.ps1 -Check         # prints the checks; starts nothing
    powershell -NoProfile -NoExit -File scripts\daily-list.ps1 -Run   # in that window: the list itself

The Windows task "FrostLine daily list" (Kartik, 9 December 2026) runs the first form at 09:00 Dubai
(05:00 UTC) on each trial day, 10 to 14 December 2026, then every 30 minutes until 23:30 UTC. It opens
a list's window only when all of these hold:
  - the date (UTC) is a trial day;
  - it is before 23:30 UTC, since a list started later reads nothing (lock, section 11);
  - no list job is running;
  - the day's root is not in trial/YYYY-MM-DD/ yet;
  - fewer than three windows were opened for that day.
So a list stopped by sleep, a shutdown or a closed window starts again within half an hour, and
`frostline.trial.daily run` repeats only the steps not done yet that day.

The window is a classic console window of its own (conhost.exe), not a Windows Terminal tab, and it
is opened through Windows' process service, so it does not depend on the task, on a Claude Code
session or on any Terminal window. While the list runs, the window keeps the laptop and its screen
awake; that ends when the list job ends. Closing the lid, choosing Sleep or closing the window still
stops the list, and the task cannot wake the laptop.

Notes go to data/live/daily-list-launcher.log and each list's printout to
data/live/daily-list-YYYY-MM-DD.log (never committed).
#>
[CmdletBinding()]
param([switch]$Check, [switch]$Run)

$repo = Split-Path -Parent $PSScriptRoot
$trialDays = @('2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14')
$readUntil = [timespan]'23:30:00'
$maxWindows = 3
$now = (Get-Date).ToUniversalTime()
$day = $now.ToString('yyyy-MM-dd')
$liveDir = Join-Path $repo 'data\live'
New-Item -ItemType Directory -Force -Path $liveDir | Out-Null
$notes = Join-Path $liveDir 'daily-list-launcher.log'
$opened = "opened the list window for $day"

function Write-Note([string]$Text) {
    $line = '{0} UTC  {1}' -f (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss'), $Text
    Add-Content -LiteralPath $notes -Value $line -Encoding UTF8
    $line
}

function Test-ListJob {
    $jobs = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
            Where-Object { $_.CommandLine -like '*frostline.trial.daily*' })
    return $jobs.Count -gt 0
}

function Add-KeepAwake {
    Add-Type -Namespace FrostLine -Name Power -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint flags);
'@
}

if ($Run) {
    $host.UI.RawUI.WindowTitle = "FrostLine daily list $day - keep this window open until it says published"
    if (Test-ListJob) {
        Write-Note "run: a list job is already running; nothing started"
        return
    }
    Set-Location -LiteralPath $repo
    $kept = $false
    try {
        Add-KeepAwake
        # ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED, until the list job ends
        [void][FrostLine.Power]::SetThreadExecutionState([uint32]2147483651)
        $kept = $true
        $awake = 'the laptop is kept awake'
    }
    catch {
        $awake = "the laptop could not be kept awake ($($_.Exception.Message))"
    }
    $uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
    if (-not $uv) { $uv = Join-Path $env:USERPROFILE '.local\bin\uv.exe' }
    $env:PYTHONUNBUFFERED = '1'
    $log = Join-Path $liveDir "daily-list-$day.log"
    Write-Note "run: the list of $day started; $awake; printout in data\live\daily-list-$day.log"
    & $uv run --all-extras python -m frostline.trial.daily run 2>&1 | ForEach-Object {
        $line = "$_"
        $line
        Add-Content -LiteralPath $log -Value $line -Encoding UTF8
    }
    $code = $LASTEXITCODE
    if ($kept) { [void][FrostLine.Power]::SetThreadExecutionState([uint32]2147483648) }  # ES_CONTINUOUS: sleep allowed again
    Write-Note "run: the list job of $day ended, exit code $code"
    ''
    "The list job has ended (exit code $code). Read its last lines above; close this window once it says published."
    return
}

$running = Test-ListJob
$published = Test-Path -LiteralPath (Join-Path $repo "trial\$day\root.json")
$windows = @(Get-Content -LiteralPath $notes -ErrorAction SilentlyContinue |
        Where-Object { $_ -like "*$opened*" }).Count
$checks = @(
    [pscustomobject]@{ Ok = ($trialDays -contains $day); Pass = "$day is a trial day"; Fail = "$day is not a trial day (10 to 14 December)" }
    [pscustomobject]@{ Ok = ($now.TimeOfDay -lt $readUntil); Pass = 'it is before 23:30 UTC'; Fail = 'it is after 23:30 UTC, so a list started now would read nothing' }
    [pscustomobject]@{ Ok = (-not $running); Pass = 'no list job is running'; Fail = 'a list job is running' }
    [pscustomobject]@{ Ok = (-not $published); Pass = "the list of $day is not published yet"; Fail = "the list of $day is published" }
    [pscustomobject]@{ Ok = ($windows -lt $maxWindows); Pass = "$windows of $maxWindows windows opened for $day"; Fail = "$maxWindows windows were opened for $day already" }
)

if ($Check) {
    foreach ($c in $checks) {
        if ($c.Ok) { 'yes  ' + $c.Pass } else { 'no   ' + $c.Fail }
    }
    try { Add-KeepAwake; 'yes  the keep-awake call loads' } catch { 'no   the keep-awake call does not load: ' + $_.Exception.Message }
    return
}

$failed = @($checks | Where-Object { -not $_.Ok } | ForEach-Object { $_.Fail })
if ($failed.Count -gt 0) {
    Write-Note ('launcher: nothing started: ' + ($failed -join '; '))
    return
}
# conhost.exe gives the list a classic console window of its own: a Windows Terminal window can hold
# other tabs, and closing it would stop the list with them (10 December).
$command = 'conhost.exe powershell.exe -NoProfile -NoExit -File "{0}" -Run' -f (Join-Path $PSScriptRoot 'daily-list.ps1')
$made = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $command; CurrentDirectory = $repo }
if ($made.ReturnValue -eq 0) {
    Write-Note "launcher: $opened (process $($made.ProcessId))"
}
else {
    Write-Note "launcher: could not open the list window for $day (Win32_Process.Create returned $($made.ReturnValue))"
}

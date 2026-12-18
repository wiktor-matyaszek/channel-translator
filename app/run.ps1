# Channel Translator launcher: finds or installs Python, prepares the environment and starts a task.
# Called by the .bat files:  run.ps1 <setup|translate|report|suggest-languages|undo|video-list|dub-install|dub-generate|dub-upload|schedule-on|schedule-off> [args]
# No param() block on purpose: it would make PowerShell swallow options like -v (as -Verbose).
$Task = if ($args.Count -gt 0) { [string]$args[0] } else { "" }
$Rest = @($args | Select-Object -Skip 1)

$App  = $PSScriptRoot
$Root = Split-Path $App -Parent
$Data = Join-Path $Root "data"
Set-Location $Root
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
$Py    = Join-Path $App ".venv\Scripts\python.exe"
$PyDub = Join-Path $App ".venv-dub\Scripts\python.exe"

function Test-Polish {
    $cfg = Join-Path $Data "config.toml"
    if (Test-Path $cfg) { return [bool](Select-String -Path $cfg -Pattern '^\s*ui_language\s*=\s*"pl"' -Quiet) }
    return ((Get-Culture).TwoLetterISOLanguageName -eq "pl")
}
$PL = Test-Polish
function M([string]$pl, [string]$en) { if ($PL) { $pl } else { $en } }

function Update-PathFromRegistry {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}

# Returns the path of a Python interpreter in the wanted version range, or $null.
function Find-Python([string]$Version) {
    $check = "import sys; v = sys.version_info; ok = v >= (3, 11) if '$Version' == '3' else '%d.%d' % v[:2] == '$Version'; print(sys.executable if ok else '')"
    $tries = @(@("py", "-$Version"), @("python"))
    foreach ($t in $tries) {
        $exe = $t[0]; $args2 = @($t | Select-Object -Skip 1)
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        try { $out = & $exe @args2 -c $check 2>$null } catch { continue }
        if ($LASTEXITCODE -eq 0 -and $out -and (Test-Path ([string]$out).Trim())) { return ([string]$out).Trim() }
    }
    $pattern = if ($Version -eq "3") { "Python3*" } else { "Python" + $Version.Replace(".", "") }
    foreach ($base in @("$env:LOCALAPPDATA\Programs\Python", "$env:ProgramFiles")) {
        $found = Get-ChildItem -Path $base -Filter $pattern -Directory -ErrorAction SilentlyContinue |
            Sort-Object Name -Descending | ForEach-Object { Join-Path $_.FullName "python.exe" } | Where-Object { Test-Path $_ }
        foreach ($f in $found) {
            $out = & $f -c $check 2>$null
            if ($out) { return ([string]$out).Trim() }
        }
    }
    return $null
}

function Get-Python([string]$Version, [string]$WingetId) {
    $p = Find-Python $Version
    if ($p) { return $p }
    Write-Host (M "Nie znalazłem Pythona $Version. Instaluję go (winget). Jeśli pojawi się pytanie o zgodę, potwierdź." `
                  "Python $Version not found. Installing it (winget). If asked to agree to terms, confirm.")
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Write-Host (M "Brak programu winget. Zainstaluj Pythona ręcznie ze strony python.org (zaznacz 'Add python.exe to PATH'), potem uruchom ten plik ponownie." `
                      "winget is missing. Install Python from python.org (tick 'Add python.exe to PATH'), then run this file again.") -ForegroundColor Red
        Start-Process "https://www.python.org/downloads/windows/"
        exit 1
    }
    winget install --id $WingetId -e --scope user
    Update-PathFromRegistry
    $p = Find-Python $Version
    if (-not $p) {
        Write-Host (M "Python zainstalowany, ale jeszcze niewidoczny. Zamknij to okno i uruchom plik ponownie." `
                      "Python installed but not visible yet. Close this window and run the file again.") -ForegroundColor Yellow
        exit 1
    }
    return $p
}

# Creates the virtual environment, and (re)installs packages when the requirements file changed.
function Initialize-Venv([string]$VenvPy, [string]$Requirements, [string]$Version, [string]$WingetId) {
    $venvDir = Split-Path (Split-Path $VenvPy -Parent) -Parent
    if (-not (Test-Path $VenvPy)) {
        $base = Get-Python $Version $WingetId
        Write-Host (M "Tworzę środowisko Pythona (jednorazowo)..." "Creating the Python environment (once)...")
        & $base -m venv $venvDir
        if (-not (Test-Path $VenvPy)) { Write-Host (M "Nie udało się utworzyć środowiska." "Could not create the environment.") -ForegroundColor Red; exit 1 }
    }
    $hash = (Get-FileHash $Requirements -Algorithm SHA256).Hash
    $marker = Join-Path $venvDir "installed.txt"
    if (-not (Test-Path $marker) -or (Get-Content $marker -Raw).Trim() -ne $hash) {
        Write-Host (M "Instaluję potrzebne biblioteki (kilka minut przy pierwszym razie)..." "Installing the required libraries (a few minutes the first time)...")
        & $VenvPy -m pip install --upgrade pip --quiet --disable-pip-version-check
        & $VenvPy -m pip install -r $Requirements --quiet --disable-pip-version-check
        if ($LASTEXITCODE -ne 0) { Write-Host (M "Instalacja bibliotek nieudana (sprawdź internet i spróbuj ponownie)." "Installing libraries failed (check the internet and try again).") -ForegroundColor Red; exit 1 }
        Set-Content -Path $marker -Value $hash
    }
}

function Assert-Configured {
    if (-not (Test-Path $Py) -or -not (Test-Path (Join-Path $Data "config.toml"))) {
        Write-Host (M "Channel Translator nie jest jeszcze skonfigurowany. Kliknij dwa razy '1 - Setup.bat'." `
                      "Channel Translator is not set up yet. Double-click '1 - Setup.bat'.") -ForegroundColor Yellow
        exit 1
    }
}

switch ($Task) {
    "setup" {
        Initialize-Venv $Py (Join-Path $App "requirements.txt") "3" "Python.Python.3.13"
        & $Py (Join-Path $App "setup_wizard.py") @Rest
        exit $LASTEXITCODE
    }
    "translate" {
        Assert-Configured
        Initialize-Venv $Py (Join-Path $App "requirements.txt") "3" "Python.Python.3.13"
        & $Py (Join-Path $App "translate.py") @Rest
        $code = $LASTEXITCODE
        # --translations sends one video's titles from a file: captions stay for the normal run
        if ($Rest -contains "--translations") { }
        elseif ($Rest -contains "--dry-run") { & $Py (Join-Path $App "captions.py") --dry-run }
        elseif (-not ($Rest -contains "--auth-only")) { & $Py (Join-Path $App "captions.py") }
        exit $code
    }
    "report" {
        Assert-Configured
        Initialize-Venv $Py (Join-Path $App "requirements.txt") "3" "Python.Python.3.13"
        & $Py (Join-Path $App "report.py") @Rest
        exit $LASTEXITCODE
    }
    "suggest-languages" {
        Assert-Configured
        Initialize-Venv $Py (Join-Path $App "requirements.txt") "3" "Python.Python.3.13"
        & $Py (Join-Path $App "setup_wizard.py") --suggest-languages
        exit $LASTEXITCODE
    }
    "undo" {
        Assert-Configured
        Initialize-Venv $Py (Join-Path $App "requirements.txt") "3" "Python.Python.3.13"
        & $Py (Join-Path $App "undo.py") @Rest
        exit $LASTEXITCODE
    }
    "video-list" {
        Assert-Configured
        & $Py (Join-Path $App "captions.py") --video-list @Rest
        exit $LASTEXITCODE
    }
    "dub-install" {
        Assert-Configured
        if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
            Write-Host (M "Instaluję ffmpeg (winget)..." "Installing ffmpeg (winget)...")
            winget install --id Gyan.FFmpeg -e
            Update-PathFromRegistry
        }
        Initialize-Venv $PyDub (Join-Path $App "requirements-dub.txt") "3.12" "Python.Python.3.12"
        Write-Host (M "Gotowe. Nagraj 10-20 s swojego głosu (bez muzyki) i zapisz jako data\voice_sample.wav." `
                      "Done. Record 10-20 s of your voice (no music) and save it as data\voice_sample.wav.") -ForegroundColor Green
    }
    "dub-generate" {
        Assert-Configured
        if (-not (Test-Path $PyDub)) { Write-Host (M "Najpierw: advanced\Install dubbing.bat" "First run: advanced\Install dubbing.bat") -ForegroundColor Yellow; exit 1 }
        $host.UI.RawUI.WindowTitle = (M "Dubbing - nie zamykaj" "Dubbing - keep open")
        & $PyDub -X utf8 (Join-Path $App "dub.py") --all @Rest
        exit $LASTEXITCODE
    }
    "dub-upload" {
        Assert-Configured
        & $Py (Join-Path $App "upload_dub.py") @Rest
        exit $LASTEXITCODE
    }
    "schedule-on" {
        Assert-Configured
        $self = Join-Path $App "run.ps1"
        $action = New-ScheduledTaskAction -Execute "powershell.exe" `
            -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$self`" translate" -WorkingDirectory $Root
        $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).Date.AddHours(8) -RepetitionInterval (New-TimeSpan -Hours 3)
        $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
            -RunOnlyIfNetworkAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)
        Register-ScheduledTask -TaskName "Channel-Translator-auto" -Action $action -Trigger $trigger -Settings $settings `
            -Description "Channel Translator: translations every 3 hours" -Force | Out-Null
        Write-Host (M "Włączone: tłumaczenie co 3 godziny. Logi: data\logs\channel-translator.log" "On: translation every 3 hours. Logs: data\logs\channel-translator.log") -ForegroundColor Green
    }
    "schedule-off" {
        Unregister-ScheduledTask -TaskName "Channel-Translator-auto" -Confirm:$false -ErrorAction SilentlyContinue
        Write-Host (M "Wyłączone." "Off.")
    }
    default { Write-Host "Unknown task: $Task" -ForegroundColor Red; exit 2 }
}

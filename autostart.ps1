# Starts Ollama and the Lingo Tutor server in the background (no window). Run at login by the "Lingo Tutor"
# scheduled task (see install-autostart.ps1). Safe to run again: it skips whatever is already running.
$here = $PSScriptRoot
$ollama = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
if ((Test-Path $ollama) -and -not (Get-Process ollama -ErrorAction SilentlyContinue)) {
    Start-Process $ollama -ArgumentList 'serve' -WindowStyle Hidden
    Start-Sleep 5
}
$venv = Join-Path $here 'voice-venv\Scripts\python.exe'
$py = if (Test-Path $venv) { $venv } else { 'py' }
$port = if ($env:LINGO_PORT) { [int]$env:LINGO_PORT } else { 8090 }
if (-not (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process $py -ArgumentList 'server.py' -WorkingDirectory $here -WindowStyle Hidden
}

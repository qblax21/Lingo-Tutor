# Starts Ollama and the Lingo Tutor server in the background (no window). Run at login by the "Lingo Tutor"
# scheduled task (see install-autostart.ps1). Safe to run again: it skips whatever is already running.
$here = $PSScriptRoot
$port = if ($env:LINGO_PORT) { [int]$env:LINGO_PORT } else { 8090 }
# Which web pages may talk to Ollama directly: this app on localhost, and its Tailscale https address (found at run time, port 10000
# unless LINGO_TS_PORT says otherwise). Everything else is refused. (The app itself reaches Ollama through server.py, which needs no origin.)
$origins = @("http://localhost:$port", "http://127.0.0.1:$port")
try {
    $dns = ((tailscale status --json | ConvertFrom-Json).Self.DNSName).TrimEnd('.')
    $tsPort = if ($env:LINGO_TS_PORT) { $env:LINGO_TS_PORT } else { 10000 }
    if ($dns) { $origins += "https://${dns}:$tsPort" }
} catch {}
$env:OLLAMA_ORIGINS = $origins -join ','
$ollama = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
if ((Test-Path $ollama) -and -not (Get-Process ollama -ErrorAction SilentlyContinue)) {
    Start-Process $ollama -ArgumentList 'serve' -WindowStyle Hidden
    Start-Sleep 5
}
$venv = Join-Path $here 'voice-venv\Scripts\python.exe'
$py = if (Test-Path $venv) { $venv } else { 'py' }
if (-not (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process $py -ArgumentList 'server.py' -WorkingDirectory $here -WindowStyle Hidden
}

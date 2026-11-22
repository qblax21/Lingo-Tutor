# Makes Ollama and the Lingo Tutor server start by themselves, hidden, when you log in to Windows.
#   powershell -ExecutionPolicy Bypass -File install-autostart.ps1            (install or refresh)
#   powershell -ExecutionPolicy Bypass -File install-autostart.ps1 -Remove    (undo)
param([switch]$Remove)
$name = 'Lingo Tutor'
if ($Remove) { Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue; "Removed the '$name' task."; return }
$action = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument "//B //Nologo `"$PSScriptRoot\autostart.vbs`""
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -StartWhenAvailable
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Force -Description 'Starts Ollama and the Lingo Tutor server at login' | Out-Null
"Installed. Ollama and the tutor server will start hidden at your next login (run: Start-ScheduledTask '$name' to start them now)."

' Runs autostart.ps1 with no console window at all (a hidden PowerShell can still flash a window for a moment).
Set fso = CreateObject("Scripting.FileSystemObject")
dir = fso.GetParentFolderName(WScript.ScriptFullName)
CreateObject("WScript.Shell").Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -File """ & dir & "\autostart.ps1""", 0, False

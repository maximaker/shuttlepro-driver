# One-line install/update for Windows:
#   irm https://raw.githubusercontent.com/maximaker/shuttlepro-driver/main/get.ps1 | iex
$d = "$HOME\shuttlepro"
New-Item -ItemType Directory -Force $d | Out-Null
$zip = "$env:TEMP\shuttlepro.zip"; $tmp = "$env:TEMP\shuttlepro-src"
Invoke-WebRequest https://github.com/maximaker/shuttlepro-driver/archive/refs/heads/main.zip -OutFile $zip
Remove-Item -Recurse -Force $tmp -EA 0; Expand-Archive $zip $tmp -Force
Get-Process python*, pythonw* -EA 0 | ? { $_.Path -like "$d*" } | Stop-Process -Force
Copy-Item -Recurse -Force "$tmp\shuttlepro-driver-main\*" $d
Remove-Item -Recurse -Force $tmp, $zip
powershell -NoProfile -ExecutionPolicy Bypass -File "$d\install-windows.ps1"

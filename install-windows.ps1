# Sets up (or updates) ShuttlePRO on Windows. Run from the app folder.
$ErrorActionPreference = "Stop"
$d = $PSScriptRoot; Set-Location $d
Get-Process python*, pythonw* -EA 0 | ? { $_.Path -like "$d*" } | Stop-Process -Force
$py = "$env:LOCALAPPDATA\Programs\Python\Launcher\py.exe"
if (-not (Test-Path $py) -and -not (Get-Command py -EA 0)) {
  Write-Host "Installing Python..."
  $i = "$env:TEMP\py-setup.exe"
  Invoke-WebRequest https://www.python.org/ftp/python/3.13.3/python-3.13.3-amd64.exe -OutFile $i
  Start-Process $i -ArgumentList '/quiet','InstallAllUsers=0','PrependPath=1','Include_launcher=1' -Wait
}
if (-not (Test-Path $py)) { $py = 'py' }
if (-not (Test-Path venv)) { & $py -m venv venv }
Write-Host "Installing parts..."
& .\venv\Scripts\python.exe -m pip install -q --disable-pip-version-check -r requirements.txt
# Old settings from earlier versions are kept as config.old.json; the new layout starts fresh.
if ((Test-Path config.json) -and -not (Select-String -Quiet -Path config.json -Pattern '"auto_switch"')) {
  Move-Item -Force config.json config.old.json
}
$desk = [Environment]::GetFolderPath('Desktop')
Remove-Item "$desk\ShuttlePRO.bat" -EA 0
$l = (New-Object -ComObject WScript.Shell).CreateShortcut("$desk\ShuttlePRO.lnk")
$l.TargetPath = "$d\venv\Scripts\pythonw.exe"; $l.Arguments = "shuttle.py"
$l.WorkingDirectory = $d; $l.IconLocation = "$d\shuttle.ico"; $l.Description = "ShuttlePRO driver"
$l.Save()
Start-Process "$desk\ShuttlePRO.lnk"
Write-Host "Done. ShuttlePRO is running: look for its icon next to the clock."

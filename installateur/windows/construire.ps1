# Fabrique installateur\windows\sortie\Atelier-histoires-installation.exe (lancé par GitHub, voir .github/workflows/windows.yml).
# Il faut : l'appli déjà construite (appli\dist), Visual Studio et Inno Setup 6.5 ou plus.
param([string]$Version = "0.0.0")
$ErrorActionPreference = "Stop"
$racine = Resolve-Path "$PSScriptRoot\..\.."
$paquet = "$PSScriptRoot\paquet"
Remove-Item $paquet -Recurse -Force -ErrorAction SilentlyContinue
New-Item $paquet -ItemType Directory | Out-Null

# Python, copié tel quel : rien à installer chez la personne
$python = "3.13.17"
$empreinte = "dce409744b088f94c6e37ba41f8100c384c27e029e843237364c602d30d475e5"
$archive = "$env:TEMP\python.zip"
Invoke-WebRequest "https://api.nuget.org/v3-flatcontainer/python/$python/python.$python.nupkg" -OutFile $archive
if ((Get-FileHash $archive -Algorithm SHA256).Hash -ne $empreinte) { throw "Python : fichier inattendu" }
Expand-Archive $archive "$env:TEMP\python" -Force
Copy-Item "$env:TEMP\python\tools" "$paquet\python" -Recurse
& "$paquet\python\python.exe" -m pip install --no-warn-script-location --disable-pip-version-check -r "$racine\requirements.txt"
if ($LASTEXITCODE) { throw "pip a échoué" }

# Bibliothèques Microsoft que tous les Windows n'ont pas (Piper et les moteurs en ont besoin)
$vs = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -property installationPath
$redist = Get-ChildItem "$vs\VC\Redist\MSVC\*\x64\Microsoft.VC*.CRT", "$vs\VC\Redist\MSVC\*\x64\Microsoft.VC*.OpenMP" -Directory
if (-not $redist) { throw "bibliothèques Visual C++ introuvables" }
$redist | ForEach-Object { Copy-Item "$_\*.dll" "$paquet\python" -Force }

# L'Atelier
foreach ($d in "base", "conteur", "docs", "images") { Copy-Item "$racine\$d" "$paquet\$d" -Recurse }
New-Item "$paquet\appli" -ItemType Directory | Out-Null
Copy-Item "$racine\appli\dist" "$paquet\appli\dist" -Recurse
Copy-Item "$racine\atelier.py", "$racine\moteurs.py", "$racine\README.md", "$racine\LICENSE", "$PSScriptRoot\atelier.ico" $paquet
Get-ChildItem $paquet -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force

$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 7\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup introuvable" }
& $iscc " $iscc /Q "/DVersion=$Version" "$PSScriptRoot\atelier.iss"
if ($LASTEXITCODE) { throw "Inno Setup a échoué" }

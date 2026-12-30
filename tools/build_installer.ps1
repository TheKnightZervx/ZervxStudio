$ErrorActionPreference = "Stop"

$version = (Get-Content "zervx_ai_editor/VERSION" -Raw).Trim()
if ($version -notmatch '^\d+\.\d+\.\d+([+-][0-9A-Za-z.-]+)?$') {
    throw "Invalid application version: $version"
}

$programFilesX86 = [Environment]::GetEnvironmentVariable("ProgramFiles(x86)")
$compiler = Join-Path $programFilesX86 "Inno Setup 6\ISCC.exe"
if (!(Test-Path $compiler)) {
    $compiler = Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"
}
if (!(Test-Path $compiler)) {
    throw "Inno Setup 6 compiler (ISCC.exe) was not found."
}

& $compiler "/DAppVersion=$version" "tools/installer.iss"
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup failed with exit code $LASTEXITCODE"
}

$installer = "dist/installer/ZervxAiEditor-Setup.exe"
if (!(Test-Path $installer)) {
    throw "Inno Setup did not create $installer"
}

$installDir = Join-Path $env:TEMP "ZervxAiEditor-Installer-Smoke"
$dataDir = Join-Path $env:TEMP "ZervxAiEditor-Installer-Smoke-Data"
foreach ($path in @($installDir, $dataDir)) {
    if (Test-Path $path) { Remove-Item $path -Recurse -Force }
}

$env:ZERVX_HOME = $dataDir
& $installer /VERYSILENT /SUPPRESSMSGBOXES /NORESTART "/DIR=$installDir"
if ($LASTEXITCODE -ne 0) {
    throw "Silent installer test failed with exit code $LASTEXITCODE"
}

$installedExe = Join-Path $installDir "ZervxAiEditor.exe"
if (!(Test-Path $installedExe)) {
    throw "Installer did not place ZervxAiEditor.exe in the install directory"
}
& $installedExe --self-test
if ($LASTEXITCODE -ne 0) {
    throw "Installed application failed its desktop startup smoke test"
}

$uninstaller = Join-Path $installDir "unins000.exe"
if (!(Test-Path $uninstaller)) {
    throw "Installer did not create its uninstaller"
}
& $uninstaller /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
if ($LASTEXITCODE -ne 0) {
    throw "Silent uninstall test failed with exit code $LASTEXITCODE"
}
if (Test-Path $installedExe) {
    throw "Uninstaller did not remove the application executable"
}
if (!(Test-Path $dataDir)) {
    throw "Uninstall unexpectedly removed user data"
}

Remove-Item $installDir -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item $dataDir -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item Env:ZERVX_HOME -ErrorAction SilentlyContinue
Write-Host "Unsigned installer built, installed, launched and uninstalled successfully."

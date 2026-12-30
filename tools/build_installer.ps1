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
Write-Host "Installing test build to: $installDir"
$installArguments = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /DIR=`"$installDir`""
$installProcess = Start-Process -FilePath (Resolve-Path $installer).Path -ArgumentList $installArguments -Wait -PassThru
if ($installProcess.ExitCode -ne 0) {
    throw "Silent installer test failed with exit code $($installProcess.ExitCode)"
}

$installedExe = Join-Path $installDir "ZervxAiEditor.exe"
if (!(Test-Path $installedExe)) {
    throw "Installer did not place ZervxAiEditor.exe in the install directory"
}
$smokeProcess = Start-Process -FilePath (Resolve-Path $installedExe).Path -ArgumentList "--self-test" -Wait -PassThru
if ($smokeProcess.ExitCode -ne 0) {
    throw "Installed application failed its desktop startup smoke test with exit code $($smokeProcess.ExitCode)"
}
# The frozen GUI process can briefly remain after Tk destroys its root window.
# This runner is isolated to the installer smoke test, so close any leftover
# instance before verifying that uninstall removes the application files.
Get-Process -Name "ZervxAiEditor" -ErrorAction SilentlyContinue |
    Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 500

$uninstaller = Join-Path $installDir "unins000.exe"
if (!(Test-Path $uninstaller)) {
    throw "Installer did not create its uninstaller"
}
$uninstallLog = Join-Path $env:TEMP "ZervxAiEditor-uninstall-smoke.log"
$uninstallArguments = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG="' + $uninstallLog + '"'
$uninstallProcess = Start-Process -FilePath $uninstaller -ArgumentList $uninstallArguments -Wait -PassThru
if ($uninstallProcess.ExitCode -ne 0) {
    throw "Silent uninstall test failed with exit code $($uninstallProcess.ExitCode)"
}
# Wait for the tested process to release its image handle, and only stop a
# remaining process whose executable path belongs to this isolated test install.
$deadline = (Get-Date).AddSeconds(10)
do {
    $runningApp = Get-Process -Name "ZervxAiEditor" -ErrorAction SilentlyContinue
    if (!$runningApp -and !(Test-Path $installedExe)) { break }
    Start-Sleep -Milliseconds 250
} while ((Get-Date) -lt $deadline)
if (Test-Path $installedExe) {
    if ($runningApp) {
        $runningApp | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 500
    }
    if (Test-Path $installedExe) {
        if (Test-Path $uninstallLog) { Get-Content $uninstallLog -Tail 60 | Write-Host }
        throw "Uninstaller did not remove the application executable (see uninstall log above)"
    }
}
if (!(Test-Path $dataDir)) {
    throw "Uninstall unexpectedly removed user data"
}

Remove-Item $installDir -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item $dataDir -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item Env:ZERVX_HOME -ErrorAction SilentlyContinue
Write-Host "Unsigned installer built, installed, launched and uninstalled successfully."

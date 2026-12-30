$ErrorActionPreference = "Stop"

# Build a portable Windows x64 application folder. FFmpeg remains a user-installed dependency.
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller

if (Test-Path "build") { Remove-Item "build" -Recurse -Force }
if (Test-Path "dist/ZervxAiEditor") { Remove-Item "dist/ZervxAiEditor" -Recurse -Force }

python -m PyInstaller --noconfirm --clean --windowed --onedir `
  --name ZervxAiEditor `
  --collect-all customtkinter `
  --collect-all PIL `
  --collect-all cv2 `
  --add-data "zervx_ai_editor/VERSION;zervx_ai_editor" `
  zervx_ai_editor/__main__.py

$exe = "dist/ZervxAiEditor/ZervxAiEditor.exe"
if (!(Test-Path $exe)) {
    throw "PyInstaller did not create $exe"
}
if (!(Test-Path "dist/ZervxAiEditor/_internal")) {
    throw "PyInstaller output is incomplete: _internal folder is missing"
}
$version = & $exe --version
if ($LASTEXITCODE -ne 0) {
    throw "The packaged application failed its --version startup check"
}
$expectedVersion = (Get-Content "zervx_ai_editor/VERSION" -Raw).Trim()
if ($version.Trim() -ne $expectedVersion) {
    throw "Packaged version mismatch: expected $expectedVersion, got $version"
}
Write-Host "Portable build created and startup check passed: $exe"

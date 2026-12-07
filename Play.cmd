@echo off
setlocal
cd /d "%~dp0"
set "TARKOV_ASSET_ROOT=%CD%\Assets"
set "PATH=%CD%\vcpkg_installed\x64-windows\bin;%PATH%"
if not exist "%CD%\Project_Tarkov\x64\Release\Project_Tarkov.exe" (
  echo Release executable missing. Run Tools\SetupWorkspace.ps1 -Build -Configuration Release first.
  pause
  exit /b 1
)
start "" /D "%CD%\Project_Tarkov\x64\Release" "%CD%\Project_Tarkov\x64\Release\Project_Tarkov.exe"

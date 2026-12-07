@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
rem This machine's PDB writer is mismatched; keep normal optimization and skip link PDB output.
set "_LINK_=/DEBUG:NONE"
"C:\Program Files\Microsoft Visual Studio\2022\Community\MSBuild\Current\Bin\MSBuild.exe" Project_Tarkov.sln /m /p:Configuration=%1 /p:Platform=x64 /p:VcpkgEnableManifest=true /p:VcpkgManifestInstall=false /v:minimal /nologo
exit /b %errorlevel%

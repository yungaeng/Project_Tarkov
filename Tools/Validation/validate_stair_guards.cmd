@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
if not exist ".build\qa" mkdir ".build\qa"
cl /nologo /std:c++17 /EHsc /utf-8 /I"vcpkg_installed\x64-windows\include" Tools\Validation\validate_stair_guards.cpp /Fo".build\qa\validate_stair_guards.obj" /Fe".build\qa\validate_stair_guards.exe" /link /INCREMENTAL:NO
if errorlevel 1 exit /b 1
".build\qa\validate_stair_guards.exe"
exit /b %errorlevel%

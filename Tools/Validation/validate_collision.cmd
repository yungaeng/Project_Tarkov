@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
if not exist ".build\collision" mkdir ".build\collision"
cl /nologo /std:c++17 /O2 /EHsc /MD /utf-8 /I"vcpkg_installed\x64-windows\include" /I"Project_Tarkov\src\Physics" Project_Tarkov\Tests\collision_test.cpp /Fo".build\collision\test.obj" /Fe".build\collision\test.exe" /link /INCREMENTAL:NO /DEBUG:NONE
if errorlevel 1 exit /b 1
".build\collision\test.exe"
exit /b %errorlevel%

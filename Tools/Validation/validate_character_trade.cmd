@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set "PATH=%CD%\vcpkg_installed\x64-windows\bin;%PATH%"
if not exist ".build\character-trade-20261212" mkdir ".build\character-trade-20261212"
powershell -NoProfile -Command "Get-ChildItem 'Project_Tarkov/x64/Release/obj/Project_Tarkov' -Filter *.obj | Where-Object {$_.Name -ne 'main.obj'} | ForEach-Object {'\"'+$_.FullName+'\"'} | Set-Content '.build/character-trade-20261212/objects.rsp'"
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /O2 /EHsc /MD /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" /I"Project_Tarkov\src" Tools\Validation\validate_character_trade.cpp /Fo".build\character-trade-20261212/validation.obj" /Fe".build\character-trade-20261212/validate.exe" @.build\character-trade-20261212\objects.rsp /link /LIBPATH:"vcpkg_installed\x64-windows\lib" imgui.lib glad.lib glfw3dll.lib assimp-vc143-mt.lib opengl32.lib user32.lib gdi32.lib gdiplus.lib shell32.lib dbghelp.lib /INCREMENTAL:NO /DEBUG:NONE
if errorlevel 1 exit /b 1
".build\character-trade-20261212\validate.exe"
exit /b %errorlevel%

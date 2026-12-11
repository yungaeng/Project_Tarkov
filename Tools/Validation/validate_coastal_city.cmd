@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set "PATH=%CD%\vcpkg_installed\x64-windows\bin;%PATH%"
if not exist ".build\coastal-city-20261211" mkdir ".build\coastal-city-20261211"
powershell -NoProfile -Command "Get-ChildItem 'Project_Tarkov/x64/Release/obj/Project_Tarkov' -Filter *.obj | Where-Object {$_.Name -ne 'main.obj'} | ForEach-Object {'\"'+$_.FullName+'\"'} | Set-Content '.build/coastal-city-20261211/objects.rsp'"
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /O2 /EHsc /MD /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" /I"Project_Tarkov\src" Tools\Validation\validate_coastal_city.cpp /Fo".build\coastal-city-20261211\validation.obj" /Fe".build\coastal-city-20261211\validate.exe" @.build\coastal-city-20261211\objects.rsp /link /LIBPATH:"vcpkg_installed\x64-windows\lib" imgui.lib glad.lib glfw3dll.lib assimp-vc143-mt.lib opengl32.lib user32.lib gdi32.lib gdiplus.lib shell32.lib dbghelp.lib /INCREMENTAL:NO /DEBUG:NONE
if errorlevel 1 exit /b 1
".build\coastal-city-20261211\validate.exe"
exit /b %errorlevel%

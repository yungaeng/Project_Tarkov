@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set "PATH=%CD%\vcpkg_installed\x64-windows\debug\bin;%PATH%"
if not exist ".build\character-compatibility-20261201" mkdir ".build\character-compatibility-20261201"
powershell -NoProfile -Command "Get-ChildItem 'Project_Tarkov/x64/Debug/obj/Project_Tarkov' -Filter *.obj | Where-Object {$_.Name -ne 'main.obj'} | ForEach-Object {'\"'+$_.FullName+'\"'} | Set-Content '.build/character-compatibility-20261201/objects.rsp'"
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /MDd /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" /I"Project_Tarkov\src" Tools\Validation\validate_six_head_weapons.cpp /Fo".build\character-compatibility-20261201\validation.obj" /Fe".build\character-compatibility-20261201\validate_weapons.exe" @.build\character-compatibility-20261201\objects.rsp /link /LIBPATH:"vcpkg_installed\x64-windows\debug\lib" imguid.lib glad.lib glfw3dll.lib assimp-vc143-mtd.lib opengl32.lib user32.lib gdi32.lib shell32.lib /INCREMENTAL:NO
if errorlevel 1 exit /b 1
".build\character-compatibility-20261201\validate_weapons.exe" %*
exit /b %errorlevel%

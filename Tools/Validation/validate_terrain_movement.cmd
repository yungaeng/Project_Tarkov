@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set "PATH=%CD%\vcpkg_installed\x64-windows\debug\bin;%PATH%"
set "TARKOV_SAVE_ROOT=%CD%\.build\character-backlog-20261202\terrain-isolated-save"
cl /nologo /std:c++17 /EHsc /MDd /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" /I"Project_Tarkov\src" Tools\Validation\validate_terrain_movement.cpp /Fo".build\character-backlog-20261202\terrain.obj" /Fe".build\character-backlog-20261202\terrain.exe" @.build\character-compatibility-20261201\objects.rsp /link /LIBPATH:"vcpkg_installed\x64-windows\debug\lib" imguid.lib glad.lib glfw3dll.lib assimp-vc143-mtd.lib opengl32.lib user32.lib gdi32.lib shell32.lib /INCREMENTAL:NO
if errorlevel 1 exit /b 1
".build\character-backlog-20261202\terrain.exe"
exit /b %errorlevel%

@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set "PATH=%CD%\vcpkg_installed\x64-windows\bin;%PATH%"
set "TARKOV_ASSET_ROOT=%CD%\Project_Tarkov\x64\Release\Assets"
if not exist ".build\character-replacement-20261207" mkdir ".build\character-replacement-20261207"
powershell -NoProfile -Command "Get-ChildItem 'Project_Tarkov/x64/Release/obj/Project_Tarkov' -Filter *.obj | Where-Object {$_.Name -ne 'main.obj'} | ForEach-Object {'\"'+$_.FullName+'\"'} | Set-Content '.build/character-replacement-20261207/release-objects.rsp'"
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /O2 /EHsc /MD /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" /I"Project_Tarkov\src" Tools\Validation\validate_six_head_weapons.cpp /Fo".build\character-replacement-20261207\release-validation.obj" /Fe".build\character-replacement-20261207\validate_release.exe" @.build\character-replacement-20261207\release-objects.rsp /link /LIBPATH:"vcpkg_installed\x64-windows\lib" imgui.lib glad.lib glfw3dll.lib assimp-vc143-mt.lib opengl32.lib user32.lib gdi32.lib gdiplus.lib shell32.lib dbghelp.lib /INCREMENTAL:NO /DEBUG:NONE
if errorlevel 1 exit /b 1
".build\character-replacement-20261207\validate_release.exe" %*
exit /b %errorlevel%

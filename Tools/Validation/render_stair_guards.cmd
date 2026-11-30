@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set "PATH=%CD%\vcpkg_installed\x64-windows\debug\bin;%PATH%"
if not exist ".build\qa" mkdir ".build\qa"
cl /nologo /std:c++17 /EHsc /MDd /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" Tools\Validation\render_stair_guards.cpp Project_Tarkov\src\Game\World\HideoutMap.cpp Project_Tarkov\src\Game\World\HideoutLayout.cpp Project_Tarkov\src\Game\World\IndustrialLayout.cpp Project_Tarkov\src\Game\World\IndustrialZone.cpp Project_Tarkov\src\Game\World\IndustrialDetails.cpp Project_Tarkov\src\Graphics\WorldGeometry.cpp Project_Tarkov\src\Graphics\Renderer.cpp Project_Tarkov\src\Graphics\Texture.cpp Project_Tarkov\src\Core\RuntimePaths.cpp /Fo".build\qa\\" /Fe".build\qa\render_stair_guards.exe" /link /LIBPATH:"vcpkg_installed\x64-windows\debug\lib" glad.lib glfw3dll.lib opengl32.lib /INCREMENTAL:NO
if errorlevel 1 exit /b 1
".build\qa\render_stair_guards.exe"
exit /b %errorlevel%

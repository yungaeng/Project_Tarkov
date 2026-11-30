@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set "PATH=%CD%\vcpkg_installed\x64-windows\debug\bin;%PATH%"
if not exist ".build\recovery-graphics-20261130\obj" mkdir ".build\recovery-graphics-20261130\obj"
cl /nologo /std:c++17 /EHsc /MDd /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" /I"Project_Tarkov\src" Tools\Validation\validate_restored_graphics.cpp Project_Tarkov\src\Game\Character\Character.cpp Project_Tarkov\src\Game\Character\Player.cpp Project_Tarkov\src\Game\Combat\LootSystem.cpp Project_Tarkov\src\Game\Inventory\Inventory.cpp Project_Tarkov\src\Graphics\ModelLoader.cpp Project_Tarkov\src\Graphics\Renderer.cpp Project_Tarkov\src\Graphics\Texture.cpp Project_Tarkov\src\Graphics\WorldGeometry.cpp Project_Tarkov\src\Core\RuntimePaths.cpp Project_Tarkov\src\Game\World\IndustrialZone.cpp Project_Tarkov\src\Game\World\IndustrialDetails.cpp Project_Tarkov\src\Game\World\IndustrialLayout.cpp Project_Tarkov\src\Game\World\RaidMapResources.cpp /Fo".build\recovery-graphics-20261130\obj\\" /Fe".build\recovery-graphics-20261130\validate_graphics.exe" /link /LIBPATH:"vcpkg_installed\x64-windows\debug\lib" glad.lib assimp-vc143-mtd.lib glfw3dll.lib opengl32.lib user32.lib gdi32.lib shell32.lib /INCREMENTAL:NO
if errorlevel 1 exit /b 1
".build\recovery-graphics-20261130\validate_graphics.exe" %*
exit /b %errorlevel%

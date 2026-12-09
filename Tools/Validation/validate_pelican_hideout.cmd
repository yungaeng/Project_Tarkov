@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set "PATH=%CD%\vcpkg_installed\x64-windows\debug\bin;%PATH%"
cl /nologo /std:c++17 /EHsc /MDd /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" Tools\Validation\validate_pelican_hideout.cpp /Fo".build\save-recovery-20261130\pelican.obj" /Fe".build\save-recovery-20261130\validate_pelican.exe" /link ".build\save-recovery-20261130\obj\Hideout.obj" ".build\save-recovery-20261130\obj\Inventory.obj" ".build\save-recovery-20261130\obj\InventoryCommands.obj" ".build\save-recovery-20261130\obj\LootSystem.obj" ".build\save-recovery-20261130\obj\Player.obj" ".build\save-recovery-20261130\obj\Character.obj" ".build\save-recovery-20261130\obj\TradingSystem.obj" ".build\save-recovery-20261130\obj\Relationship.obj" ".build\save-recovery-20261130\obj\RuntimePaths.obj" "Project_Tarkov\x64\Debug\obj\Project_Tarkov\HideoutLayout.obj" ".build\save-recovery-20261130\obj\ModelLoader.obj" ".build\save-recovery-20261130\obj\Texture.obj" /LIBPATH:"vcpkg_installed\x64-windows\debug\lib" glad.lib assimp-vc143-mtd.lib opengl32.lib /INCREMENTAL:NO
if errorlevel 1 exit /b 1
set "TARKOV_SAVE_ROOT=%CD%\.build\save-recovery-20261130\pelican-%RANDOM%-%RANDOM%"
".build\save-recovery-20261130\validate_pelican.exe"
exit /b %errorlevel%

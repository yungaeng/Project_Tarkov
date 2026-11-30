@echo off
setlocal
cd /d "%~dp0..\.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
if not exist ".build\save-recovery-20261130\obj" mkdir ".build\save-recovery-20261130\obj"
cl /nologo /std:c++17 /EHsc /MDd /utf-8 /DGLFW_INCLUDE_NONE /I"vcpkg_installed\x64-windows\include" Tools\Validation\validate_save_compatibility.cpp Project_Tarkov\src\Game\Hideout\Hideout.cpp Project_Tarkov\src\Game\Inventory\Inventory.cpp Project_Tarkov\src\Game\Inventory\InventoryCommands.cpp Project_Tarkov\src\Game\Combat\LootSystem.cpp Project_Tarkov\src\Game\Character\Player.cpp Project_Tarkov\src\Game\Character\Character.cpp Project_Tarkov\src\Game\Trading\TradingSystem.cpp Project_Tarkov\src\Core\RuntimePaths.cpp /Fo".build\save-recovery-20261130\obj\\" /Fe".build\save-recovery-20261130\validate_save.exe" /link /INCREMENTAL:NO
if errorlevel 1 exit /b 1
set "TARKOV_SAVE_ROOT=%CD%\.build\save-recovery-20261130\regression-%RANDOM%-%RANDOM%"
".build\save-recovery-20261130\validate_save.exe"
exit /b %errorlevel%

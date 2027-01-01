@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ====================================================
echo            SBM AUTOMATED INSTALLER
echo ====================================================
echo.

if not exist "sbm.py" (
    echo [ERROR] Could not find sbm.py next to this installer.
    pause
    exit /b 1
)

set "INSTALL_DIR=%LOCALAPPDATA%\sbm-tools"

if not exist "%INSTALL_DIR%" (
    echo [+] Creating installation folder at %INSTALL_DIR%...
    mkdir "%INSTALL_DIR%"
) else (
    echo [*] Installation folder already exists. Updating files...
)

echo [+] Copying compiler scripts...
copy /Y "sbm.py" "%INSTALL_DIR%\" >nul
if exist "sbm2png.py" copy /Y "sbm2png.py" "%INSTALL_DIR%\" >nul

echo [+] Generating global terminal command wrappers...
(
echo @echo off
echo python "%INSTALL_DIR%\sbm.py" %%*
) > "%INSTALL_DIR%\sbm.bat"

(
echo @echo off
echo python "%INSTALL_DIR%\sbm2png.py" %%*
) > "%INSTALL_DIR%\sbm2png.bat"

echo [+] Registering global environment path...
powershell -NoProfile -Command "$dir = '%INSTALL_DIR%'; $p = [Environment]::GetEnvironmentVariable('Path', 'User'); if (($p -split ';') -notcontains $dir) { [Environment]::SetEnvironmentVariable('Path', ($dir + ';' + $p).TrimEnd(';'), 'User'); Write-Host '[SUCCESS] Added to User PATH.' } else { Write-Host '[*] Already in User PATH.' }"

echo.
echo ====================================================
echo SBM Installation complete!
echo Please restart your terminal window to apply changes.
echo You can now run 'sbm' or 'sbm2png'.
echo ====================================================
pause

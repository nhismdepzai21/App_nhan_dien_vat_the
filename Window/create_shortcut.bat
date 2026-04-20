@echo off
REM Script tao Shortcut tren Desktop

setlocal enabledelayedexpansion

set SCRIPT_DIR=%~dp0
set SHORTCUT_PATH=%USERPROFILE%\Desktop\Detected robot.lnk
set TARGET_BAT=%SCRIPT_DIR%run_robot.bat
set ICON_PATH=%SCRIPT_DIR%..\robot_follow_pi5\assets\logo.ico

echo Tao shortcut tren Desktop...

set VBS_FILE=%TEMP%\create_shortcut_temp.vbs

(
    echo Set oWS = WScript.CreateObject("WScript.Shell"^)
    echo sLinkFile = "%SHORTCUT_PATH%"
    echo Set oLink = oWS.CreateShortcut(sLinkFile^)
    echo oLink.TargetPath = "%TARGET_BAT%"
    echo oLink.WorkingDirectory = "%SCRIPT_DIR%"
    echo oLink.IconLocation = "%ICON_PATH%"
    echo oLink.Save
) > "%VBS_FILE%"

cscript.exe "%VBS_FILE%"

if errorlevel 1 (
    echo [LOI] Khong the tao shortcut
    del "%VBS_FILE%" >nul 2>&1
    pause
    exit /b 1
) else (
    echo [THANH CONG] Shortcut da duoc tao tren Desktop
    del "%VBS_FILE%" >nul 2>&1
    echo.
    timeout /t 2
)
endlocal

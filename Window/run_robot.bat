@echo off
REM ============================================
REM Script Chay Robot Control Application
REM Lay ngay: 07/04/2026
REM Chi chay ung dung (setup se duoc xu ly boi setup.bat)
REM ============================================

setlocal enabledelayedexpansion

REM Lay duong dan thu muc hien tai
set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%"
set VENV_DIR=%USERPROFILE%\.robot_control_venv
set VENV_ACTIVATE=%VENV_DIR%\Scripts\activate.bat
set VENV_PYTHON=%VENV_DIR%\Scripts\python.exe

echo.
echo ============================================
echo   Robot Control Application
echo ============================================
echo.

REM Kiem tra neu chua cai dat
if not exist "%VENV_PYTHON%" (
    echo [LOI] Chua tim thay virtual environment!
    echo.
    echo Vui long chay: setup.bat truoc
    echo.
    pause
    exit /b 1
)

if exist "%VENV_ACTIVATE%" (
    call "%VENV_ACTIVATE%" >nul 2>&1
)

"%VENV_PYTHON%" --version >nul 2>&1
if errorlevel 1 (
    echo [LOI] Khong the chay Python trong virtual environment!
    echo.
    echo Vui long chay lai: setup.bat
    echo.
    pause
    exit /b 1
)

"%VENV_PYTHON%" -c "import PyQt5.QtChart" >nul 2>&1
if errorlevel 1 (
    echo [LOI] Thieu package PyQt5.QtChart trong virtual environment!
    echo.
    echo Vui long chay lai: setup.bat
    echo.
    pause
    exit /b 1
)

echo [THANH CONG] Ung dung san sang
"%VENV_PYTHON%" --version
echo.

REM Chay ung dung
echo [DANG KHOI DONG] Ung dung...
echo.

"%VENV_PYTHON%" -u ..\robot_follow_pi5\robot_app\main.py ^
    --camera 0 ^
    --model ..\robot_follow_pi5\robot_app\models\pro.onnx ^
    --resolution 640x480 ^
    --fps 15

if errorlevel 1 (
    echo.
    echo [LOI] Ung dung da dung.
    echo.
    pause
)

endlocal
exit /b 0

@echo off
setlocal enabledelayedexpansion

set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%"

echo.
echo ============================================
echo   Cai Dat Robot Control Application
echo ============================================
echo.

REM ============================================
REM BUOC 1: KIEM TRA PYTHON
REM ============================================

echo [DANG KIEM TRA] Python...

python --version >nul 2>&1
if errorlevel 1 (
    echo [LOI] Chua cai Python. Hay cai truoc: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [THANH CONG] Python
python --version
echo.

REM ============================================
REM BUOC 1.5: TAO VENV (QUAN TRONG)
REM ============================================

echo [DANG TAO] Virtual environment...

set VENV_DIR=%USERPROFILE%\.robot_control_venv

if not exist "%VENV_DIR%\Scripts\activate.bat" (
    python -m venv "%VENV_DIR%"
)

call "%VENV_DIR%\Scripts\activate.bat"

echo [THANH CONG] VENV ready
echo.

REM ============================================
REM BUOC 2: UPDATE PIP
REM ============================================

echo [DANG CAP NHAT] pip...
python -m pip install --upgrade pip setuptools wheel >nul 2>&1

echo.

REM ============================================
REM BUOC 3: KIEM TRA PACKAGE
REM ============================================

set PACKAGES=
set NEED_PYQTCHART=

python -c "import PyQt5" 2>nul || set PACKAGES=!PACKAGES! PyQt5
python -c "import cv2" 2>nul || set PACKAGES=!PACKAGES! opencv-python
python -c "import onnxruntime" 2>nul || set PACKAGES=!PACKAGES! onnxruntime
python -c "import numpy" 2>nul || set PACKAGES=!PACKAGES! numpy
python -c "import qrcode, PIL" 2>nul || set PACKAGES=!PACKAGES! qrcode[pil]
python -c "import pyzbar" 2>nul || set PACKAGES=!PACKAGES! pyzbar
python -c "import tabulate" 2>nul || set PACKAGES=!PACKAGES! tabulate
python -c "import matplotlib" 2>nul || set PACKAGES=!PACKAGES! matplotlib
python -c "import scipy" 2>nul || set PACKAGES=!PACKAGES! scipy
python -c "import gpiozero" 2>nul || set PACKAGES=!PACKAGES! gpiozero
python -c "import pygame" 2>nul || set PACKAGES=!PACKAGES! pygame

python -c "import PyQt5.QtChart" 2>nul || set NEED_PYQTCHART=1

if defined PACKAGES (
    echo.
    echo [DANG CAI DAT]!PACKAGES!
    echo.

    for %%P in (!PACKAGES!) do (
        echo   Cai dat %%P...
        python -m pip install %%P --quiet || python -m pip install --no-cache-dir %%P --quiet
    )
)

echo.

REM ============================================
REM BUOC 4: PYQTCHART (BAT BUOC)
REM ============================================

echo [DANG KIEM TRA] PyQtChart...

if defined NEED_PYQTCHART (
    python -m pip install PyQtChart --only-binary :all: --quiet || ^
    python -m pip install PyQtChart --quiet

    python -c "import PyQt5.QtChart" 2>nul
    if errorlevel 1 (
        echo [LOI] Khong cai duoc PyQtChart
        pause
        exit /b 1
    )
)

echo [THANH CONG] PyQtChart OK
echo.

REM ============================================
REM BUOC 5: CHECK MODEL ONNX
REM ============================================

echo [THONG TIN] Su dung ONNX Runtime (khong PyTorch)
echo [INFO] Model type: ONNX (.onnx files)

echo.

REM ============================================
REM BUOC 6: KIEM TRA MODEL
REM ============================================

if not exist "..\robot_follow_pi5\robot_app\models\pro.onnx" (
    echo [CANH BAO] Thieu model pro.onnx
) else (
    echo [THANH CONG] Model OK
)

echo.
echo ============================================
echo   CAI DAT XONG
echo ============================================
echo.

pause
exit /b 0
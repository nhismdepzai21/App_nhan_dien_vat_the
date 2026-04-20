#!/bin/bash

##############################################
# Setup Script - Cai dat Python va Dependencies
# Cho: Robot Control Application
# Tao ngay: 07/04/2026
##############################################

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR" || exit 1

# VENV trong uHome de tranh loi tren /media
VENV_DIR="$HOME/.robot_control_venv"
LOG_FILE="$HOME/robot_setup.log"

pause_and_exit() {
    local code="${1:-1}"
    echo ""
    echo "Nhan Enter de dong cua so..."
    read
    exit "$code"
}

echo ""
echo "============================================"
echo "   Cai Dat Robot Control Application"
echo "============================================"
echo ""

##############################################
# BUOC 1: KIEM TRA PYTHON3
##############################################
echo "[DANG KIEM TRA] Python3..."

if ! command -v python3 >/dev/null 2>&1; then
    echo "[THONG BAO] Python3 chua duoc cai dat"
    echo "[DANG CAI DAT] Python3 va dependencies tu apt..."
    sudo apt-get update
    sudo apt-get install -y python3 python3-pip python3-venv || pause_and_exit 1
fi

echo "[THANH CONG] Python3"
python3 --version
echo ""

##############################################
# BUOC 2: CAI DAT SYSTEM DEPENDENCIES
##############################################
echo "[DANG CAI DAT] System dependencies..."
sudo apt-get update
sudo apt-get install -y \
    python3-pip \
    python3-venv \
    python3-dev \
    python3-pyqt5 \
    python3-pyqt5.qtchart \
    python3-opencv \
    build-essential \
    libopenblas-dev \
    liblapack-dev \
    libblas-dev \
    gfortran \
    v4l-utils \
    libfreetype6 \
    libpng-dev \
    pkg-config \
    libgpiod-dev \
    pulseaudio-utils \
    alsa-utils \
    ffmpeg || pause_and_exit 1

# Try to install pigpio (optional - may not be available on all systems)
echo "[INFO] Attempting to install pigpio (optional)..."
sudo apt-get install -y pigpio 2>/dev/null || echo "[CANH BAO] pigpio khong co san (optional)"

echo "[THANH CONG] System dependencies"
echo ""

##############################################
# BUOC 3: TAO / KICH HOAT VENV TRONG HOME
##############################################
echo "[DANG KIEM TRA] Virtual environment..."

# Neu venv hong thi xoa tao lai
if [ -d "$VENV_DIR" ] && [ ! -f "$VENV_DIR/bin/activate" ]; then
    echo "[CANH BAO] Venv cu bi loi, dang xoa tao lai..."
    rm -rf "$VENV_DIR"
fi

if [ ! -d "$VENV_DIR" ]; then
    echo "[DANG TAO] Virtual environment tai $VENV_DIR..."
    python3 -m venv --system-site-packages "$VENV_DIR" || pause_and_exit 1
fi

if [ ! -f "$VENV_DIR/bin/activate" ]; then
    echo "[LOI] Khong tim thay file activate: $VENV_DIR/bin/activate"
    pause_and_exit 1
fi

# shellcheck disable=SC1090
source "$VENV_DIR/bin/activate" || pause_and_exit 1

echo "[THANH CONG] Virtual environment co san"
echo ""

##############################################
# BUOC 4: CAP NHAT PIP
##############################################
echo "[DANG CAP NHAT] pip, setuptools, wheel..."
python -m pip install --upgrade pip setuptools wheel || true
echo ""

##############################################
# BUOC 5: CAI ONNXRUNTIME
##############################################
echo "[DANG KIEM TRA] onnxruntime..."

if ! python -c "import onnxruntime" 2>/dev/null; then
    echo "  - onnxruntime chua duoc cai dat"
    python -m pip install onnxruntime || python -m pip install --no-cache-dir onnxruntime
fi

python -c "import onnxruntime; print('ONNXRuntime OK')" || pause_and_exit 1
echo ""

##############################################
# BUOC 6: KIEM TRA CAC PACKAGE
##############################################
echo "[DANG KIEM TRA] Packages..."
python -c "import PyQt5; print('PyQt5 OK')" || pause_and_exit 1
python -c "import cv2; print('OpenCV OK')" || pause_and_exit 1

# PyQt5.QtChart sẽ được cài bằng pip sau nên không bắt buộc ở đây
if python -c "import PyQt5.QtChart" 2>/dev/null; then
    echo "PyQt5.QtChart OK"
else
    echo "[INFO] PyQt5.QtChart chưa cài - sẽ cài từ pip"
fi
echo ""

##############################################
# BUOC 7: CAI DAT PYTHON PACKAGES THEM
##############################################
echo "[DANG CAI DAT] Python packages..."
python -m pip install --upgrade pip >/dev/null 2>&1 || true
python -m pip install numpy scipy matplotlib qrcode[pil] pyzbar tabulate gpiozero pygame --quiet || true
echo ""

# Check PyQtChart (may be installed via apt-get)
echo "[DANG KIEM TRA] PyQt5.QtChart..."
if python -c "import PyQt5.QtChart; print('PyQt5.QtChart OK')" 2>/dev/null; then
    echo "[THANH CONG] PyQt5.QtChart da co san (tu apt hoac pip)"
else
    echo "  - PyQt5.QtChart chua co san - thu cai bang pip..."
    # Try to install pre-built binary to avoid compilation errors
    python -m pip install PyQtChart --only-binary :all: --quiet 2>/dev/null || \
    python -m pip install PyQtChart --quiet 2>/dev/null || \
    echo "[CANH BAO] PyQt5.QtChart khong the cai dat (optional - ung dung van co the chay)"
    
    # Final verification
    if python -c "import PyQt5.QtChart" 2>/dev/null; then
        echo "[THANH CONG] PyQt5.QtChart da cai dat thanh cong"
    else
        echo "[THONG TIN] PyQt5.QtChart khong available - se dung phuong an thay the"
    fi
fi
echo ""

##############################################
# SETUP HOAN TAT
##############################################
echo "============================================"
echo "   SETUP HOAN TAT"
echo "============================================"
echo ""
echo "[THANH CONG] Setup san sang de chay ung dung"
echo "Chay: ./run_robot.sh"
echo ""

##############################################
# Done
##############################################
echo "============================================"
echo "   Cai Dat Xong!"
echo "============================================"
echo ""
echo "[THONG TIN] Danh sach packages: xem file ../requirements.txt"
echo "Ban co the chay: ./run_robot.sh"
echo ""

pause_and_exit 0

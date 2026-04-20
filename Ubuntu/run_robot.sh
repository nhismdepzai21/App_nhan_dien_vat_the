#!/bin/bash

##############################################
# Script Chay Robot Control Application
# Chi chay ung dung (setup se duoc xu ly boi setup.sh)
# Tao ngay: 07/04/2026
##############################################

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR" || exit 1

# VENV trong Home
VENV_DIR="$HOME/.robot_control_venv"
MODEL_PATH="../robot_follow_pi5/robot_app/models/pro.onnx"
APP_PATH="../robot_follow_pi5/robot_app/main.py"
CAMERA_INDEX=0
RESOLUTION="640x480"
FPS=15
LOG_FILE="$HOME/run_robot.log"

pause_and_exit() {
    local code="${1:-1}"
    echo ""
    echo "Nhan Enter de dong cua so..."
    read
    exit "$code"
}

echo ""
echo "============================================"
echo "   Robot Control Application"
echo "============================================"
echo ""

##############################################
# KIEM TRA VENV VA DEPENDENCIES
##############################################
echo "[DANG KIEM TRA] Setup..."

if [ ! -f "$VENV_DIR/bin/activate" ]; then
    echo "[LOI] Virtual environment chua duoc tao"
    echo "Vui long chay: ./setup.sh trc"
    echo ""
    pause_and_exit 1
fi

# Kich hoat venv
# shellcheck disable=SC1090
source "$VENV_DIR/bin/activate" || pause_and_exit 1

# Kiem tra packages
echo "[DANG KIEM TRA] Packages..."
python -c "import PyQt5; print('PyQt5 OK')" || pause_and_exit 1
python -c "import cv2; print('OpenCV OK')" || pause_and_exit 1
python -c "import onnxruntime; print('ONNXRuntime OK')" || pause_and_exit 1

echo "[THANH CONG] Setup san sang"
python --version
echo ""

##############################################
# KIEM TRA MODEL VA APP
##############################################
echo "[DANG KIEM TRA] Model va App..."
echo "Thu muc ung dung: $SCRIPT_DIR"
echo "Model: $MODEL_PATH"
echo "App: $APP_PATH"
echo ""

[ -f "$MODEL_PATH" ] || { echo "[LOI] Khong tim thay model: $MODEL_PATH"; pause_and_exit 1; }
[ -f "$APP_PATH" ] || { echo "[LOI] Khong tim thay file chay app: $APP_PATH"; pause_and_exit 1; }

echo "[THANH CONG] Da tim thay model va file app"
echo ""

##############################################
# KIEM TRA CAMERA
##############################################
echo "[DANG KIEM TRA] Camera..."

if ls /dev/video* >/dev/null 2>&1; then
    ls -l /dev/video*
else
    echo "[LOI] Khong tim thay camera trong /dev/video*"
    pause_and_exit 1
fi

echo ""
echo "[THONG TIN] Danh sach camera:"
v4l2-ctl --list-devices 2>/dev/null || echo "[CANH BAO] Khong liet ke duoc bang v4l2-ctl"
echo ""

##############################################
# CHAY UNG DUNG
##############################################
echo "============================================"
echo "   Robot Control Application"
echo "============================================"
echo ""
echo "[DANG KHOI DONG] Ung dung..."
echo "Camera: $CAMERA_INDEX"
echo "Resolution: $RESOLUTION"
echo "FPS: $FPS"
echo "Log file: $LOG_FILE"
echo ""

python -u "$APP_PATH" \
    --camera "$CAMERA_INDEX" \
    --model "$MODEL_PATH" \
    --resolution "$RESOLUTION" \
    --fps "$FPS" 2>&1 | tee "$LOG_FILE"

RET=${PIPESTATUS[0]}

echo ""
if [ "$RET" -ne 0 ]; then
    echo "[LOI] Ung dung da dung voi ma loi: $RET"
else
    echo "[THANH CONG] Ung dung da dong."
fi
echo "Log da luu tai: $LOG_FILE"
echo ""

exit "$RET"
fi
echo "Log da luu tai: $LOG_FILE"

pause_and_exit "$RET"
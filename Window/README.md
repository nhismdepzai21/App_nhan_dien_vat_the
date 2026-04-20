# Robot Y Tế - Windows

Ứng dụng Robot Y tế với AI detection, quản lý bệnh nhân, quản lý thuốc, điều khiển servo và thống kê.

## Yêu Cầu Hệ Thống

| Yêu Cầu | Chi Tiết |
|---------|----------|
| **OS** | Windows 10/11 (64-bit) |
| **Python** | 3.8+ |
| **RAM** | 4GB tối thiểu (8GB khuyến nghị) |
| **Kamera** | USB camera hoặc camera tích hợp |
| **GPIO** | Cáp điều khiển servo (Raspberry Pi - optional) |
| **Dung lượng** | ~2-3GB cho dependencies |

---

## Cài Đặt Nhanh

```cmd
cd Window
setup.bat
run_robot.bat
```

---

## Hướng Dẫn Chi Tiết

### Bước 1: Yêu Cầu Trước Khi Cài Đặt

**Cấp quyền Administrator:**
- Chuột phải vào Command Prompt → "Run as administrator"

**Kiểm tra Python (bắt buộc):**
```cmd
python --version
```

Nếu lỗi, tải từ: https://www.python.org/downloads/ (Python 3.8+)

**Khi cài Python:**
- Đánh dấu "Add Python to PATH"
- Đánh dấu "Install pip"

---

### Bước 2: Cài Đặt Ứng Dụng

**Cách 1: Double-click (Dễ nhất)**

1. Mở thư mục `Window`
2. Double-click `setup.bat`
3. Chờ hoàn thành (3-10 phút)

**Cách 2: Command Prompt**

```cmd
cd Window
setup.bat
```

**Script cài đặt tự động:**
- Kiểm tra/cài đặt Python 3.8+
- Tạo Virtual Environment (`%USERPROFILE%\.robot_control_venv`)
- Cài đặt PyQt5, OpenCV, ONNX Runtime, SQLite
- Thiết lập database bệnh nhân
- Tải model AI (pro.onnx)

**Thời gian**: 10-15 phút

---

### Bước 3: Chạy Ứng Dụng

**Cách 1: Double-click**

1. Mở thư mục `Window`
2. Double-click `run_robot.bat`

**Cách 2: Command Prompt**

```cmd
cd Window
run_robot.bat
```

**Ứng dụng khởi động với:**
- Giao diện PyQt5 chính
- Camera detection tự động
- Model AI (pro.onnx)
- Quản lý bệnh nhân (SQLite)
- Thống kê và báo cáo

**Cấu hình mặc định:**
- Camera: Đầu tiên được phát hiện
- Model: pro.onnx
- Resolution: 640x480
- FPS: 15
- Frame skip: 3

---

### Bước 4: Tùy Chỉnh Cấu Hình (Advanced)

Mở `run_robot.bat` bằng Notepad:

```cmd
Right-click run_robot.bat → Edit
```

**Tham số có sẵn:**

| Tham số | Mặc Định | Chi Tiết |
|--------|---------|----------|
| `--camera` | 0 | ID camera (0, 1, 2, ...) |
| `--model` | pro.onnx | Đường dẫn model (.onnx hoặc .pt) |
| `--resolution` | 640x480 | Độ phân giải camera (WxH) |
| `--fps` | 15 | Frame rate mục tiêu |
| `--frame-skip` | 3 | Process mỗi Nth frame (3 = process 1/3) |
| `--inference-resolution` | 640 | Model input: 320, 416, 512, 640 |
| `--display-resolution` | (full) | Display resolution (WxH) - làm chậm nếu quá lớn |
| `--pi5-optimize` | false | Bật tối ưu Raspberry Pi 5 |

**Ví dụ:**

Mặc định (khỏe/cân bằng):
```batch
--camera 0 --resolution 640x480 --fps 15 --frame-skip 3 --inference-resolution 640
```

Chất lượng cao (máy mạnh):
```batch
--camera 0 --resolution 1280x720 --fps 30 --frame-skip 1 --inference-resolution 640
```

Tốc độ cao (máy yếu):
```batch
--camera 0 --resolution 640x480 --fps 10 --frame-skip 5 --inference-resolution 320 --display-resolution 480x360
```

Pi 5 tối ưu:
```batch
--camera 0 --pi5-optimize --frame-skip 1 --inference-resolution 320
```

---

## Chức Năng Ứng Dụng

### 1. Camera & AI Detection

Detect 14 loại đối tượng y tế:
- **Nhân sự**: Bác sĩ, Bệnh nhân
- **Thiết bị y tế**: Máy chụp CT, Máy chụp X-Quang, Máy đo huyết áp
- **Vật tư**: Cái can, Cẳng cứu thương, Dung dịch sát khuẩn, Giường bệnh
- **Phòng bệnh**: Ống nghe, Xe lăn, Máy khử rung tim, Máy lọc máu
- **An toàn**: Cảnh báo không đeo khẩu trang

Đầu ra: Bounding box + confidence score, color-coded labels

### 2. Quản Lý Bệnh Nhân

- Thêm/sửa/xóa bệnh nhân
- Tạo QR code tự động
- Lưu trữ: tên, ngày sinh, CCCD, số điện thoại, ghi chú
- Database: SQLite (data/doctor_tracker_state.json)
- Responsive UI (4:3 và 16:9)

### 3. Quản Lý Thuốc

- Chọn thuốc từ danh sách
- Liên kết với bệnh nhân
- Lưu lịch sử

### 4. Thống Kê & Báo Cáo

- Thống kê phát hiện đối tượng
- Báo cáo bệnh nhân
- Export dữ liệu

### 5. Điều Khiển Servo (Raspberry Pi)

- GPIO Pin 12
- 4 vị trí: -69.4°, -23°, 38.43°, 90°

---

## Khắc Phục Sự Cố

### "python" is not recognized

**Giải pháp:**
1. Chạy lại `setup.bat`
2. Khởi động lại Command Prompt
3. Hoặc cài Python thủ công: https://www.python.org/

### PyQt5 import error

```cmd
pip install PyQt5
```

### OpenCV/cv2 not found

```cmd
pip install opencv-python
```

### ONNX Runtime issue

```cmd
pip install onnxruntime
```

### Model file not found

```cmd
# Kiểm tra đường dẫn
cd ..\robot_follow_pi5\robot_app\models
dir

# Hoặc chỉ định đầy đủ
--model ..\robot_follow_pi5\robot_app\models\pro.onnx
```

### Camera not detected

1. Settings → Devices → Camera
2. Cho phép ứng dụng truy cập
3. Thử: `--camera 1` hoặc `--camera 2`

### Database error

```cmd
# Xóa database cũ
del data\doctor_tracker_state.json

# Chạy lại để tạo mới
run_robot.bat
```

### Administrator required

- Right-click `setup.bat` → `Run as administrator`

---

## Cấu Trúc Thư Mục

```
Window\
├── setup.bat
├── run_robot.bat
└── README.md

robot_follow_pi5\
├── robot_app\
│   ├── main.py              # Entry point
│   ├── servo_control.py     # Servo motor
│   ├── test.py              # Test script
│   ├── models\
│   │   ├── pro.onnx         # Model chính
│   │   └── bestnew.onnx     # Model thay thế
│   ├── qr_manager\          # QR code utilities
│   └── giao_dien\           # GUI (PyQt5)
│       ├── cua_so_chinh.py  # Main window
│       ├── ql_benhnhan.py   # Patient management
│       ├── ql_thuoc.py      # Medicine selection
│       ├── thanh_phan.py    # UI components
│       └── thong_ke.py      # Statistics
├── data\
│   └── doctor_tracker_state.json  # Patient database
└── Benhnhan\               # Patient backup
```

---

## Công Cụ & Mẹo

### Kiểm Tra Python Version

```cmd
python --version
```

### Liệt Kê Packages Cài Đặt

```cmd
pip list
```

### Kiểm Tra Camera

```cmd
python -c "import cv2; cap = cv2.VideoCapture(0); print('Camera OK' if cap.isOpened() else 'Camera Failed')"
```

### Chạy Test Mode

```cmd
cd ..\robot_follow_pi5
python robot_app\test.py
```

### Kiểm Tra ONNX Model

```cmd
python -c "import onnxruntime as rt; print('ONNX Runtime OK')"
```

### Tăng Performance (Máy Yếu)

```cmd
cd Window
python -u ..\robot_follow_pi5\robot_app\main.py ^
    --inference-resolution 320 ^
    --frame-skip 3 ^
    --display-resolution 480x360
```

### Giảm Latency (Real-time)

```cmd
cd Window
python -u ..\robot_follow_pi5\robot_app\main.py ^
    --frame-skip 1 ^
    --display-resolution 640x480 ^
    --fps 30
```

### Tiết Kiệm Power (Battery)

```cmd
cd Window
python -u ..\robot_follow_pi5\robot_app\main.py ^
    --frame-skip 5 ^
    --inference-resolution 320 ^
    --fps 10 ^
    --display-resolution 480x360
```

### Pi 5 Tối Ưu

```cmd
cd Window
python -u ..\robot_follow_pi5\robot_app\main.py ^
    --pi5-optimize ^
    --frame-skip 1 ^
    --inference-resolution 320 ^
    --display-resolution 640x480
```

---

## Gỡ Cài Đặt / Cài Lại

### Cài Lại Python

Control Panel → Programs → Uninstall a program → Tìm Python → Uninstall
→ Chạy lại `setup.bat`

### Cài Lại Packages

```cmd
cd Window
setup.bat
```

### Xóa Database Bệnh Nhân

```cmd
del ..\robot_follow_pi5\data\doctor_tracker_state.json
```

---

## Tùy Chọn Nâng Cao

### Tạo Batch File Tùy Chỉnh

Tạo file `my_config.bat` trong thư mục `Window`:

```batch
@echo off
setlocal enabledelayedexpansion

set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%"
set VENV_DIR=%USERPROFILE%\.robot_control_venv
set VENV_PYTHON=%VENV_DIR%\Scripts\python.exe

REM Kích hoạt virtual environment
if exist "%VENV_DIR%\Scripts\activate.bat" (
    call "%VENV_DIR%\Scripts\activate.bat" >nul 2>&1
)

REM Chạy với cấu hình tùy chỉnh
echo [DANG KHOI DONG] Cau hinh tuy chinh...
"%VENV_PYTHON%" -u ..\robot_follow_pi5\robot_app\main.py ^
    --camera 0 ^
    --resolution 1280x720 ^
    --fps 30 ^
    --frame-skip 1 ^
    --inference-resolution 640 ^
    --display-resolution 960x720

if errorlevel 1 (
    echo [LOI] Ung dung da dung.
    pause
)

endlocal
exit /b 0
```

Chạy: `double-click my_config.bat`

### GPU Acceleration (NVIDIA)

```cmd
pip install onnxruntime-gpu
```

### Task Scheduler (Chạy Tự Động)

1. Mở `Task Scheduler`
2. `Create Basic Task`
3. Đặt trigger (thời gian khởi động)
4. Action: `Start a program` → Browse → `C:\Users\YourUsername\Desktop\App_nhan_dien_vat_the\Window\run_robot.bat`

---

## Checklist Trước Khi Chạy

- Windows 10/11 64-bit
- Python 3.8+ cài đặt (kiểm tra: `python --version`)
- Internet kết nối (lần đầu cài packages)
- Administrator rights
- Dung lượng >= 2GB
- Camera hoạt động (kiểm tra: Settings → Camera)

---

**Phiên bản**: 1.0  
**Cập nhật**: 19/04/2026  
**Hệ thống**: Windows 10/11  
**Python**: 3.8+

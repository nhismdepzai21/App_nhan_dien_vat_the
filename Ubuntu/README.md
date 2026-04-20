# Robot Y Tế - Ubuntu Linux

Ứng dụng Robot Y tế với AI detection, quản lý bệnh nhân, quản lý thuốc, điều khiển servo và thống kê.

## Yêu Cầu Hệ Thống

| Yêu Cầu | Chi Tiết |
|---------|----------|
| **OS** | Ubuntu 18.04+ hoặc Linux Debian-based |
| **Python** | 3.8+ |
| **RAM** | 4GB tối thiểu (8GB khuyến nghị) |
| **Kamera** | USB camera hoặc camera tích hợp |
| **GPIO** | Cáp điều khiển servo (Raspberry Pi - optional) |
| **Dung lượng** | ~2-3GB cho dependencies |

---

## Cài Đặt Nhanh

```bash
cd Ubuntu
chmod +x setup.sh run_robot.sh
./setup.sh
./run_robot.sh
```

---

## Hướng Dẫn Chi Tiết

### Bước 1: Yêu Cầu Trước Khi Cài Đặt

**Kiểm tra Ubuntu/Debian:**
```bash
lsb_release -a
```

**Kiểm tra Python (bắt buộc):**
```bash
python3 --version
```

Nếu lỗi, cài đặt Python 3.8+:
```bash
sudo apt update
sudo apt install python3 python3-pip python3-venv
```

**Cấp quyền (nếu cần):**
```bash
sudo usermod -a -G video $USER
sudo usermod -a -G gpio $USER  # Nếu dùng Raspberry Pi
sudo reboot
```

---

### Bước 2: Cài Đặt Ứng Dụng

**Cách 1: Terminal (Đơn giản nhất)**

```bash
cd Ubuntu
chmod +x setup.sh
./setup.sh
```

**Cách 2: Với sudo (Nếu cần quyền):**

```bash
cd Ubuntu
chmod +x setup.sh
sudo ./setup.sh
```

**Script cài đặt tự động:**
- Kiểm tra/cài đặt Python 3.8+
- Tạo Python Virtual Environment
- Cài đặt PyQt5, OpenCV, ONNX Runtime, SQLite
- Thiết lập database bệnh nhân
- Tải model AI (pro.onnx)

**Thời gian**: 10-20 phút

---

### Bước 3: Chạy Ứng Dụng

**Cách 1: Terminal thường**

```bash
cd Ubuntu
./run_robot.sh
```

**Cách 2: Terminal với sudo (nếu cần GPIO)**

```bash
cd Ubuntu
sudo ./run_robot.sh
```

**Ứng dụng khởi động với:**
- Giao diện PyQt5 chính (Fullscreen)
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

Mở `run_robot.sh` bằng trình editor:

```bash
nano run_robot.sh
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
| `--display-resolution` | (full) | Display resolution (WxH) |
| `--pi5-optimize` | false | Tối ưu Raspberry Pi 5 |

**Ví dụ cấu hình:**

Mặc định (cân bằng):
```bash
./run_robot.sh --camera 0 --resolution 640x480 --fps 15 --frame-skip 3 --inference-resolution 640
```

Chất lượng cao (máy mạnh):
```bash
./run_robot.sh --camera 0 --resolution 1280x720 --fps 30 --frame-skip 1 --inference-resolution 640
```

Tốc độ cao (máy yếu):
```bash
./run_robot.sh --camera 0 --resolution 640x480 --fps 10 --frame-skip 5 --inference-resolution 320 --display-resolution 480x360
```

Pi 5 tối ưu:
```bash
./run_robot.sh --camera 0 --pi5-optimize --frame-skip 1 --inference-resolution 320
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

### "python3: command not found"

**Giải pháp:**
```bash
sudo apt update
sudo apt install python3 python3-pip
```

### PyQt5 import error

```bash
sudo apt install python3-pyqt5
```

### OpenCV/cv2 not found

```bash
sudo apt install libsm6 libxext6 libxrender-dev
pip3 install opencv-python
```

### ONNX Runtime issue

```bash
pip3 install onnxruntime
```

### Model file not found

```bash
ls ../robot_follow_pi5/robot_app/models/
./run_robot.sh --model ../robot_follow_pi5/robot_app/models/pro.onnx
```

### Camera not detected

```bash
ls /dev/video*
./run_robot.sh --camera 1  # Thử camera khác
```

### Servo không hoạt động (Raspberry Pi)

```bash
pinout
sudo usermod -a -G gpio $USER
sudo reboot
```

### Database error

```bash
rm ../robot_follow_pi5/data/doctor_tracker_state.json
./run_robot.sh
```

### Permission denied

```bash
chmod +x setup.sh run_robot.sh
./setup.sh
```

---

## Cấu Trúc Thư Mục

```
Ubuntu/
├── setup.sh
├── run_robot.sh
└── README.md

robot_follow_pi5/
├── robot_app/
│   ├── main.py              # Entry point
│   ├── servo_control.py     # Servo motor
│   ├── test.py              # Test script
│   ├── models/
│   │   ├── pro.onnx         # Model chính
│   │   └── bestnew.onnx     # Model thay thế
│   ├── qr_manager/          # QR code utilities
│   └── giao_dien/           # GUI (PyQt5)
│       ├── cua_so_chinh.py  # Main window
│       ├── ql_benhnhan.py   # Patient management
│       ├── ql_thuoc.py      # Medicine selection
│       ├── thanh_phan.py    # UI components
│       └── thong_ke.py      # Statistics
├── data/
│   └── doctor_tracker_state.json  # Patient database
└── Benhnhan/               # Patient backup
```

---

## Công Cụ & Mẹo

### Kiểm Tra Ubuntu Version

```bash
lsb_release -a
```

### Kiểm Tra Python Version

```bash
python3 --version
```

### Liệt Kê Packages Cài Đặt

```bash
pip3 list
```

### Kiểm Tra Camera

```bash
ls /dev/video*
python3 -c "import cv2; cap = cv2.VideoCapture(0); print('Camera OK' if cap.isOpened() else 'Camera Failed')"
```

### Chạy Test Mode

```bash
cd ../robot_follow_pi5
python3 robot_app/test.py
```

### Kiểm Tra ONNX Model

```bash
python3 -c "import onnxruntime as rt; print('ONNX Runtime OK')"
```

### Tăng Performance (Máy Yếu)

```bash
cd Ubuntu
./run_robot.sh --inference-resolution 320 --frame-skip 3 --display-resolution 480x360
```

### Giảm Latency (Real-time)

```bash
cd Ubuntu
./run_robot.sh --frame-skip 1 --display-resolution 640x480 --fps 30
```

### Tiết Kiệm Power (Battery)

```bash
cd Ubuntu
./run_robot.sh --frame-skip 5 --inference-resolution 320 --fps 10 --display-resolution 480x360
```

### Pi 5 Tối Ưu

```bash
cd Ubuntu
./run_robot.sh --pi5-optimize --frame-skip 1 --inference-resolution 320 --display-resolution 640x480
```

---

## Gỡ Cài Đặt / Cài Lại

### Cài Lại Python

```bash
sudo apt remove python3 python3-pip
sudo apt install python3 python3-pip python3-venv
cd Ubuntu
./setup.sh
```

### Cài Lại Packages

```bash
cd Ubuntu
chmod +x setup.sh
./setup.sh
```

### Xóa Database Bệnh Nhân

```bash
rm ../robot_follow_pi5/data/doctor_tracker_state.json
```

### Gỡ Cài Đặt Hoàn Toàn

```bash
sudo apt remove python3-pyqt5 python3-opencv
rm -rf ~/.local/lib/python*/site-packages/PyQt5
pip3 uninstall opencv-python onnxruntime -y
```

---

## Tùy Chọn Nâng Cao

### Tạo Shell Script Tùy Chỉnh

Tạo file `my_config.sh` trong thư mục `Ubuntu`:

```bash
#!/bin/bash
cd "$(dirname "$0")"
python3 -u ../robot_follow_pi5/robot_app/main.py \
    --camera 0 \
    --resolution 1280x720 \
    --fps 30 \
    --frame-skip 1 \
    --inference-resolution 640 \
    --display-resolution 960x720
```

Chạy:
```bash
chmod +x my_config.sh
./my_config.sh
```

### GPU Acceleration (NVIDIA)

```bash
pip3 install onnxruntime-gpu
```

### Chạy Nền (Background)

```bash
nohup ./run_robot.sh > robot.log 2>&1 &
```

### Cron Job (Chạy Tự Động)

```bash
crontab -e
```

Thêm dòng (Chạy lúc 8:00 sáng hàng ngày):
```bash
0 8 * * * cd ~/Desktop/App_nhan_dien_vat_the/Ubuntu && ./run_robot.sh
```

### Systemd Service (Advanced)

Tạo file `/etc/systemd/system/robot-app.service`:

```ini
[Unit]
Description=Robot Healthcare Application
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/Desktop/App_nhan_dien_vat_the/Ubuntu
ExecStart=/home/pi/Desktop/App_nhan_dien_vat_the/Ubuntu/run_robot.sh
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Kích hoạt:
```bash
sudo systemctl daemon-reload
sudo systemctl enable robot-app.service
sudo systemctl start robot-app.service
```

---

## Checklist Trước Khi Chạy

- Ubuntu 18.04+ (kiểm tra: `lsb_release -a`)
- Python 3.8+ cài đặt (kiểm tra: `python3 --version`)
- Internet kết nối (lần đầu cài packages)
- Quyền GPIO (nếu dùng Pi)
- Dung lượng >= 2GB
- Camera hoạt động (kiểm tra: `ls /dev/video*`)

---

**Phiên bản**: 1.0
**Cập nhật**: 20/04/2026
**Hệ thống**: Ubuntu Linux / Raspberry Pi
**Python**: 3.8+

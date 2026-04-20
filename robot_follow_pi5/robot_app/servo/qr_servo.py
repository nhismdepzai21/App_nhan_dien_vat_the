"""QR Code Servo Control - 4 tủ - MG996R - Pi5 ổn định"""

import logging
import time
from PyQt5.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QMessageBox,
)
from PyQt5.QtGui import QFont, QPixmap, QImage
from PyQt5.QtCore import pyqtSignal, QThread, Qt
import cv2

# Import an toàn
try:
    from gpiozero import AngularServo
except:
    AngularServo = None

logger = logging.getLogger(__name__)


# =========================
# THREAD QR
# =========================
class QRScanThread(QThread):
    qr_detected = pyqtSignal(str)
    frame_updated = pyqtSignal(QPixmap)

    def __init__(self):
        super().__init__()
        self.running = True
        self.cap = None

    def run(self):
        try:
            self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                logger.error("Không mở được camera")
                return

            from pyzbar.pyzbar import decode

            while self.running:
                ret, frame = self.cap.read()
                if not ret:
                    continue

                decoded_objects = decode(frame)
                for obj in decoded_objects:
                    qr_data = obj.data.decode('utf-8').strip()
                    logger.info(f"QR detected: {qr_data}")
                    self.qr_detected.emit(qr_data)
                    self.running = False
                    break

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                h, w, ch = rgb.shape
                qt_img = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888)
                self.frame_updated.emit(QPixmap.fromImage(qt_img))

        except Exception as e:
            logger.error(f"Lỗi QR thread: {e}")
        finally:
            if self.cap:
                self.cap.release()

    def stop(self):
        self.running = False


# =========================
# MAIN DIALOG
# =========================
class QRServoDialog(QDialog):
    medicine_dispensed = pyqtSignal(str)

    def __init__(self, parent=None, patient_data=None):
        super().__init__(parent)

        self.setWindowTitle("Quét QR - Tủ thuốc")
        self.setGeometry(100, 100, 600, 500)

        # DATA BỆNH NHÂN
        self.patient_data = patient_data or {}

        # 4 TỦ CHUẨN MG996R
        self.servo_angles = {
            1: -60,
            2: -20,
            3: 20,
            4: 60,
        }

        self.qr_thread = None
        self.init_ui()
        self.start_qr_scan()

    # =========================
    # UI
    # =========================
    def init_ui(self):
        layout = QVBoxLayout()

        title = QLabel("Quét QR Code")
        title.setFont(QFont("Arial", 14))
        layout.addWidget(title)

        self.camera_label = QLabel("Camera...")
        self.camera_label.setMinimumSize(400, 300)
        self.camera_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.camera_label)

        self.status_label = QLabel("Đang chờ QR...")
        layout.addWidget(self.status_label)

        btn = QPushButton("Hủy")
        btn.clicked.connect(self.reject)
        layout.addWidget(btn)

        self.setLayout(layout)

    # =========================
    # QR
    # =========================
    def start_qr_scan(self):
        self.qr_thread = QRScanThread()
        self.qr_thread.qr_detected.connect(self.on_qr_detected)
        self.qr_thread.frame_updated.connect(self.on_frame_updated)
        self.qr_thread.start()

    def on_frame_updated(self, pixmap):
        self.camera_label.setPixmap(
            pixmap.scaled(self.camera_label.size(), Qt.KeepAspectRatio)
        )

    # =========================
    # XỬ LÝ QR
    # =========================
    def on_qr_detected(self, qr_data):
        try:
            qr_data = qr_data.strip().upper()  # Fix khớp key
            logger.info(f"QR: {qr_data}")

            pos = self.get_medicine_position(qr_data)

            if pos:
                self.status_label.setText(f"Quay tủ {pos}")
                self.rotate_servo(pos)

                QMessageBox.information(
                    self,
                    "OK",
                    f"QR: {qr_data}\nTủ: {pos}"
                )

                self.medicine_dispensed.emit(qr_data)
                self.accept()
            else:
                QMessageBox.warning(self, "Lỗi", "QR không hợp lệ")

        except Exception as e:
            logger.error(e)

    # =========================
    # MAP QR → TỦ
    # =========================
    def get_medicine_position(self, qr_data):
        try:
            # QR là số
            if qr_data.isdigit():
                pos = int(qr_data)
                if 1 <= pos <= 4:
                    return pos

            # QR là mã bệnh nhân
            if qr_data in self.patient_data:
                return self.patient_data[qr_data].get("medicine_position", 1)

            return None

        except Exception as e:
            logger.error(e)
            return None

    # =========================
    # SERVO
    # =========================
    def rotate_servo(self, pos):
        try:
            if not AngularServo:
                return

            servo = AngularServo(
                pin=12,
                min_angle=-90,
                max_angle=90,
                min_pulse_width=0.0006,
                max_pulse_width=0.0023
            )

            angle = self.servo_angles.get(pos, 0)

            logger.info(f"Servo -> {angle}")

            servo.angle = angle
            time.sleep(0.8)

            # Quan trọng: detach servo để tránh rung
            servo.detach()
            servo.close()

        except Exception as e:
            logger.error(e)

    # =========================
    # CLOSE
    # =========================
    def closeEvent(self, event):
        if self.qr_thread:
            self.qr_thread.stop()
            self.qr_thread.wait()
        super().closeEvent(event)
import logging
import time
from PyQt5.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QGridLayout,
    QPushButton,
    QLabel,
    QMessageBox,
)
from PyQt5.QtGui import QFont
from robot_app.servo_control import rotate_servo
from PyQt5.QtCore import pyqtSignal, QTimer, Qt

try:
    from gpiozero import AngularServo
except:
    AngularServo = None

logger = logging.getLogger(__name__)


class MedicineSelectionDialog(QDialog):
    medicine_selected = pyqtSignal(int)

    def __init__(self, parent=None, camera_thread=None):
        """
        Args:
            parent: Parent widget (main window)
            camera_thread: Reference to the camera thread to disable QR scanning
        """
        super().__init__(parent)

        self.setWindowTitle("Thêm Thuốc vào Khay")
        self.setModal(True)
        self.setAttribute(Qt.WA_DeleteOnClose, True)

        # Store reference to camera thread for QR scanning control
        self.camera_thread = camera_thread
        self.qr_was_enabled = False

        # 🔥 Góc chuẩn (mày chỉnh lại theo khay thật)
        self.servo_angles = {
            1: -69.4,
            2: -23,
            3: 38.43,
            4: 90,
        }

        # góc mặc định
        self.default_position = 4
        self.current_angle = None
        self.is_moving = False  # Cờ để tránh xung đột

        # 🔥 ĐỪ TẠO SERVO RIÊNG - dùng rotate_servo() từ servo_control module
        # Điều này tránh GPIO conflict khi camera thread cũng điều khiển servo
        self.servo = None
        
        # Disable QR scanning on main window's camera thread before starting
        self._disable_qr_scanning()
        
        self.init_ui()

        # Set vị trí ban đầu - dùng hàm global từ servo_control module
        self._set_default_servo_position()

    # =========================
    # UI
    # =========================
    def init_ui(self):
        # Set white background and window size
        self.setStyleSheet("background-color: white;")
        self.setMinimumWidth(400)
        self.setMinimumHeight(350)
        
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        title = QLabel("Chọn vị trí thuốc (1-4)")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        layout.addWidget(title)

        grid = QGridLayout()
        grid.setSpacing(10)
        grid.setContentsMargins(10, 10, 10, 10)

        for i in range(1, 5):
            btn = QPushButton(str(i))
            btn.setMinimumSize(100, 100)

            btn.clicked.connect(lambda _, num=i: self.on_medicine_selected(num))

            row = (i - 1) // 2
            col = (i - 1) % 2
            grid.addWidget(btn, row, col)

        layout.addLayout(grid)

        done_btn = QPushButton("Xong")
        done_btn.setMinimumHeight(40)
        done_btn.clicked.connect(self.on_done_clicked)
        layout.addWidget(done_btn)

        self.setLayout(layout)

    # =========================
    # CLICK
    # =========================
    def on_medicine_selected(self, medicine_num):
        if self.is_moving:
            QMessageBox.warning(self, "Đang quay", "Vui lòng chờ servo quay xong")
            return
        
        try:
            self.is_moving = True
            self._rotate_to_position(medicine_num)

            QMessageBox.information(
                self,
                "OK",
                f"Đã quay tới vị trí {medicine_num}"
            )

            self.medicine_selected.emit(medicine_num)

        except Exception as e:
            logger.error(f"Error selecting medicine position {medicine_num}: {e}")
            QMessageBox.critical(
                self,
                "Lỗi",
                f"Lỗi khi quay servo: {e}"
            )
            self.is_moving = False

    # =========================
    # QR SCANNING CONTROL
    # =========================
    def _disable_qr_scanning(self):
        """Disable QR scanning to avoid GPIO conflict with servo"""
        if self.camera_thread:
            self.qr_was_enabled = self.camera_thread.enable_qr_scanning
            self.camera_thread.enable_qr_scanning = False
            print("[QL_THUOC] QR scanning disabled temporarily")
    
    def _enable_qr_scanning(self):
        """Re-enable QR scanning if it was enabled before"""
        if self.camera_thread and self.qr_was_enabled:
            self.camera_thread.enable_qr_scanning = True
            print("[QL_THUOC] QR scanning re-enabled")

    # =========================
    # SERVO CONTROL - using global rotate_servo function
    # =========================
    def _rotate_to_position(self, pos):
        """Rotate servo to medicine position using global function"""
        try:
            rotate_servo(pos, force=True)
            self.current_angle = self.servo_angles.get(pos, 0)
            self.is_moving = False
            print(f"[QL_THUOC] Rotated to position {pos}")
        except Exception as e:
            logger.error(f"Failed to rotate servo to position {pos}: {e}")
            self.is_moving = False
            raise

    def _set_default_servo_position(self):
        """Set servo to default position"""
        try:
            rotate_servo(self.default_position, force=True)
            self.current_angle = self.servo_angles.get(self.default_position, 0)
            print(f"[QL_THUOC] Set to default position {self.default_position}")
        except Exception as e:
            logger.warning(f"Failed to set default servo position: {e}")
            print(f"[QL_THUOC] Warning setting default position: {e}")
    def on_done_clicked(self):
        try:
            self._set_default_servo_position()
        except Exception as e:
            print("Default error:", e)

        self._enable_qr_scanning()
        self.accept()

    def closeEvent(self, event):
        self._enable_qr_scanning()
        super().closeEvent(event)
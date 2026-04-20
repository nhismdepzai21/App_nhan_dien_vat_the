"""UI components (widgets) - giao diện giám sát"""

import logging
import numpy as np
import cv2

from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QPushButton,
    QLabel,
    QTextEdit,
    QGridLayout,
    QSizePolicy,
    QFrame,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QHBoxLayout,
    QDialog,
)
from PyQt5.QtGui import QPixmap, QFont, QImage
from PyQt5.QtCore import Qt, pyqtSignal

logger = logging.getLogger(__name__)


class CameraDisplay(QLabel):
    """Widget hiển thị camera - responsive"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setText("Không có tín hiệu camera")
        # Optimized minimum size for Pi5
        self.setMinimumSize(480, 360)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        
        # Responsive font size
        from PyQt5.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        geometry = screen.geometry()
        dpi = screen.logicalDotsPerInch()
        width_inch = geometry.width() / dpi
        screen_diagonal = (width_inch**2 + (geometry.height() / dpi)**2)**0.5
        font_size = 12 if screen_diagonal < 8 else 16
        
        self.setStyleSheet(f"""
            QLabel {{
                border: none;
                background-color: #111111;
                color: #D1D5DB;
                font-size: {font_size}px;
            }}
        """)

    def display_frame(self, pixmap):
        if isinstance(pixmap, QPixmap) and not pixmap.isNull():
            scaled = pixmap.scaled(
                self.size(),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
            self.setPixmap(scaled)
            self.setText("")
        else:
            self.setPixmap(QPixmap())
            self.setText("Không có tín hiệu camera")

    def resizeEvent(self, event):
        if self.pixmap() is not None and not self.pixmap().isNull():
            scaled = self.pixmap().scaled(
                self.size(),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
            self.setPixmap(scaled)
        super().resizeEvent(event)


class ControlPanel(QWidget):
    """Bảng điều khiển giám sát - responsive"""

    def __init__(self, parent=None):
        super().__init__(parent)
        # Responsive sizing
        from PyQt5.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        dpi = screen.logicalDotsPerInch()
        width_inch = screen.geometry().width() / dpi
        self.is_small_screen = width_inch < 8
        
        self.init_ui()

    def tao_o_trang_thai(self, tieu_de, gia_tri, mau="#1F2937"):
        """Tạo một ô status box"""
        box = QFrame()
        border_radius = 6 if self.is_small_screen else 8
        box.setStyleSheet(f"""
            QFrame {{
                background-color: #F8FBFF;
                border: 1px solid #D6E4F0;
                border-radius: {border_radius}px;
            }}
        """)

        margin = 2 if self.is_small_screen else 3
        layout = QVBoxLayout()
        layout.setContentsMargins(margin, margin-1, margin, margin-1)
        layout.setSpacing(0)

        title = QLabel(tieu_de)
        title_font_size = 14
        title.setStyleSheet(f"""
            QLabel {{
                color: #6B7280;
                font-size: {title_font_size}px;
                font-weight: 600;
                border: none;
                background: transparent;
                margin: 0px;
            }}
        """)
        title.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        value = QLabel(gia_tri)
        value_font_size = 14
        value.setStyleSheet(f"""
            QLabel {{
                color: {mau};
                font-size: {value_font_size}px;
                font-weight: bold;
                border: none;
                background: transparent;
            }}
        """)
        value.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        layout.addWidget(title)
        layout.addWidget(value)
        box.setLayout(layout)
        box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        return box

    def init_ui(self):
        margin_h = 3 if self.is_small_screen else 4
        margin_v = 3 if self.is_small_screen else 4
        spacing = 2 if self.is_small_screen else 2
        
        layout = QVBoxLayout()
        layout.setContentsMargins(margin_h, margin_v, margin_h, margin_v)
        layout.setSpacing(spacing)

        title = QLabel("BẢNG ĐIỀU KHIỂN GIÁM SÁT")
        title_size = 12
        title.setFont(QFont("timenewroman", title_size, QFont.Bold))
        title.setStyleSheet("""
            QLabel {
                color: #2563EB;
                font-weight: bold;
                border: none;
                background: transparent;
                margin: 0px;
                padding: 0px;
            }
        """)
        title.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        layout.addWidget(title)

        sep1 = QLabel()
        sep1.setMaximumHeight(1)
        sep1.setStyleSheet("background-color: #D6E4F0; margin: 0px 0px;")
        sep1.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        layout.addWidget(sep1)

        summary_label = QLabel("Tổng quan hệ thống")
        summary_size = 14
        summary_label.setFont(QFont("timenewroman", summary_size, QFont.Bold))
        summary_label.setStyleSheet("color: #4B5563; margin: 0px; padding: 0px;")
        summary_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        layout.addWidget(summary_label)

        summary_grid = QGridLayout()
        grid_spacing = 1 if self.is_small_screen else 2
        summary_grid.setHorizontalSpacing(grid_spacing)
        summary_grid.setVerticalSpacing(grid_spacing)
        summary_grid.setContentsMargins(0, 0, 0, 0)

        self.fps_overview = self.tao_o_trang_thai("FPS", "--", "#D97706")
        self.obj_count_overview = self.tao_o_trang_thai("Số đối tượng", "--", "#DC2626")

        summary_grid.addWidget(self.fps_overview, 0, 0)
        summary_grid.addWidget(self.obj_count_overview, 0, 1)

        layout.addLayout(summary_grid, 1)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setLayout(layout)

    def update_summary_status(self, fps=None, obj_count=None):
        """Cập nhật FPS và số đối tượng trong tổng quan hệ thống"""
        if fps is not None:
            labels = self.fps_overview.findChildren(QLabel)
            # labels[0] là tiêu đề, labels[1] là giá trị
            if len(labels) >= 2:
                labels[1].setText(str(fps))
        
        if obj_count is not None:
            labels = self.obj_count_overview.findChildren(QLabel)
            # labels[0] là tiêu đề, labels[1] là giá trị
            if len(labels) >= 2:
                labels[1].setText(str(obj_count))


class ComponentsPanel(QWidget):
    """Bảng thành phần hệ thống - responsive"""

    restart_system_clicked = pyqtSignal()  # Khởi động lại
    onnx_mode_toggled = pyqtSignal(bool)  # True = bật, False = tắt
    qr_mode_toggled = pyqtSignal(bool)   # True = bật, False = tắt
    patient_management_clicked = pyqtSignal()  # Quản lý bệnh nhân
    medicine_add_clicked = pyqtSignal()  # Thêm thuốc
    statistics_clicked = pyqtSignal()  # Thống kê

    def __init__(self, parent=None):
        super().__init__(parent)
        # Responsive
        from PyQt5.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        dpi = screen.logicalDotsPerInch()
        width_inch = screen.geometry().width() / dpi
        self.is_small_screen = width_inch < 8
        self.base_font_size = 12 if self.is_small_screen else 13
        
        # Track active mode
        self.onnx_active = True  # ONNX mode by default
        self.qr_active = False
        
        self.init_ui()

    def init_ui(self):
        margin_val = 10 if not self.is_small_screen else 8
        spacing_val = 10 if self.is_small_screen else 12
        layout = QVBoxLayout()
        layout.setContentsMargins(margin_val, margin_val, margin_val, margin_val)
        layout.setSpacing(spacing_val)

        title = QLabel("THÀNH PHẦN")
        title.setFont(QFont("timenewroman", self.base_font_size, QFont.Bold))
        title.setStyleSheet("color: #2563EB;")
        layout.addWidget(title)

        sep = QLabel()
        sep.setMaximumHeight(1)
        sep.setStyleSheet("background-color: #D6E4F0;")
        layout.addWidget(sep)

        # Button grid
        button_layout = QGridLayout()
        button_layout.setSpacing(15)
        button_layout.setContentsMargins(0, 0, 0, 0)

        buttons_info = [
            ("Khởi động lại", "#F59E0B", "#D97706", None),
            ("Thêm thuốc", "#A855F7", "#9333EA", None),
            ("ONNX", "#06B6D4", "#0891B2", "onnx"),
            ("Quét QR", "#F59E0B", "#D97706", "qr"),
            ("Quản lý bệnh nhân", "#10B981", "#059669", None),
            ("Thống kê", "#8B5CF6", "#7C3AED", None),
        ]

        btn_height = 36 if self.is_small_screen else 40
        btn_width = 100 if self.is_small_screen else 120
        btn_font_size = 11 if self.is_small_screen else 13

        self.onnx_btn = None
        self.qr_btn = None
        self.medicine_btn = None  # Reference để enable/disable button

        for idx, (text, bg_color, hover_color, mode) in enumerate(buttons_info):
            btn = QPushButton(text)
            btn.setMinimumHeight(btn_height)
            btn.setMinimumWidth(btn_width)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setFont(QFont("timenewroman", btn_font_size, QFont.Bold))
            btn.setCheckable(mode is not None)  # Toggle buttons cho ONNX và QR

            # Lưu reference
            is_toggle_btn = False
            if text == "Khởi động lại":
                btn.clicked.connect(self.restart_system_clicked.emit)
            elif text == "Thêm thuốc":
                self.medicine_btn = btn  # Lưu reference để control sau
                btn.clicked.connect(self.medicine_add_clicked.emit)
                btn.setEnabled(False)  # Mặc định disabled cho đến khi phát hiện bác sĩ
            elif text == "Quản lý bệnh nhân":
                btn.clicked.connect(self.patient_management_clicked.emit)
            elif text == "Thống kê":
                btn.clicked.connect(self.statistics_clicked.emit)
            elif mode == "onnx":
                self.onnx_btn = btn
                btn.setChecked(True)  # ONNX bật mặc định
                btn.clicked.connect(self.on_onnx_clicked)
                is_toggle_btn = True
            elif mode == "qr":
                self.qr_btn = btn
                btn.setChecked(False)
                btn.clicked.connect(self.on_qr_clicked)
                is_toggle_btn = True

            # Không apply style update cho medicine button vì nó sẽ được set riêng
            if text != "Thêm thuốc":
                self._update_button_style(btn, bg_color, hover_color, is_toggle=is_toggle_btn)
            
            row = idx // 2
            col = idx % 2
            button_layout.addWidget(btn, row, col)

        layout.addLayout(button_layout)
        layout.addStretch()

        # Apply initial disabled style for medicine button
        if self.medicine_btn:
            self.set_medicine_button_enabled(False)

        self.setLayout(layout)

    def _update_button_style(self, btn, bg_color, hover_color, is_toggle=False):
        """Cập nhật style cho button"""
        btn_font_size = 12 if self.is_small_screen else 14
        
        # Nếu là toggle button (ONNX hoặc QR), thêm style unchecked
        unchecked_style = ""
        if is_toggle:
            unchecked_style = """
            QPushButton:!checked {
                background-color: #9CA3AF;
                color: white;
                border: none;
            }
            QPushButton:!checked:hover {
                background-color: #6B7280;
            }
            """
        
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg_color};
                color: white;
                border: none;
                border-radius: 6px;
                padding: 6px 4px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {hover_color};
            }}
            QPushButton:pressed {{
                opacity: 0.8;
            }}
            QPushButton:checked {{
                background-color: {hover_color};
                border: 3px solid #FCD34D;
                color: white;
            }}
            {unchecked_style}
        """)

    def _refresh_button_styles(self):
        """Cập nhật lại style của cả 2 nút dựa vào trạng thái"""
        from PyQt5.QtWidgets import QApplication
        style = QApplication.style()
        
        if self.onnx_btn:
            style.polish(self.onnx_btn)
        if self.qr_btn:
            style.polish(self.qr_btn)

    def on_onnx_clicked(self):
        """Xử lý khi nút ONNX được ấn"""
        if self.onnx_btn.isChecked():
            self.onnx_active = True
            self.qr_active = False
            if self.qr_btn:
                self.qr_btn.setChecked(False)
            self.onnx_mode_toggled.emit(True)
            self.qr_mode_toggled.emit(False)
        else:
            # Không cho bỏ checkbox ONNX khi không có QR được chọn
            self.onnx_btn.setChecked(True)
        
        self._refresh_button_styles()

    def on_qr_clicked(self):
        """Xử lý khi nút Quét QR được ấn"""
        if self.qr_btn.isChecked():
            self.qr_active = True
            self.onnx_active = False
            if self.onnx_btn:
                self.onnx_btn.setChecked(False)
            self.qr_mode_toggled.emit(True)
            self.onnx_mode_toggled.emit(False)
        else:
            # Không cho bỏ checkbox QR khi không có ONNX được chọn
            self.qr_btn.setChecked(True)
        
        self._refresh_button_styles()

    def set_onnx_mode(self, active):
        """Set ONNX mode từ ngoài"""
        if active:
            self.onnx_btn.setChecked(True)
        else:
            self.qr_btn.setChecked(True)

    def set_qr_mode(self, active):
        """Set QR mode từ ngoài"""
        if active:
            self.qr_btn.setChecked(True)
        else:
            self.onnx_btn.setChecked(True)

    def set_medicine_button_enabled(self, enabled):
        """Enable/disable nút Thêm thuốc dựa trên phát hiện bác sĩ"""
        if self.medicine_btn:
            self.medicine_btn.setEnabled(enabled)
            # Cập nhật style để hiển thị disabled state rõ ràng
            if not enabled:
                # Nút bị tắt: màu xám nhạt, con trỏ không thể bấm
                self.medicine_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #AAAAAA !important;
                        color: #555555 !important;
                        border: none !important;
                        border-radius: 6px;
                        padding: 6px 4px;
                        font-weight: bold;
                    }
                    QPushButton:hover {
                        background-color: #AAAAAA !important;
                    }
                    QPushButton:pressed {
                        background-color: #AAAAAA !important;
                    }
                """)
            else:
                # Nút được bật: trở lại màu gốc (tím)
                self.medicine_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #A855F7 !important;
                        color: white !important;
                        border: none !important;
                        border-radius: 6px;
                        padding: 6px 4px;
                        font-weight: bold;
                    }
                    QPushButton:hover {
                        background-color: #9333EA !important;
                    }
                    QPushButton:pressed {
                        background-color: #7E22CE !important;
                    }
                """)


class PatientInfoPanel(QWidget):
    """Bảng thông tin bệnh nhân - responsive"""

    def __init__(self, parent=None):
        super().__init__(parent)
        # Responsive
        from PyQt5.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        dpi = screen.logicalDotsPerInch()
        width_inch = screen.geometry().width() / dpi
        self.is_small_screen = width_inch < 8
        self.base_font_size = 10 if self.is_small_screen else 11
        self.init_ui()

    def init_ui(self):
        margin_val = 10 if not self.is_small_screen else 8
        spacing_val = 6 if self.is_small_screen else 8
        layout = QVBoxLayout()
        layout.setContentsMargins(margin_val, margin_val, margin_val, margin_val)
        layout.setSpacing(spacing_val)

        title = QLabel("Thông tin bệnh nhân")
        title_font_size = 13 if self.is_small_screen else 15
        title.setFont(QFont("timenewroman", title_font_size, QFont.Bold))
        title.setStyleSheet("color: #2563EB;")
        layout.addWidget(title)

        sep = QLabel()
        sep.setMaximumHeight(1)
        sep.setStyleSheet("background-color: #D6E4F0;")
        layout.addWidget(sep)

        self.info_text = QTextEdit()
        self.info_text.setReadOnly(True)
        
        # Thiết lập font với Unicode support cho tiếng Việt
        font = QFont("Arial", 12)
        font.setStyleStrategy(QFont.PreferAntialias)
        self.info_text.setFont(font)
        
        font_size = 12
        self.info_text.setStyleSheet(f"""
            QTextEdit {{
                background-color: #FFFFFF;
                color: #111827;
                font-family: Arial, sans-serif;
                font-size: {font_size}px;
                border: 2px solid #3B82F6;
                border-radius: 8px;
                padding: 12px;
            }}
        """)
        self.info_text.setMinimumHeight(350)
        layout.addWidget(self.info_text)

        self.setLayout(layout)

    def set_patient_info(self, qr_data=None):
        """Cập nhật thông tin bệnh nhân từ dữ liệu QR hoặc database"""
        if qr_data is None:
            self.info_text.clear()
            return

        def safe_str(value, default="N/A"):
            """Convert value to string with UTF-8 encoding"""
            if not value:
                return default
            if isinstance(value, bytes):
                try:
                    return value.decode('utf-8')
                except:
                    return str(value)
            return str(value).strip()

        if isinstance(qr_data, dict):
            # Nếu là fallback raw_data (chỉ có ID)
            if "raw_data" in qr_data and len(qr_data) == 1:
                info_html = f"""<!DOCTYPE html>
                <html>
                <head><meta charset="UTF-8"></head>
                <body style="font-family: Arial; color: #111827; margin: 0; padding: 10px;">
                    <div style="background-color: #DBEAFE; padding: 10px; border-radius: 5px; margin-bottom: 10px; border-left: 4px solid #2563EB;">
                        <p style="margin: 5px 0; font-weight: bold; color: #1E40AF;">QR CODE DETECTED</p>
                    </div>
                    <p style="margin: 5px 0; font-size: 12px; color: #374151; white-space: pre-wrap; line-height: 1.4;">{qr_data['raw_data']}</p>
                </body>
                </html>
                """
                self.info_text.setHtml(info_html)
            else:
                # Lấy dữ liệu từ database dictionary
                patient_id = safe_str(qr_data.get('patient_id', qr_data.get('ma_benh_nhan')))
                name = safe_str(qr_data.get('name', qr_data.get('ho_ten')))
                disease = safe_str(qr_data.get('disease', qr_data.get('ten_benh')), "(Chưa cập nhật)")
                phone = safe_str(qr_data.get('phone', qr_data.get('so_dien_thoai')), "(Chưa cập nhật)")
                prescription = safe_str(qr_data.get('prescription', qr_data.get('don_thuoc')), "Không có thông tin")
                
                # Clean up display
                if prescription.startswith('ID:') or prescription.startswith('Name:') or prescription.startswith('{'):
                    prescription = "Không có thông tin"
                
                info_html = f"""<!DOCTYPE html>
                <html>
                <head>
                    <meta charset="UTF-8">
                </head>
                <body style="font-family: Arial; color: #111827; margin: 0; padding: 10px;">
                    <div style="background-color: #DBEAFE; padding: 10px; border-radius: 5px; margin-bottom: 10px; border-left: 4px solid #2563EB;">
                        <p style="margin: 5px 0; font-weight: bold; color: #1E40AF;">QR CODE DETECTED</p>
                    </div>
                    
                    <div style="margin-bottom: 12px;">
                        <p style="margin: 5px 0; color: #6B7280; font-size: 11px; font-weight: bold;">MÃ BỆNH NHÂN</p>
                        <p style="margin: 3px 0; font-weight: bold; font-size: 14px; color: #2563EB;">{patient_id}</p>
                    </div>
                    
                    <div style="margin-bottom: 12px;">
                        <p style="margin: 5px 0; color: #6B7280; font-size: 11px; font-weight: bold;">HỌ VÀ TÊN</p>
                        <p style="margin: 3px 0; font-weight: bold; font-size: 13px; color: #111827;">{name}</p>
                    </div>
                    
                    <div style="margin-bottom: 12px;">
                        <p style="margin: 5px 0; color: #6B7280; font-size: 11px; font-weight: bold;">TÊN BỆNH</p>
                        <p style="margin: 3px 0; font-size: 12px; color: #374151;">{disease}</p>
                    </div>
                    
                    <div style="margin-bottom: 12px;">
                        <p style="margin: 5px 0; color: #6B7280; font-size: 11px; font-weight: bold;">SỐ ĐIỆN THOẠI</p>
                        <p style="margin: 3px 0; font-size: 12px; color: #374151;">{phone}</p>
                    </div>
                    
                    <div style="margin-top: 15px; padding-top: 10px; border-top: 1px solid #D6E4F0;">
                        <p style="margin: 5px 0; color: #6B7280; font-size: 11px; font-weight: bold;">ĐƠN THUỐC / HƯỚNG DẪN ĐIỀU TRỊ</p>
                        <p style="margin: 3px 0; font-size: 12px; color: #374151; white-space: pre-wrap; line-height: 1.4;">{prescription}</p>
                    </div>
                </body>
                </html>
                """
                self.info_text.setHtml(info_html)
        else:
            # Fallback cho string data
            info_html = f"""<!DOCTYPE html>
            <html>
            <head><meta charset="UTF-8"></head>
            <body style="font-family: Arial; color: #111827; margin: 0; padding: 10px;">
                <div style="background-color: #DBEAFE; padding: 10px; border-radius: 5px; margin-bottom: 10px; border-left: 4px solid #2563EB;">
                    <p style="margin: 5px 0; font-weight: bold; color: #1E40AF;">QR CODE DETECTED</p>
                </div>
                <p style="margin: 5px 0; font-size: 12px; color: #374151;">{qr_data}</p>
            </body>
            </html>
            """
            self.info_text.setHtml(info_html)
        
        self.info_text.setStyleSheet(f"""
            QTextEdit {{
                background-color: #F8FBFF;
                color: #111827;
                font-family: Arial;
                font-size: 12px;
                border: 2px solid #2563EB;
                border-radius: 8px;
                padding: 12px;
            }}
        """)

    def show_error(self, qr_id):
        """Hiển thị thông báo lỗi khi QR không tìm thấy dữ liệu"""
        error_html = f"""<!DOCTYPE html>
        <html>
        <head><meta charset="UTF-8"></head>
        <body style="font-family: Arial; color: #111827; margin: 0; padding: 10px;">
            <div style="background-color: #FEE2E2; padding: 15px; border-radius: 5px; border-left: 5px solid #EF4444;">
                <p style="margin: 5px 0; font-weight: bold; color: #991B1B; font-size: 14px;">⚠️ KHÔNG TÌM THẤY DỮ LIỆU</p>
                <p style="margin: 10px 0; font-size: 13px; color: #7F1D1D; font-weight: bold;">Vui lòng quét QR lại</p>
            </div>
        </body>
        </html>
        """
        self.info_text.setHtml(error_html)
        self.info_text.setStyleSheet(f"""
            QTextEdit {{
                background-color: #FFFFFF;
                color: #111827;
                font-family: Arial;
                font-size: 12px;
                border: 2px solid #EF4444;
                border-radius: 8px;
                padding: 12px;
            }}
        """)

    def clear_patient_info(self):
        """Xóa thông tin bệnh nhân"""
        self.info_text.clear()


class LogPanel(QWidget):
    """Bảng nhật ký nhận dạng riêng - responsive"""

    def __init__(self, parent=None):
        super().__init__(parent)
        # Responsive
        from PyQt5.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        dpi = screen.logicalDotsPerInch()
        width_inch = screen.geometry().width() / dpi
        self.is_small_screen = width_inch < 8
        self.base_font_size = 16 if not width_inch < 8 else 14
        self.last_log = ""
        self.logs = []
        self.init_ui()

    def init_ui(self):
        margin_val = 10 if not self.is_small_screen else 8
        spacing_val = 10 if not self.is_small_screen else 8
        layout = QVBoxLayout()
        layout.setContentsMargins(margin_val, margin_val, margin_val, margin_val)
        layout.setSpacing(spacing_val)

        title = QLabel("Lịch sử ")
        title.setFont(QFont("Arial", self.base_font_size, QFont.Bold))
        title.setStyleSheet("color: #2563EB;")
        layout.addWidget(title)

        sep = QLabel()
        sep.setMaximumHeight(1)
        sep.setStyleSheet("background-color: #D6E4F0;")
        layout.addWidget(sep)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        font_size = self.base_font_size
        self.log_text.setStyleSheet(f"""
            QTextEdit {{
                background-color: #FFFFFF;
                color: #111827;
                font-family: Consolas, monospace;
                font-size: {font_size}px;
                border: 1px solid #D6E4F0;
                border-radius: 8px;
                padding: 8px;
            }}
        """)
        layout.addWidget(self.log_text)

        self.setLayout(layout)

    def append_log(self, message):
        message = str(message).strip()
        if not message:
            return

        if message != self.last_log:
            self.logs.append(message)
            self.logs = self.logs[-200:]
            self.log_text.append(message)
            self.last_log = message

            scrollbar = self.log_text.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())

    def clear_logs(self):
        self.logs.clear()
        self.last_log = ""
        self.log_text.clear()

        return None
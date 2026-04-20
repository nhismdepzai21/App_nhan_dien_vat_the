"""Patient Management Window - Cửa sổ quản lý bệnh nhân"""

import json
import os
import base64
import sqlite3
from pathlib import Path
from datetime import datetime

from PyQt5.QtWidgets import (
    QMainWindow,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QWidget,
    QHeaderView,
    QSizePolicy,
)
from PyQt5.QtGui import QFont, QRegularExpressionValidator
from PyQt5.QtCore import Qt, QSize, QRegularExpression

try:
    import qrcode
except ImportError:
    qrcode = None


class PatientManagementWindow(QMainWindow):
    """Cửa sổ quản lý bệnh nhân"""
    
    # Aspect ratio options
    ASPECT_RATIO_4_3 = 4.0 / 3.0   # 4:3
    ASPECT_RATIO_16_9 = 16.0 / 9.0  # 16:9

    def __init__(self, parent=None, aspect_ratio="4:3"):
        super().__init__(parent)
        self.setWindowTitle("Quản Lý Bệnh Nhân - Bệnh Viện")
        
        # Responsive design - detect screen size
        self.screen_diagonal = 10  # default 10 inch
        self.is_small_screen = True
        self.is_portrait = False
        self.base_font_size = 11
        self.ui_scale = 1.0  # 100% scale
        self._detect_screen_size()
        
        # Thiết lập window flags - không cần button mặc định vì sẽ có custom header
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        
        self.setStyleSheet("QMainWindow { background-color: #FFFFFF; }")
        self.patients = []  # Danh sách bệnh nhân
        
        # Thiết lập đường dẫn cho database
        xla_path = Path(__file__).parent.parent.parent
        self.db_path = xla_path / "data" / "hospital_qr.db"
        
        # Khởi tạo database
        self._initialize_database()
        
        # Thiết lập tỉ lệ khung hình
        self.aspect_ratio = self.ASPECT_RATIO_4_3 if aspect_ratio != "16:9" else self.ASPECT_RATIO_16_9
        
        # Sử dụng kích thước cố định: vị trí (0, 0), kích thước (1024, 768) - optimized for Pi5, full screen capable
        self.setGeometry(0, 0, 1024, 768)
        
        # Cho phép resize với tỉ lệ tùy chỉnh
        self.setMinimumSize(QSize(800, 600))
        self.setMaximumSize(QSize(2560, 1440))
        self.last_width = self.width()
        self.last_height = self.height()
        
        # Flag để track khi init_ui đang chạy
        self._initializing = True
        
        try:
            self.init_ui()
        except Exception as e:
            print(f"[INIT] Lỗi khi khởi tạo UI: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self._initializing = False
    
    def _detect_screen_size(self):
        """Phát hiện kích thước màn hình và điều chỉnh UI scale"""
        from PyQt5.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        geometry = screen.geometry()
        dpi = screen.logicalDotsPerInch()
        
        # Tính kích thước màn hình (inch)
        width_inch = geometry.width() / dpi
        height_inch = geometry.height() / dpi
        self.screen_diagonal = (width_inch**2 + height_inch**2)**0.5
        
        # Xác định định hướng
        self.is_portrait = geometry.height() > geometry.width()
        
        # Màn hình nhỏ (5-8 inch)
        self.is_small_screen = self.screen_diagonal < 10
        
        # Điều chỉnh UI scale dựa trên diagonal
        if self.screen_diagonal < 6:
            self.ui_scale = 0.8
            self.base_font_size = 9
        elif self.screen_diagonal < 8:
            self.ui_scale = 0.9
            self.base_font_size = 10
        elif self.screen_diagonal < 10:
            self.ui_scale = 0.95
            self.base_font_size = 10
        else:
            self.ui_scale = 1.0
            self.base_font_size = 11
    
    def _initialize_database(self):
        """Khởi tạo database nếu chưa tồn tại"""
        try:
            # Tạo thư mục data nếu chưa tồn tại
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Tạo bảng patients nếu chưa tồn tại
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS patients (
                    patient_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    disease TEXT,
                    phone TEXT,
                    prescription TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            conn.commit()
            conn.close()
            print(f"[DB] Database khởi tạo thành công: {self.db_path}")
        except Exception as e:
            print(f"[DB] Lỗi khi khởi tạo database: {e}")
    
    def resizeEvent(self, event):
        """Duy trì tỉ lệ khung hình khi resize"""
        super().resizeEvent(event)
        
        # Không xử lý resize khi đang khởi tạo
        if hasattr(self, '_initializing') and self._initializing:
            return
        
        try:
            current_width = self.width()
            current_height = self.height()
            
            # Nếu thay đổi chiều rộng, điều chỉnh chiều cao
            if current_width != self.last_width:
                new_height = int(current_width / self.aspect_ratio)
                if new_height != current_height:
                    self.last_height = new_height
                    self.resize(current_width, new_height)
            # Nếu thay đổi chiều cao, điều chỉnh chiều rộng
            elif current_height != self.last_height:
                new_width = int(current_height * self.aspect_ratio)
                if new_width != current_width:
                    self.last_width = new_width
                    self.resize(new_width, current_height)
            
            self.last_width = current_width
            self.last_height = current_height
        except Exception as e:
            print(f"[RESIZE] Lỗi khi resize: {e}")

    def init_ui(self):
        # Main container layout
        container_layout = QVBoxLayout()
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)
        
        # === HEADER with close button ===
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(15, 10, 15, 10)
        header_layout.setSpacing(10)
        
        # Close button - góc trái
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(40, 40)
        close_btn.setFont(QFont("Arial", 18, QFont.Bold))
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, 
                    stop:0 #FF6B6B, stop:1 #EF4444);
                color: white;
                border: none;
                border-radius: 8px;
                font-weight: bold;
                padding: 0px;
                margin: 2px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, 
                    stop:0 #FF5252, stop:1 #DC2626);
                border: 1px solid #DC2626;
            }
            QPushButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, 
                    stop:0 #DC2626, stop:1 #B91C1C);
                border: 1px solid #991B1B;
                padding: 2px 0px 0px 2px;
            }
        """)
        close_btn.clicked.connect(self.close)
        header_layout.addWidget(close_btn, 0, Qt.AlignLeft)
        
        # Title
        title = QLabel("QUẢN LÝ BỆNH NHÂN")
        title.setFont(QFont("Arial", 16, QFont.Bold))
        title.setStyleSheet("color: #2563EB;")
        header_layout.addWidget(title)
        header_layout.addStretch()
        
        # Wrap header in widget for styling
        header_widget = QWidget()
        header_widget.setLayout(header_layout)
        header_widget.setStyleSheet("""
            QWidget { 
                background-color: #FFFFFF;
                border-bottom: 1px solid #E5E5E5;
            }
        """)
        container_layout.addWidget(header_widget)
        
        # Main content layout
        main_layout = QHBoxLayout()
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # === LEFT PANEL - Form nhập thông tin ===
        left_widget = QWidget()
        left_widget.setStyleSheet("QWidget { background-color: #FFFFFF; }")
        left_layout = QVBoxLayout()
        left_layout.setContentsMargins(8, 8, 8, 8)
        left_layout.setSpacing(10)

        # Title
        title = QLabel("THÔNG TIN BỆNH NHÂN")
        title.setFont(QFont("timenewroman", 14, QFont.Bold))
        title.setStyleSheet("color: #2563EB;")
        left_layout.addWidget(title)

        # Separator
        sep = QLabel()
        sep.setMaximumHeight(2)
        sep.setStyleSheet("background-color: #E5E5E5;")
        left_layout.addWidget(sep)

        # ID Bệnh nhân
        id_label = QLabel("ID Bệnh nhân")
        id_label.setFont(QFont("timenewroman", 11, QFont.Bold))
        left_layout.addWidget(id_label)
        self.id_input = QLineEdit()
        self.id_input.setPlaceholderText("VD. B01, B02, ...")
        self.id_input.setFont(QFont("timenewroman", 11))
        self.id_input.setMinimumHeight(35)
        self.id_input.setStyleSheet("QLineEdit { border: 1px solid #D5D5D5; border-radius: 4px; padding: 6px; background-color: #FFFFFF; }")
        left_layout.addWidget(self.id_input)

        # Họ và tên
        name_label = QLabel("Họ và tên")
        name_label.setFont(QFont("timenewroman", 11, QFont.Bold))
        left_layout.addWidget(name_label)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("VD. Nguyễn Văn A")
        self.name_input.setFont(QFont("timenewroman", 11))
        self.name_input.setMinimumHeight(35)
        self.name_input.setStyleSheet("QLineEdit { border: 1px solid #D5D5D5; border-radius: 4px; padding: 6px; background-color: #FFFFFF; }")
        left_layout.addWidget(self.name_input)

        # Tên bệnh
        disease_label = QLabel("Tên bệnh")
        disease_label.setFont(QFont("timenewroman", 11, QFont.Bold))
        left_layout.addWidget(disease_label)
        self.disease_input = QLineEdit()
        self.disease_input.setPlaceholderText("VD. Cợm, Đau đầu, ...")
        self.disease_input.setFont(QFont("timenewroman", 11))
        self.disease_input.setMinimumHeight(35)
        self.disease_input.setStyleSheet("QLineEdit { border: 1px solid #D5D5D5; border-radius: 4px; padding: 6px; background-color: #FFFFFF; }")
        left_layout.addWidget(self.disease_input)
        # Số điện thoại
        phone_label = QLabel("Số điện thoai (SDT)")
        phone_label.setFont(QFont("timenewroman", 11, QFont.Bold))
        left_layout.addWidget(phone_label)
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("VD. 0901234567")
        self.phone_input.setFont(QFont("timenewroman", 11))
        self.phone_input.setMinimumHeight(35)
        self.phone_input.setMaxLength(10)  # Tối đa 10 ký tự
        # Chỉ cho phép nhập số (0-9)
        phone_regex = QRegularExpression("^[0-9]{0,10}$")
        phone_validator = QRegularExpressionValidator(phone_regex)
        self.phone_input.setValidator(phone_validator)
        self.phone_input.setStyleSheet("QLineEdit { border: 1px solid #D5D5D5; border-radius: 4px; padding: 6px; background-color: #FFFFFF; }")
        left_layout.addWidget(self.phone_input)

        # Đơn thuốc
        prescription_label = QLabel("Đơn thuốc")
        prescription_label.setFont(QFont("timenewroman", 11, QFont.Bold))
        left_layout.addWidget(prescription_label)
        self.prescription_input = QTextEdit()
        self.prescription_input.setPlaceholderText("Nhập thông tin đơn thuốc...")
        self.prescription_input.setFont(QFont("timenewroman", 11))
        self.prescription_input.setMinimumHeight(120)
        self.prescription_input.setStyleSheet("QTextEdit { border: 1px solid #D5D5D5; border-radius: 4px; padding: 6px; background-color: #FFFFFF; }")
        left_layout.addWidget(self.prescription_input)

        # Buttons
        button_layout = QVBoxLayout()
        button_layout.setSpacing(10)

        self.save_btn = QPushButton("Lưu thông tin")
        self.save_btn.setFont(QFont("timenewroman", 12, QFont.Bold))
        self.save_btn.setMinimumHeight(45)
        self.save_btn.setStyleSheet("""
            QPushButton {
                background-color: #3B82F6;
                color: white;
                border: none;
                border-radius: 6px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #2563EB;
            }
            QPushButton:pressed {
                opacity: 0.8;
            }
        """)
        self.save_btn.clicked.connect(self.on_save_patient)
        button_layout.addWidget(self.save_btn)

        self.delete_btn = QPushButton("XÓA")
        self.delete_btn.setFont(QFont("timenewroman", 12, QFont.Bold))
        self.delete_btn.setMinimumHeight(45)
        self.delete_btn.setStyleSheet("""
            QPushButton {
                background-color: #EF4444;
                color: white;
                border: none;
                border-radius: 6px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #DC2626;
            }
            QPushButton:pressed {
                opacity: 0.8;
            }
        """)
        self.delete_btn.clicked.connect(self.on_delete_patient)
        button_layout.addWidget(self.delete_btn)

        left_layout.addLayout(button_layout)
        left_layout.addStretch()

        left_widget.setLayout(left_layout)
        left_widget.setMinimumWidth(280)
        left_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # === RIGHT PANEL - Danh sách bệnh nhân ===
        right_widget = QWidget()
        right_widget.setStyleSheet("QWidget { background-color: #FFFFFF; }")
        right_layout = QVBoxLayout()
        right_layout.setContentsMargins(8, 8, 8, 8)
        right_layout.setSpacing(10)

        # Title
        right_title = QLabel("DANH SÁCH BỆNH NHÂN")
        right_title.setFont(QFont("timenewroman", 14, QFont.Bold))
        right_title.setStyleSheet("color: #2563EB;")
        right_layout.addWidget(right_title)

        # Separator
        right_sep = QLabel()
        right_sep.setMaximumHeight(2)
        right_sep.setStyleSheet("background-color: #E5E5E5;")
        right_layout.addWidget(right_sep)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["ID", "Họ và tên", "SĐT", "Tên bệnh", "Đơn thuốc"])
        self.table.setFont(QFont("timenewroman", int(12 * self.ui_scale)))
        self.table.horizontalHeader().setFont(QFont("timenewroman", int(12 * self.ui_scale), QFont.Bold))
        
        # Set responsive column widths based on screen size
        col_widths = [
            int(100 * self.ui_scale),    # ID
            int(150 * self.ui_scale),    # Họ và tên
            int(120 * self.ui_scale),   # SĐT
            int(150 * self.ui_scale),   # Tên bệnh
            int(200 * self.ui_scale),   # Đơn thuốc
        ]
        for col, width in enumerate(col_widths):
            self.table.setColumnWidth(col, width)
        
        # Set minimum row height to show multiple lines
        self.table.verticalHeader().setDefaultSectionSize(int(60 * self.ui_scale))
        
        # Allow last column to stretch and fill available space
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        
        self.table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #D5D5D5;
                border-radius: 6px;
                background-color: #FFFFFF;
                gridline-color: #E5E5E5;
            }
            QHeaderView::section {
                background-color: #F5F5F5;
                color: #333333;
                padding: 8px;
                border: 1px solid #D5D5D5;
                font-weight: bold;
            }
            QTableWidget::item {
                padding: 8px;
                background-color: #FFFFFF;
                color: #1F2937;
                border-bottom: 1px solid #E5E5E5;
            }
            QTableWidget::item:selected {
                background-color: #F0F0F0;
                color: #000000;
            }
            QTableWidget::cornerButton {
                background-color: #F5F5F5;
            }
        """)
        
        self.table.cellClicked.connect(self.on_table_cell_clicked)
        right_layout.addWidget(self.table)

        right_widget.setLayout(right_layout)
        right_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # Add to main layout
        main_layout.addWidget(left_widget, 0)
        main_layout.addWidget(right_widget, 1)
        
        # Add main layout to container
        container_layout.addLayout(main_layout)
        
        # Set central widget
        central_widget = QWidget()
        central_widget.setLayout(container_layout)
        self.setCentralWidget(central_widget)
        
        # Tải dữ liệu bệnh nhân từ file
        self.load_patients()

    def on_save_patient(self):
        """Lưu thông tin bệnh nhân"""
        patient_id = self.id_input.text().strip()
        name = self.name_input.text().strip()
        disease = self.disease_input.text().strip()
        prescription = self.prescription_input.toPlainText().strip()
        phone = self.phone_input.text().strip()

        if not patient_id or not name:
            return

        # Kiểm tra xem ID có tồn tại không
        existing_row = None
        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).text() == patient_id:
                existing_row = row
                break

        if existing_row is not None:
            # Cập nhật bệnh nhân
            self.table.setItem(existing_row, 1, QTableWidgetItem(name))
            self.table.setItem(existing_row, 2, QTableWidgetItem(phone))
            self.table.setItem(existing_row, 3, QTableWidgetItem(disease))
            item_prescription = QTableWidgetItem(prescription)
            item_prescription.setFlags(item_prescription.flags() | Qt.TextSelectableByMouse)
            self.table.setItem(existing_row, 4, item_prescription)
        else:
            # Thêm bệnh nhân mới
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(patient_id))
            self.table.setItem(row, 1, QTableWidgetItem(name))
            self.table.setItem(row, 2, QTableWidgetItem(phone))
            self.table.setItem(row, 3, QTableWidgetItem(disease))
            item_prescription = QTableWidgetItem(prescription)
            item_prescription.setFlags(item_prescription.flags() | Qt.TextSelectableByMouse)
            self.table.setItem(row, 4, item_prescription)

        # Tạo QR code
        self.generate_qr_code(patient_id, name, disease, phone, prescription)
        
        # Lưu dữ liệu vào file
        self.save_patients()
        
        # Tự động điều chỉnh chiều cao hàng để hiển thị full nội dung
        try:
            self.table.resizeRowsToContents()
        except Exception as e:
            print(f"[TABLE] Lỗi khi resize rows: {e}")
            # Fallback: set fixed row height
            for row in range(self.table.rowCount()):
                self.table.setRowHeight(row, int(60 * self.ui_scale))
        
        # Xóa form
        self.clear_form()

    def on_delete_patient(self):
        """Xóa bệnh nhân"""
        current_row = self.table.currentRow()
        if current_row >= 0:
            # Lấy ID bệnh nhân trước khi xóa
            patient_id = self.table.item(current_row, 0).text()
            
            # Xóa từ database
            try:
                conn = sqlite3.connect(str(self.db_path))
                cursor = conn.cursor()
                cursor.execute('DELETE FROM patients WHERE patient_id = ?', (patient_id,))
                conn.commit()
                conn.close()
                print(f"[DB] Đã xóa bệnh nhân {patient_id} từ database")
            except Exception as e:
                print(f"[DB] Lỗi khi xóa bệnh nhân: {e}")
            
            # Xóa từ bảng
            self.table.removeRow(current_row)
            self.clear_form()

    def on_table_cell_clicked(self, row, column):
        """Khi click vào ô trong bảng, cập nhật form"""
        try:
            # Kiểm tra hàng có hợp lệ không
            if row < 0 or row >= self.table.rowCount():
                return
            
            # Lấy dữ liệu từ bảng
            item_id = self.table.item(row, 0)
            item_name = self.table.item(row, 1)
            item_phone = self.table.item(row, 2)
            item_disease = self.table.item(row, 3)
            item_prescription = self.table.item(row, 4)
            
            # Kiểm tra các item có tồn tại không
            if not all([item_id, item_name, item_phone, item_disease, item_prescription]):
                print(f"[TABLE] Lỗi: Một số cell không có dữ liệu ở hàng {row}")
                return
            
            # Gán dữ liệu vào form
            patient_id = item_id.text()
            name = item_name.text()
            phone = item_phone.text()
            disease = item_disease.text()
            prescription = item_prescription.text()
            
            self.id_input.setText(patient_id)
            self.name_input.setText(name)
            self.disease_input.setText(disease)
            self.phone_input.setText(phone)
            self.prescription_input.setText(prescription)
            
        except Exception as e:
            print(f"[TABLE] Lỗi khi click vào bảng: {e}")
            import traceback
            traceback.print_exc()

    def generate_qr_code(self, patient_id, name, disease, phone, prescription):
        """Tạo QR code và lưu vào folder bệnh nhân"""
        if qrcode is None:
            return False
        
        try:
            # Tạo đường dẫn folder bệnh nhân
            from pathlib import Path
            
            # Tìm đường dẫn đến thư mục xla
            xla_path = Path(__file__).parent.parent.parent  # Robot_follow_pi5
            benhnhan_dir = xla_path / "Benhnhan" / name
            
            # Tạo folder nếu chưa tồn tại
            benhnhan_dir.mkdir(parents=True, exist_ok=True)
            
            # Chỉ mã hóa ID bệnh nhân vào QR code
            qr_data = str(patient_id)
            print(f"[QR ENCODE] Patient ID: {qr_data}")
            
            # Tạo QR code với ID bệnh nhân
            qr = qrcode.QRCode(
                version=None,  # Auto-detect version
                error_correction=qrcode.constants.ERROR_CORRECT_H,
                box_size=10,
                border=4,
            )
            qr.add_data(qr_data, optimize=20)
            qr.make(fit=True)
            
            # Tạo ảnh
            img = qr.make_image(fill_color="black", back_color="white")
            
            # Lưu ảnh
            qr_path = benhnhan_dir / f"{patient_id}_qrcode.png"
            img.save(str(qr_path))
            
            return True
        except Exception as e:
            import logging
            logging.error(f"Lỗi khi tạo QR code: {e}")
            return False

    def save_patients(self):
        """Lưu danh sách bệnh nhân vào database"""
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Lưu tất cả các bệnh nhân trong bảng vào database
            for row in range(self.table.rowCount()):
                patient_id = self.table.item(row, 0).text()
                name = self.table.item(row, 1).text()
                phone = self.table.item(row, 2).text()
                disease = self.table.item(row, 3).text()
                prescription = self.table.item(row, 4).text()
                
                # Sử dụng INSERT OR REPLACE để cập nhật hoặc thêm mới
                cursor.execute('''
                    INSERT OR REPLACE INTO patients 
                    (patient_id, name, disease, phone, prescription, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (patient_id, name, disease, phone, prescription, datetime.now().isoformat()))
            
            conn.commit()
            conn.close()
            print(f"[DB] Đã lưu {self.table.rowCount()} bệnh nhân vào {self.db_path}")
            return True
        except Exception as e:
            import logging
            logging.error(f"Lỗi khi lưu dữ liệu bệnh nhân: {e}")
            print(f"[DB] Lỗi: {e}")
            return False

    def load_patients(self):
        """Tải danh sách bệnh nhân từ database"""
        try:
            print(f"[LOAD] Database path: {self.db_path}")
            print(f"[LOAD] Database exists: {self.db_path.exists()}")
            
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Lấy tất cả các bệnh nhân từ database
            cursor.execute('SELECT patient_id, name, phone, disease, prescription FROM patients ORDER BY created_at DESC')
            patients_list = cursor.fetchall()
            conn.close()
            
            print(f"[LOAD] Found {len(patients_list)} patients")
            for patient in patients_list:
                print(f"[LOAD] Patient: {patient[0]} - {patient[1]}")
            
            # Xóa tất cả các hàng hiện tại
            self.table.setRowCount(0)
            
            # Thêm dữ liệu từ database vào bảng
            for patient in patients_list:
                row = self.table.rowCount()
                self.table.insertRow(row)
                self.table.setItem(row, 0, QTableWidgetItem(patient[0]))  # patient_id
                self.table.setItem(row, 1, QTableWidgetItem(patient[1]))  # name
                self.table.setItem(row, 2, QTableWidgetItem(patient[2]))  # phone
                self.table.setItem(row, 3, QTableWidgetItem(patient[3]))  # disease
                item_prescription = QTableWidgetItem(patient[4])  # prescription
                item_prescription.setFlags(item_prescription.flags() | Qt.TextSelectableByMouse)
                self.table.setItem(row, 4, item_prescription)
            
            # Tự động điều chỉnh chiều cao hàng để hiển thị full nội dung
            if len(patients_list) > 0:
                try:
                    self.table.resizeRowsToContents()
                except Exception as e:
                    print(f"[TABLE] Lỗi khi resize rows: {e}")
                    # Fallback: set fixed row height
                    for row in range(self.table.rowCount()):
                        self.table.setRowHeight(row, int(60 * self.ui_scale))
            
            print(f"[DB] Đã tải {len(patients_list)} bệnh nhân từ {self.db_path}")
            return True
        except Exception as e:
            import logging
            logging.error(f"Lỗi khi tải dữ liệu bệnh nhân: {e}")
            print(f"[DB] Lỗi: {e}")
            return False

    def clear_form(self):
        """Xóa dữ liệu từ form"""
        self.id_input.clear()
        self.name_input.clear()
        self.disease_input.clear()
        self.phone_input.clear()
        self.prescription_input.clear()

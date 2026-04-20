"""Statistics Window - Cửa sổ thống kê hệ thống"""

import os
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from collections import defaultdict

from PyQt5.QtWidgets import (
    QMainWindow,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QPushButton,
    QWidget,
    QMessageBox,
    QTabWidget,
    QSizePolicy,
)
from PyQt5.QtGui import QFont, QPainter, QColor
from PyQt5.QtCore import Qt, QTimer, QSize, QPoint
from PyQt5.QtChart import QChart, QChartView, QBarSeries, QBarSet, QBarCategoryAxis, QValueAxis


class ClickableChartView(QChartView):
    """Custom chart view with click detection"""
    def __init__(self, chart, on_click_callback=None):
        super().__init__(chart)
        self.on_click_callback = on_click_callback
    
    def mousePressEvent(self, event):
        if self.on_click_callback:
            self.on_click_callback(event.pos())
        super().mousePressEvent(event)


class StatisticsWindow(QMainWindow):
    """Cửa sổ thống kê hệ thống - 3 tabs cho 3 loại tương tác"""
    
    def __init__(self, parent=None, db_path=None):
        super().__init__(parent)
        self.setWindowTitle("Thống Kê Hệ Thống")
        
        # Responsive design - detect screen size
        self.screen_diagonal = 10  # default 10 inch
        self.is_small_screen = True
        self.is_portrait = False
        self.base_font_size = 11
        self.ui_scale = 1.0  # 100% scale
        self._detect_screen_size()
        
        # Set database path
        if db_path:
            self.db_path = Path(db_path) if not isinstance(db_path, Path) else db_path
        else:
            self.db_path = Path(__file__).parent.parent.parent / "data" / "thongke.db"
        
        # Initialize database with required tables
        self._initialize_database()
        
        # Drill-down state for each tab
        self.drill_down_state = {
            "combined": {"level": "month", "filter_value": None},  # Tab tổng hợp
        }
        
        # Set window size - Resolution 1024x768 (4:3 aspect ratio) optimized for Pi5, full screen capable
        self.setGeometry(0, 0, 1024, 768)
        
        # Set window flags - không cần button mặc định vì sẽ có custom header
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        
        # Set responsive size constraints
        self.setMinimumSize(QSize(800, 600))
        self.setMaximumSize(QSize(2560, 1440))
        
        self.setStyleSheet("""
            QMainWindow {
                background-color: #F4F8FB;
            }
            QTabWidget::pane {
                border: 1px solid #E2E8F0;
                background-color: #F4F8FB;
            }
            QTabBar::tab {
                background-color: #EFF6FF;
                color: #1F2937;
                padding: 6px 16px;
                border: 1px solid #DBEAFE;
                border-bottom: none;
                margin-right: 2px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background-color: #FFFFFF;
                border: 1px solid #DBEAFE;
                border-bottom: 1px solid #FFFFFF;
            }
            QTabBar::tab:hover:!selected {
                background-color: #F0F9FF;
            }
        """)
        
        # Timer for auto-update (disabled)
        # self.update_timer = QTimer()
        # self.update_timer.timeout.connect(self._auto_refresh_charts)
        # self.update_timer.start(5000)  # Auto-update every 5 seconds
        
        self.init_ui()
        self.refresh_all_charts()
        self._debug_check_database()
    
    def _debug_check_database(self):
        """Debug function để kiểm tra dữ liệu trong database"""
        try:
            if not self.db_path.exists():
                print(f"[DEBUG] Database file not found: {self.db_path}")
                return
            
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            print(f"\n[DEBUG] ========== DATABASE CHECK ==========")
            print(f"[DEBUG] Database path: {self.db_path}")
            
            # Check doctor_detections
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='doctor_detections'")
            if cursor.fetchone():
                cursor.execute("SELECT COUNT(*) as count FROM doctor_detections")
                count = cursor.fetchone()[0]
                print(f"[DEBUG] doctor_detections: {count} records")
                if count > 0:
                    cursor.execute("SELECT doctor_id, detected_at FROM doctor_detections ORDER BY detected_at DESC LIMIT 10")
                    for row in cursor.fetchall():
                        print(f"[DEBUG]   doctor_id={row[0]}, time={row[1]}")
            else:
                print(f"[DEBUG] Table 'doctor_detections' not found")
            
            # Check medicine_interactions
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='medicine_interactions'")
            if cursor.fetchone():
                cursor.execute("SELECT COUNT(*) as count FROM medicine_interactions")
                count = cursor.fetchone()[0]
                print(f"[DEBUG] medicine_interactions: {count} records")
            else:
                print(f"[DEBUG] Table 'medicine_interactions' not found")
            
            # Check patient_qr_interactions
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='patient_qr_interactions'")
            if cursor.fetchone():
                cursor.execute("SELECT COUNT(*) as count FROM patient_qr_interactions")
                count = cursor.fetchone()[0]
                print(f"[DEBUG] patient_qr_interactions: {count} records")
            else:
                print(f"[DEBUG] Table 'patient_qr_interactions' not found")
            
            print(f"[DEBUG] ======================================\n")
            conn.close()
        except Exception as e:
            print(f"[DEBUG ERROR] {e}")
    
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
        """Khởi tạo các bảng thống kê nếu chưa tồn tại"""
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            print(f"[DB] Database directory: {self.db_path.parent}")
            print(f"[DB] Database file: {self.db_path}")
            print(f"[DB] Directory exists: {self.db_path.parent.exists()}")
            print(f"[DB] Is writable: {os.access(str(self.db_path.parent), os.W_OK)}")
            
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            print(f"[DB] Connected to database: {self.db_path}")
            
            # Bảng phát hiện bác sĩ - schema: id, doctor_id, detected_at (count via GROUP BY on query)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS doctor_detections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    doctor_id INTEGER,
                    detected_at TIMESTAMP
                )
            ''')
            print("[DB] doctor_detections table created/verified")

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS doctor_daily_seen_ids (
                    state_date TEXT NOT NULL,
                    doctor_id INTEGER NOT NULL,
                    first_detected_at TIMESTAMP,
                    PRIMARY KEY (state_date, doctor_id)
                )
            ''')
            print("[DB] doctor_daily_seen_ids table created/verified")
            
            # Bảng tương tác thêm thuốc
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS medicine_interactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    medicine_num INTEGER,
                    created_at TIMESTAMP
                )
            ''')
            print("[DB] medicine_interactions table created/verified")
            
            # Bảng tương tác quét QR bệnh nhân
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS patient_qr_interactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    patient_id TEXT,
                    scanned_at TIMESTAMP
                )
            ''')
            print("[DB] patient_qr_interactions table created/verified")
            
            conn.commit()
            conn.close()
            print(f"[DB] Database tables initialized successfully")
            print(f"[DB] File exists now: {self.db_path.exists()}")
            
        except Exception as e:
            import traceback
            error_msg = f"Initialize database error: {e}\n\n{traceback.format_exc()}"
            print(f"[ERROR] {error_msg}")
            QMessageBox.critical(self, "Lỗi Database", error_msg)
    
    def init_ui(self):
        """Khởi tạo giao diện với 3 tabs"""
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Header
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(10, 8, 10, 8)
        header_layout.setSpacing(8)
        
        # Exit button - góc trái
        exit_btn = QPushButton("✕")
        exit_btn.setFixedSize(40, 40)
        exit_btn.setFont(QFont("Arial", 18, QFont.Bold))
        exit_btn.setCursor(Qt.PointingHandCursor)
        exit_btn.setStyleSheet("""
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
        exit_btn.clicked.connect(self.close)
        header_layout.addWidget(exit_btn)
        
        # Title
        title = QLabel("THỐNG KÊ HỆ THỐNG")
        title.setFont(QFont("Arial", 16, QFont.Bold))
        title.setStyleSheet("color: #2563EB;")
        header_layout.addWidget(title)
        header_layout.addStretch()
        
        # Refresh button
        refresh_btn = QPushButton("↻ Làm mới")
        refresh_btn.setFont(QFont("Arial", 10, QFont.Bold))
        refresh_btn.setMinimumHeight(32)
        refresh_btn.setMinimumWidth(100)
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #3B82F6;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #2563EB;
            }
            QPushButton:pressed {
                background-color: #1D4ED8;
            }
        """)
        refresh_btn.clicked.connect(self.refresh_all_charts)
        header_layout.addWidget(refresh_btn)
        
        # Wrap header in widget for styling
        header_widget = QWidget()
        header_widget.setLayout(header_layout)
        header_widget.setStyleSheet("""
            QWidget { 
                background-color: #FFFFFF;
                border-bottom: 1px solid #E5E5E5;
            }
        """)
        main_layout.addWidget(header_widget)
        
        # Combined statistics tab (simplified - only time-based view)
        self.combined_tab = self._create_stat_tab("📊 Thống Kê Hệ Thống", "combined")
        self.combined_tab.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        main_layout.addWidget(self.combined_tab)
        
        # Set central widget
        central_widget = QWidget()
        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)
    
    def _create_stat_tab(self, title, tab_type):
        """Tạo một tab thống kê với chart và filter"""
        widget = QWidget()
        widget.setStyleSheet("QWidget { background-color: #FFFFFF; }")
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        
        # Navigation bar (for drill-down)
        nav_layout = QHBoxLayout()
        nav_layout.setContentsMargins(8, 8, 8, 4)
        nav_layout.setSpacing(8)
        
        back_btn = QPushButton("← Quay lại")
        back_btn.setFont(QFont("Arial", 10, QFont.Bold))
        back_btn.setMinimumHeight(28)
        back_btn.setMinimumWidth(80)
        back_btn.setVisible(False)
        back_btn.setStyleSheet("""
            QPushButton {
                background-color: #EF4444;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 4px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #DC2626;
            }
            QPushButton:pressed {
                background-color: #B91C1C;
            }
        """)
        
        drill_label = QLabel("")
        drill_label.setFont(QFont("Arial", 10, QFont.Bold))
        drill_label.setStyleSheet("color: #0891B2;")
        
        nav_layout.addWidget(back_btn)
        nav_layout.addWidget(drill_label)
        nav_layout.addStretch()
        layout.addLayout(nav_layout)
        
        # Filter
        filter_layout = QHBoxLayout()
        filter_layout.setContentsMargins(8, 4, 8, 8)
        filter_layout.setSpacing(8)
        filter_label = QLabel("Hiển thị theo:")
        filter_label.setFont(QFont("Arial", 11, QFont.Bold))
        filter_layout.addWidget(filter_label)
        
        combo = QComboBox()
        combo.addItem("Hôm nay", "today")
        combo.addItem("30 ngày qua", "30days")
        combo.addItem("Theo tháng", "month")
        combo.setMinimumWidth(150)
        combo.setFont(QFont("Arial", 11))
        combo.setStyleSheet("""
            QComboBox {
                background-color: #F3F4F6;
                border: 1px solid #D6E4F0;
                border-radius: 6px;
                padding: 6px 10px;
                color: #1F2937;
            }
        """)
        filter_layout.addWidget(combo)
        filter_layout.addStretch()
        layout.addLayout(filter_layout)
        
        # Chart
        chart = QChart()
        chart.setTitle(title)
        chart.setTitleFont(QFont("Arial", 13, QFont.Bold))
        chart.setBackgroundBrush(Qt.white)
        chart.setAnimationOptions(QChart.SeriesAnimations)
        
        def on_chart_clicked(pos):
            self._on_chart_bar_clicked(tab_type, pos)
        
        chart_view = ClickableChartView(chart, on_chart_clicked)
        chart_view.setRenderHint(QPainter.Antialiasing)
        chart_view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        chart_view.setStyleSheet("""
            QChartView {
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                background-color: #FFFFFF;
            }
        """)
        layout.addWidget(chart_view)
        
        # Info panel
        info_layout = QHBoxLayout()
        info_layout.setContentsMargins(8, 8, 8, 8)
        info_layout.setSpacing(15)
        
        total_label = QLabel("Tổng: 0")
        total_label.setFont(QFont("Arial", 11, QFont.Bold))
        total_label.setStyleSheet("color: #059669;")
        info_layout.addWidget(total_label)
        
        avg_label = QLabel("Trung bình: 0")
        avg_label.setFont(QFont("Arial", 11, QFont.Bold))
        avg_label.setStyleSheet("color: #0891B2;")
        info_layout.addWidget(avg_label)
        
        max_label = QLabel("Cao nhất: 0")
        max_label.setFont(QFont("Arial", 11, QFont.Bold))
        max_label.setStyleSheet("color: #D97706;")
        info_layout.addWidget(max_label)
        
        info_layout.addStretch()
        layout.addLayout(info_layout)
        
        # Store references
        combo.currentTextChanged.connect(self.refresh_all_charts)
        back_btn.clicked.connect(lambda: self._on_back_clicked(tab_type))
        
        widget.chart = chart
        widget.chart_view = chart_view
        widget.combo = combo
        widget.total_label = total_label
        widget.avg_label = avg_label
        widget.max_label = max_label
        widget.tab_type = tab_type
        widget.back_btn = back_btn
        widget.drill_label = drill_label
        
        widget.setLayout(layout)
        return widget
    
    def get_filter_data(self, table_name, filter_type, tab_type=None):
        """Lấy dữ liệu từ database theo table và filter (hỗ trợ drill-down)"""
        try:
            if not self.db_path or not self.db_path.exists():
                return {}  # Không có dữ liệu, trả về rỗng
            
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            data = defaultdict(int)
            
            # Xác định time column name và cách đếm
            if table_name == "doctor_detections":
                time_col = "detected_at"
                count_expr = "COUNT(DISTINCT doctor_id)"
            elif table_name == "medicine_interactions":
                time_col = "created_at"
                count_expr = "COUNT(*)"
            else:  # patient_qr_interactions
                time_col = "scanned_at"
                count_expr = "COUNT(*)"
            
            # Get drill-down state if available
            drill_state = self.drill_down_state.get(tab_type, {"level": "month", "filter_value": None}) if tab_type else {"level": "month", "filter_value": None}
            
            try:
                if filter_type == "today":
                    # If in drill-down "hour" level, filter by specific date
                    if drill_state["level"] == "hour" and drill_state["filter_value"]:
                        date_filter = drill_state["filter_value"]
                        query = f"""
                            SELECT strftime('%H:00', {time_col}) as hour, {count_expr} as count
                            FROM {table_name}
                            WHERE DATE({time_col}) = ?
                            GROUP BY hour
                            ORDER BY hour
                        """
                        cursor.execute(query, (date_filter,))
                    else:
                        today = datetime.now().strftime("%Y-%m-%d")
                        query = f"""
                            SELECT strftime('%H:00', {time_col}) as hour, {count_expr} as count
                            FROM {table_name}
                            WHERE DATE({time_col}) = ?
                            GROUP BY hour
                            ORDER BY hour
                        """
                        cursor.execute(query, (today,))
                    
                    for hour, count in cursor.fetchall():
                        data[hour] = count
                        
                elif filter_type == "30days":
                    # If in drill-down "day" level, filter by specific month
                    if drill_state["level"] == "day" and drill_state["filter_value"]:
                        month_filter = drill_state["filter_value"]
                        query = f"""
                            SELECT DATE({time_col}) as date, {count_expr} as count
                            FROM {table_name}
                            WHERE strftime('%Y-%m', {time_col}) = ?
                            GROUP BY DATE({time_col})
                            ORDER BY date
                        """
                        cursor.execute(query, (month_filter,))
                    else:
                        query = f"""
                            SELECT DATE({time_col}) as date, {count_expr} as count
                            FROM {table_name}
                            WHERE DATE({time_col}) >= DATE('now', '-30 days')
                            GROUP BY DATE({time_col})
                            ORDER BY date
                        """
                        cursor.execute(query)
                    
                    for date, count in cursor.fetchall():
                        data[date] = count
                        
                elif filter_type == "month":
                    query = f"""
                        SELECT strftime('%Y-%m', {time_col}) as month, {count_expr} as count
                        FROM {table_name}
                        GROUP BY month
                        ORDER BY month DESC
                        LIMIT 12
                    """
                    cursor.execute(query)
                    results = cursor.fetchall()
                    for month, count in reversed(results):
                        data[month] = count
                        
            except sqlite3.OperationalError as e:
                print(f"[ERROR] Query error for {table_name}: {e}")
                conn.close()
                return {}  # Không có dữ liệu, trả về rỗng
            
            conn.close()
            return dict(data) if data else {}  # Không fake data, trả về rỗng nếu không có
            
        except Exception as e:
            print(f"[ERROR] get_filter_data exception: {e}")
            return {}  # Không có dữ liệu, trả về rỗng
    

    
    def refresh_all_charts(self):
        """Cập nhật biểu đồ tổng hợp"""
        try:
            self._update_combined_chart_tab()
        except Exception as e:
            print(f"[ERROR] refresh_all_charts: {e}")
            import traceback
            traceback.print_exc()
    
    def _update_combined_chart_tab(self):
        """Cập nhật biểu đồ tổng hợp 3 bảng"""
        try:
            tab = self.combined_tab
            filter_type = tab.combo.currentData()
            if filter_type is None:
                filter_type = "today"
            
            # Update drill_down_state level based on current filter
            state = self.drill_down_state[tab.tab_type]
            if state["level"] == "month" or not hasattr(state, "_base_level"):
                if filter_type == "today":
                    state["_actual_level"] = "hour"
                elif filter_type == "30days":
                    state["_actual_level"] = "day"
                else:  # month
                    state["_actual_level"] = "month"
            
            # Get data from all 3 tables
            doctor_data = self.get_filter_data("doctor_detections", filter_type, "combined")
            medicine_data = self.get_filter_data("medicine_interactions", filter_type, "combined")
            qr_data = self.get_filter_data("patient_qr_interactions", filter_type, "combined")
            
            # Merge all data keys
            all_keys = set()
            all_keys.update(doctor_data.keys())
            all_keys.update(medicine_data.keys())
            all_keys.update(qr_data.keys())
            
            if not all_keys:
                tab.total_label.setText("Tổng: 0")
                tab.avg_label.setText("Trung bình: 0")
                tab.max_label.setText("Cao nhất: 0")
                return
            
            # Create new chart
            new_chart = QChart()
            new_chart.setTitle("📊 Thống Kê Hệ Thống")
            new_chart.setTitleFont(QFont("Arial", 13, QFont.Bold))
            new_chart.setBackgroundBrush(Qt.white)
            new_chart.setAnimationOptions(QChart.SeriesAnimations)
            
            # Create bar sets for each table
            doctor_set = QBarSet("👨‍⚕️ Bác Sĩ")
            doctor_set.setColor(QColor("#06B6D4"))  # Cyan
            
            medicine_set = QBarSet("💊 Thêm Thuốc")
            medicine_set.setColor(QColor("#A855F7"))  # Purple
            
            qr_set = QBarSet("🏥 Quét QR")
            qr_set.setColor(QColor("#10B981"))  # Green
            
            # Sort keys and populate bar sets
            categories = []
            doctor_values = []
            medicine_values = []
            qr_values = []
            
            for label in sorted(all_keys):
                categories.append(str(label))
                doctor_val = doctor_data.get(label, 0)
                medicine_val = medicine_data.get(label, 0)
                qr_val = qr_data.get(label, 0)
                
                doctor_values.append(doctor_val)
                medicine_values.append(medicine_val)
                qr_values.append(qr_val)
                
                doctor_set.append(doctor_val)
                medicine_set.append(medicine_val)
                qr_set.append(qr_val)
            
            # Create series with all bar sets
            series = QBarSeries()
            series.append(doctor_set)
            series.append(medicine_set)
            series.append(qr_set)
            
            new_chart.addSeries(series)
            
            # Set up axes
            axis_x = QBarCategoryAxis()
            axis_x.append(categories)
            axis_x.setLabelsAngle(-45)
            new_chart.addAxis(axis_x, Qt.AlignBottom)
            series.attachAxis(axis_x)
            
            # Y axis
            axis_y = QValueAxis()
            all_values = doctor_values + medicine_values + qr_values
            max_value = max(all_values) if all_values else 1
            axis_y.setRange(0, int(max_value * 1.1) + 1)
            axis_y.setLabelFormat("%d")
            new_chart.addAxis(axis_y, Qt.AlignLeft)
            series.attachAxis(axis_y)
            
            # Legend
            new_chart.legend().setVisible(True)
            
            # Replace chart in view
            tab.chart_view.setChart(new_chart)
            tab.chart = new_chart
            
            # Update info
            total_doctor = sum(doctor_values)
            total_medicine = sum(medicine_values)
            total_qr = sum(qr_values)
            total = total_doctor + total_medicine + total_qr
            
            avg = total / len(categories) if categories else 0
            max_val = max(all_values) if all_values else 0
            
            tab.total_label.setText(f"Tổng: {total} (👨‍⚕️{total_doctor} 💊{total_medicine} 🏥{total_qr})")
            tab.avg_label.setText(f"Trung bình: {avg:.1f}")
            tab.max_label.setText(f"Cao nhất: {int(max_val)}")
            
        except Exception as e:
            print(f"[ERROR] _update_combined_chart_tab: {e}")
            import traceback
            traceback.print_exc()
            tab.total_label.setText("Lỗi: Không thể tải dữ liệu")
            tab.avg_label.setText("---")
            tab.max_label.setText("---")
    

    def _on_chart_bar_clicked(self, tab_type, pos):
        """Xử lý click vào cột biểu đồ để drill-down"""
        try:
            tab = getattr(self, f"{tab_type}_tab")
            chart = tab.chart
            chart_view = tab.chart_view
            
            # Get the series from chart
            series_list = chart.series()
            if not series_list:
                return
            
            series = series_list[0]
            
            # Convert pixel position to chart coordinates
            point = chart_view.mapToScene(pos)
            chart_point = chart.mapFromScene(point)
            
            # Get the plot area and check if click is in plot area
            plot_area = chart.plotArea()
            if not plot_area.contains(chart_point):
                return
            
            # Get all bar sets and find which bar was clicked
            bar_sets = series.barSets()
            if not bar_sets:
                return
            
            bar_set = bar_sets[0]
            
            # Get categories and find clicked category
            axes = chart.axes(Qt.Horizontal)
            if not axes or not isinstance(axes[0], QBarCategoryAxis):
                return
            
            axis_x = axes[0]
            categories = axis_x.categories()
            
            if not categories:
                return
            
            # Try to find which bar was clicked based on position
            # Get the bar values to estimate bar width
            for idx, category in enumerate(categories):
                if idx < len(bar_set):
                    # Simple heuristic: check if x coordinate is roughly in this bar's area
                    # This is approximate, but works for most cases
                    bar_x = plot_area.left() + (idx + 0.5) * plot_area.width() / len(categories)
                    bar_width = plot_area.width() / len(categories) / 1.2  # Bar width with margin
                    
                    if abs(chart_point.x() - bar_x) < bar_width:
                        self._drill_down(tab_type, category)
                        return
        except Exception as e:
            print(f"[ERROR] _on_chart_bar_clicked: {e}")
    
    def _drill_down(self, tab_type, category):
        """Drill-down vào chi tiết của một danh mục"""
        try:
            state = self.drill_down_state[tab_type]
            current_filter = getattr(self, f"{tab_type}_tab").combo.currentData()
            actual_level = state.get("_actual_level", "month")
            
            # Prevent drilling down from hour level (lowest detail level)
            if actual_level == "hour":
                return

            # Ignore non-date labels such as the single doctor bar label.
            if actual_level == "month":
                try:
                    datetime.strptime(category, "%Y-%m")
                except ValueError:
                    return
            elif actual_level == "day":
                try:
                    datetime.strptime(category, "%Y-%m-%d")
                except ValueError:
                    return
            
            # Determine next drill-down level
            if actual_level == "month":
                # Month -> Day view for next 30 days starting from selected month
                state["level"] = "day"
                state["_actual_level"] = "day"
                state["filter_value"] = category  # Store selected month
                
                # Update combo to show "30 ngày qua" perspective
                getattr(self, f"{tab_type}_tab").combo.blockSignals(True)
                getattr(self, f"{tab_type}_tab").combo.setCurrentIndex(1)  # 30days
                getattr(self, f"{tab_type}_tab").combo.blockSignals(False)
                
                # Show back button and drill label
                getattr(self, f"{tab_type}_tab").back_btn.setVisible(True)
                getattr(self, f"{tab_type}_tab").drill_label.setText(f"🔍 Chi tiết tháng {category}")
                
            elif actual_level == "day":
                # Day -> Hour view for selected day
                state["level"] = "hour"
                state["_actual_level"] = "hour"
                state["filter_value"] = category  # Store selected day
                
                # Update combo to show "Hôm nay" perspective
                getattr(self, f"{tab_type}_tab").combo.blockSignals(True)
                getattr(self, f"{tab_type}_tab").combo.setCurrentIndex(0)  # today
                getattr(self, f"{tab_type}_tab").combo.blockSignals(False)
                
                # Show back button and drill label
                getattr(self, f"{tab_type}_tab").back_btn.setVisible(True)
                getattr(self, f"{tab_type}_tab").drill_label.setText(f"🔍 Chi tiết ngày {category}")
            
            self.refresh_all_charts()
        except Exception as e:
            print(f"[ERROR] _drill_down: {e}")
            import traceback
            traceback.print_exc()
    
    def _on_back_clicked(self, tab_type):
        """Quay lại level trước đó"""
        try:
            state = self.drill_down_state[tab_type]
            tab = getattr(self, f"{tab_type}_tab")
            actual_level = state.get("_actual_level", "month")
            
            if actual_level == "hour":
                # Hour -> Day
                state["level"] = "day"
                state["_actual_level"] = "day"
                tab.combo.blockSignals(True)
                tab.combo.setCurrentIndex(1)  # 30days
                tab.combo.blockSignals(False)
                tab.drill_label.setText(f"🔍 Chi tiết tháng {state['filter_value']}")
                
            elif actual_level == "day":
                # Day -> Month
                state["level"] = "month"
                state["_actual_level"] = "month"
                state["filter_value"] = None
                tab.combo.blockSignals(True)
                tab.combo.setCurrentIndex(2)  # month
                tab.combo.blockSignals(False)
                tab.back_btn.setVisible(False)
                tab.drill_label.setText("")
            
            self.refresh_all_charts()
        except Exception as e:
            print(f"[ERROR] _on_back_clicked: {e}")
    
    def log_doctor_detection(self, confidence=0.5, doctor_id=None):
        """Ghi log phát hiện bác sĩ - INSERT record mới với detected_at"""
        try:
            from datetime import datetime
            
            print(f"\n[LOG] ========== DOCTOR DETECTION LOG ==========")
            print(f"[LOG] Logging doctor: doctor_id={doctor_id}, confidence={confidence}")
            
            # Ensure directory exists
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            print(f"[LOG] Timestamp: {timestamp}")
            
            conn = sqlite3.connect(str(self.db_path), timeout=10)
            cursor = conn.cursor()
            print(f"[LOG] Connected to database")
            
            # Check if table exists
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='doctor_detections'")
            if not cursor.fetchone():
                print(f"[WARNING] Table 'doctor_detections' does not exist, creating...")
                cursor.execute('''
                    CREATE TABLE doctor_detections (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        doctor_id INTEGER,
                        detected_at TIMESTAMP
                    )
                ''')
                conn.commit()

            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='doctor_daily_seen_ids'")
            if not cursor.fetchone():
                print(f"[WARNING] Table 'doctor_daily_seen_ids' does not exist, creating...")
                cursor.execute('''
                    CREATE TABLE doctor_daily_seen_ids (
                        state_date TEXT NOT NULL,
                        doctor_id INTEGER NOT NULL,
                        first_detected_at TIMESTAMP,
                        PRIMARY KEY (state_date, doctor_id)
                    )
                ''')
                conn.commit()
            
            if doctor_id is not None:
                # Insert new detection record
                cursor.execute(
                    "INSERT INTO doctor_detections (doctor_id, detected_at) VALUES (?, ?)",
                    (doctor_id, timestamp)
                )
                cursor.execute(
                    """
                    INSERT OR IGNORE INTO doctor_daily_seen_ids (state_date, doctor_id, first_detected_at)
                    VALUES (?, ?, ?)
                    """,
                    (timestamp[:10], doctor_id, timestamp)
                )
                print(f"[LOG] Inserted detection record: doctor_id={doctor_id}, time={timestamp}")
            else:
                print(f"[WARNING] doctor_id is None, skipping insert")
            
            conn.commit()
            
            # Verify with GROUP BY count
            cursor.execute(
                "SELECT doctor_id, COUNT(*) as count FROM doctor_detections GROUP BY doctor_id ORDER BY doctor_id"
            )
            print(f"[LOG] Current doctor statistics (via GROUP BY):")
            for did, count in cursor.fetchall():
                print(f"[LOG]   Doctor {did}: {count} detections")
            
            conn.close()
            print(f"[LOG] Doctor detection recorded successfully!")
            print(f"[LOG] ==========================================\n")
        except Exception as e:
            import traceback
            error_msg = f"Failed to log doctor detection: {e}\n{traceback.format_exc()}"
            print(f"[ERROR] {error_msg}")
            print(f"[ERROR] ==========================================\n")
    
    def log_medicine_interaction(self, medicine_num):
        """Ghi log thêm thuốc - gọi từ cua_so_chinh.py"""
        try:
            from datetime import datetime
            
            print(f"[LOG] Attempting to log medicine interaction: {medicine_num}")
            print(f"[LOG] DB path: {self.db_path}")
            print(f"[LOG] DB exists: {self.db_path.exists()}")
            
            # Use local timezone
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            print(f"[LOG] Timestamp: {timestamp}")
            
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Kiểm tra xem bảng tồn tại
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='medicine_interactions'")
            if not cursor.fetchone():
                print(f"[WARNING] Table 'medicine_interactions' does not exist, creating...")
                cursor.execute('''
                    CREATE TABLE medicine_interactions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        medicine_num INTEGER,
                        created_at TIMESTAMP
                    )
                ''')
                conn.commit()
            
            cursor.execute(
                "INSERT INTO medicine_interactions (medicine_num, created_at) VALUES (?, ?)",
                (medicine_num, timestamp)
            )
            conn.commit()
            conn.close()
            print(f"[LOG] Medicine interaction recorded successfully: {medicine_num}")
        except Exception as e:
            import traceback
            error_msg = f"Failed to log medicine interaction: {e}\n{traceback.format_exc()}"
            print(f"[ERROR] {error_msg}")
    
    def log_qr_interaction(self, patient_id):
        """Ghi log quét QR - gọi từ cua_so_chinh.py"""
        try:
            from datetime import datetime
            
            print(f"[LOG] Attempting to log QR interaction: {patient_id}")
            print(f"[LOG] DB path: {self.db_path}")
            print(f"[LOG] DB exists: {self.db_path.exists()}")
            
            # Use local timezone
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            print(f"[LOG] Timestamp: {timestamp}")
            
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Kiểm tra xem bảng tồn tại
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='patient_qr_interactions'")
            if not cursor.fetchone():
                print(f"[WARNING] Table 'patient_qr_interactions' does not exist, creating...")
                cursor.execute('''
                    CREATE TABLE patient_qr_interactions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        patient_id TEXT,
                        scanned_at TIMESTAMP
                    )
                ''')
                conn.commit()
            
            cursor.execute(
                "INSERT INTO patient_qr_interactions (patient_id, scanned_at) VALUES (?, ?)",
                (patient_id, timestamp)
            )
            conn.commit()
            conn.close()
            print(f"[LOG] QR interaction recorded successfully: {patient_id}")
        except Exception as e:
            import traceback
            error_msg = f"Failed to log QR interaction: {e}\n{traceback.format_exc()}"
            print(f"[ERROR] {error_msg}")
    
    def on_clear_all_data(self):
        """Xóa toàn bộ dữ liệu trong database - yêu cầu xác nhận"""
        from PyQt5.QtWidgets import QMessageBox
        
        # Hiển thị xác nhận
        reply = QMessageBox.warning(
            self,
            "Xóa toàn bộ dữ liệu",
            "Bạn có chắc chắn muốn xóa toàn bộ dữ liệu thống kê?\n\nHành động này không thể hoàn tác!",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply != QMessageBox.Yes:
            return
        
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Xóa toàn bộ dữ liệu từ 3 bảng
            cursor.execute("DELETE FROM doctor_detections")
            cursor.execute("DELETE FROM doctor_daily_seen_ids")
            cursor.execute("DELETE FROM medicine_interactions")
            cursor.execute("DELETE FROM patient_qr_interactions")
            
            conn.commit()
            conn.close()
            
            print("[LOG] All data cleared successfully")
            QMessageBox.information(
                self,
                "Thành công",
                "Toàn bộ dữ liệu đã được xóa thành công!"
            )
            
            # Cập nhật biểu đồ
            self.refresh_all_charts()
            
        except Exception as e:
            error_msg = f"Xóa dữ liệu thất bại: {e}"
            print(f"[ERROR] {error_msg}")
            QMessageBox.critical(self, "Lỗi", error_msg)
    
    def closeEvent(self, event):
        """Dừng timer khi đóng cửa sổ"""
        # self.update_timer.stop()  # Auto-update disabled
        super().closeEvent(event)

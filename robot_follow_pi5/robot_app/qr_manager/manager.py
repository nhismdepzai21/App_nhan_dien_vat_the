import sqlite3
import os
import sys
import unicodedata
import re
import logging
from datetime import datetime
from pathlib import Path

# Import external qrcode library
import qrcode
import qrcode.constants

logger = logging.getLogger(__name__)

# Calculate the correct benhnhan folder path (sibling of robot_follow_pi5)
# From: robot_follow_pi5/robot_app/qr_manager/manager.py
# To:   xla/benhnhan
_this_file = Path(__file__).resolve()
_this_module_dir = _this_file.parent          # qr_manager/
_robot_app_dir = _this_module_dir.parent      # robot_app/
_project_root = _robot_app_dir.parent         # robot_follow_pi5/
_xla_root = _project_root.parent              # xla/
_DEFAULT_QR_FOLDER = str(_xla_root / "Benhnhan")
_DEFAULT_DB_PATH = str(_project_root / "data" / "hospital_qr.db")


def decode_qr_bytes(qr_raw):
    """
    Decode QR bytes handling mojibake and multiple encodings.
    
    Vietnamese QR codes may encode as:
    1. UTF-8 directly (correct)
    2. Shift-JIS misinterpretation (creates katakana mojibake like "ﾄ雪ｺｷng")
    3. Latin-1/CP1252 (creates accents but less readable)
    4. Mixed encodings
    
    Args:
        qr_raw (bytes): Raw bytes from pyzbar
        
    Returns:
        str: Properly decoded string
    """
    if isinstance(qr_raw, str):
        return qr_raw
    
    # Try UTF-8 first (most common for modern QR)
    try:
        decoded = qr_raw.decode('utf-8')
        # Quick check: Vietnamese accented chars or common Vietnamese words?
        if any(ord(c) > 127 for c in decoded) and not any(0xFF61 <= ord(c) <= 0xFF9F for c in decoded):
            # Has non-ASCII but NO katakana mojibake
            return decoded.strip()
    except UnicodeDecodeError:
        pass
    
    # CHECK for Shift-JIS MOJIBAKE (UTF-8 bytes interpreted as SJIS)
    # Pattern: half-width katakana (ﾀ-ﾟ, U+FF61-U+FF9F)
    try:
        decoded_sjis = qr_raw.decode('shift_jis')
        if any(0xFF61 <= ord(c) <= 0xFF9F for c in decoded_sjis):
            # This looks like SJIS mojibake - try to recover by re-encoding as UTF-8
            try:
                # If SJIS is actually UTF-8 bytes misinterpreted, recover by:
                # 1. Get the bytes that SJIS thinks they are
                # 2. Re-encode to UTF-8 if valid
                recovered = qr_raw.decode('utf-8')
                return recovered.strip()  # Should work since we checked UTF-8 was valid
            except:
                pass
    except:
        pass
    
    # Try Latin-1 
    try:
        decoded = qr_raw.decode('latin-1')
        return decoded.strip()
    except:
        pass
    
    # UTF-16, UTF-32, CP1252 fallbacks
    for enc in ['utf-16', 'utf-16-le', 'utf-16-be', 'utf-32', 'cp1252', 'iso-8859-1', 'big5', 'gb2312']:
        try:
            decoded = qr_raw.decode(enc)
            if decoded.strip():
                return decoded.strip()
        except:
            continue
    
    # Last resort
    return str(qr_raw).strip()


def remove_vietnamese_accents(text):
    """
    Loại bỏ dấu tiếng Việt từ text và làm sạch ký tự không an toàn cho filesystem.
    
    Ví dụ:
    - "Nguyễn Văn A" -> "NguyenVanA"
    - "Trần Thị B" -> "TranThiB"
    
    Args:
        text (str): Text cần xử lý
        
    Returns:
        str: Text đã loại bỏ dấu và ký tự đặc biệt
    """
    # Normalize UTF-8 thành NFD (decomposed form)
    nfd_text = unicodedata.normalize('NFD', text)
    
    # Loại bỏ các ký tự kết hợp (combining characters) - đây là các dấu
    clean_text = ''.join(
        char for char in nfd_text 
        if unicodedata.category(char) != 'Mn'
    )
    
    # Loại bỏ các ký tự không phải chữ, số, dấu cách, dấu gạch ngang
    clean_text = re.sub(r'[^\w\s-]', '', clean_text, flags=re.UNICODE).strip()
    
    # Loại bỏ tất cả khoảng trắng
    clean_text = re.sub(r'\s+', '', clean_text)
    
    return clean_text


class PatientManagerQR:
    """
    Quản lý bệnh nhân và mã QR.
    - Tạo cơ sở dữ liệu SQLite
    - Sinh mã QR cho mỗi bệnh nhân
    - Lưu QR vào thư mục có cấu trúc: benhnhan/{PATIENT_ID}_{safe_name}/{PATIENT_ID}.png
    - Quét mã QR từ hình ảnh camera
    """
    
    def __init__(self, db_name=None, qr_folder=None):
        """
        Khởi tạo quản lý bệnh nhân.
        
        Args:
            db_name (str): Tên/đường dẫn file cơ sở dữ liệu (mặc định: data/hospital_qr.db)
            qr_folder (str): Thư mục lưu mã QR (mặc định: ../Benhnhan)
        """
        # Use default paths if not provided
        if db_name is None:
            db_name = _DEFAULT_DB_PATH
        if qr_folder is None:
            qr_folder = _DEFAULT_QR_FOLDER
        
        self.db_name = db_name
        self.qr_folder = qr_folder
        self.detection_cooldown = {}
        
        # Tạo thư mục nếu chưa có
        Path(self.qr_folder).mkdir(parents=True, exist_ok=True)
        Path(self.db_name).parent.mkdir(parents=True, exist_ok=True)
        
        # Khởi tạo cơ sở dữ liệu
        self._initialize_database()
    
    def _initialize_database(self):
        """Tạo bảng cơ sở dữ liệu nếu chưa tồn tại và thêm cột phone nếu cần."""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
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
    
    def _generate_qr_code(self, data, file_path):
        """
        Sinh mã QR từ dữ liệu.
        
        Args:
            data (str): Dữ liệu cần mã hóa
            file_path (str): Đường dẫn lưu file PNG
        """
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        img.save(file_path)
    
    def them_benh_nhan(self, patient_id, name, disease="", phone="", prescription=""):
        try:
            if self.get_patient_by_id(patient_id):
                return {'success': False, 'message': 'Đã tồn tại'}

            folder = os.path.join(self.qr_folder, patient_id)
            Path(folder).mkdir(parents=True, exist_ok=True)

            qr_file = os.path.join(folder, f"{patient_id}.png")

            # 👉 CHỈ ID
            qr_data = patient_id

            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_H,
                box_size=10,
                border=4,
            )

            qr.add_data(qr_data)
            qr.make(fit=True)

            img = qr.make_image(fill_color="black", back_color="white")
            img.save(qr_file)

            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()

            cursor.execute('''
                INSERT OR REPLACE INTO patients 
                (patient_id, name, disease, phone, prescription, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (patient_id, name, disease, phone, prescription, datetime.now().isoformat()))

            conn.commit()
            conn.close()

            print(f"[DB] Thêm bệnh nhân {patient_id}: {name}")
            return {'success': True}

        except Exception as e:
            print(f"[DB] Lỗi thêm bệnh nhân: {e}")
            return {'success': False, 'message': str(e)}
    
    def get_patient_by_id(self, patient_id):
        """
        Lấy thông tin bệnh nhân theo mã.
        
        Args:
            patient_id (str): Mã bệnh nhân
            
        Returns:
            dict: Thông tin bệnh nhân hoặc None
        """
        try:
            conn = sqlite3.connect(self.db_name)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM patients WHERE patient_id = ?', (patient_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return dict(row)
            return None
            
        except Exception as e:
            print(f"Lỗi khi lấy bệnh nhân: {e}")
            return None
    
    def get_all_patients(self):
        """
        Lấy danh sách tất cả bệnh nhân.
        
        Returns:
            list: Danh sách bệnh nhân
        """
        try:
            conn = sqlite3.connect(self.db_name)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM patients ORDER BY created_at DESC')
            rows = cursor.fetchall()
            conn.close()
            
            return [dict(row) for row in rows]
            
        except Exception as e:
            print(f"Lỗi khi lấy danh sách bệnh nhân: {e}")
            return []
    
    def delete_patient(self, patient_id):
        """
        Xóa bệnh nhân khỏi cơ sở dữ liệu và thư mục.
        
        Args:
            patient_id (str): Mã bệnh nhân
            
        Returns:
            bool: True nếu xóa thành công
        """
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            # Lấy thông tin bệnh nhân trước khi xóa
            patient = self.get_patient_by_id(patient_id)
            
            # Xóa khỏi cơ sở dữ liệu
            cursor.execute('DELETE FROM patients WHERE patient_id = ?', (patient_id,))
            conn.commit()
            conn.close()
            
            # Xóa thư mục bệnh nhân nếu có
            if patient and 'qr_path' in patient:
                patient_dir = os.path.dirname(patient['qr_path'])
                if os.path.exists(patient_dir):
                    import shutil
                    shutil.rmtree(patient_dir)
            
            return True
            
        except Exception as e:
            print(f"Lỗi khi xóa bệnh nhân: {e}")
            return False
    
    def scan_qr_from_frame(self, frame):
        try:
            from pyzbar import pyzbar

            decoded = pyzbar.decode(frame)

            if decoded:
                # Decode QR data
                qr_raw = decoded[0].data
                qr_data = decode_qr_bytes(qr_raw)
                
                print(f"[QR SCAN] QR data: {qr_data}")

                # 👉 QR = ID bệnh nhân
                patient = self.get_patient_by_id(qr_data)

                if patient:
                    print(f"[QR SCAN] Tìm thấy bệnh nhân: {patient.get('name')}")
                    return {
                        'found': True, 
                        'patient_data': {
                            'patient_id': patient.get('patient_id'),
                            'name': patient.get('name'),
                            'disease': patient.get('disease', ''),
                            'phone': patient.get('phone', ''),
                            'prescription': patient.get('prescription', '')
                        }
                    }
                else:
                    print(f"[QR SCAN] Không tìm thấy bệnh nhân có ID: {qr_data}")

            return {'found': False}

        except Exception as e:
            print(f"[QR SCAN] Lỗi scan: {e}")
            return {'found': False}
    
    
    def _parse_qr_data(self, qr_string):
        """
        Parse structured QR data.
        
        Formats supported:
        1. Pipe-separated: ID:BN001|NAME:Nguyễn Văn A|DISEASE:Cảm|PHONE:0901234567|PRESCRIPTION:Paracetamol
        2. Space-separated: ID:BN001 NAME:Nguyễn Văn A DISEASE:Cảm PHONE:0901234567 PRESCRIPTION:Paracetamol
        
        Args:
            qr_string (str): Chuỗi dữ liệu từ QR
            
        Returns:
            dict: Dữ liệu đã parse hoặc None
        """
        try:
            data = {}
            
            # Detect separator (| or space)
            # Handle both pipe and space separated formats
            if '|' in qr_string:
                # Pipe-separated format
                parts = qr_string.split('|')
            else:
                # Space-separated format or regex split
                # Use regex to split on key patterns (ID:, NAME:, DISEASE:, etc)
                import re
                parts = re.split(r'\s+(?=\w+:)', qr_string)
            
            for part in parts:
                if ':' in part:
                    key, value = part.split(':', 1)
                    key = key.strip().lower()
                    value = value.strip()
                    
                    if key in ['id', 'patient_id', 'pid']:
                        data['patient_id'] = value
                    elif key in ['name', 'patient_name', 'pname']:
                        data['name'] = value
                    elif key in ['disease', 'illness', 'symptom']:
                        data['disease'] = value
                    elif key in ['phone', 'tel', 'mobile']:
                        data['phone'] = value
                    elif key in ['prescription', 'medicine', 'med', 'medication', 'drug', 'drugs']:
                        data['prescription'] = value
            
            return data if 'patient_id' in data else None
            
        except Exception as e:
            logger.warning(f"Lỗi parse QR data: {e}")
            return None
    
    def _parse_qr_data_advanced(self, qr_string):
        """
        Parse QR data nâng cao - support nhiều format.
        
        Formats supported:
        1. ID:BN001|NAME:Nguyễn Văn A|DISEASE:...|PHONE:...|PRESCRIPTION:...  (pipe-separated)
        2. ID:BN001 NAME:Nguyễn Văn A DISEASE:... PHONE:... PRESCRIPTION:...  (space-separated)
        3. BN001  (just patient ID)
        4. Nguyễn Văn A  (name - search in DB)
        5. URL with patient_id parameter
        
        Args:
            qr_string (str): Chuỗi dữ liệu từ QR
            
        Returns:
            dict: Dữ liệu bệnh nhân hoặc None
        """
        try:
            if not qr_string:
                return None
            
            qr_string = qr_string.strip()
            data = {}
            
            # Format 1 & 2: Structured (ID:...|NAME:... OR ID:... NAME:...)
            # Try to parse as structured format first
            if ':' in qr_string:
                data = self._parse_qr_data(qr_string)
                if data and data.get('patient_id'):
                    # Successfully parsed structured format
                    return data
            
            # Format 3-5: Unstructured - try to identify
            # Check if it's a URL
            if qr_string.startswith('http'):
                # Extract patient_id from URL if possible
                if 'patient_id=' in qr_string or 'id=' in qr_string:
                    try:
                        from urllib.parse import urlparse, parse_qs
                        parsed = urlparse(qr_string)
                        params = parse_qs(parsed.query)
                        patient_id = params.get('patient_id', params.get('id', [None]))[0]
                        if patient_id:
                            data['patient_id'] = patient_id
                    except:
                        pass
            
            # Check if looks like patient ID (alphanumeric, short)
            if not data.get('patient_id'):
                if len(qr_string) <= 10 and qr_string.replace('_', '').replace('-', '').isalnum():
                    data['patient_id'] = qr_string
                    logger.info(f"Detected as patient ID: {qr_string}")
                else:
                    # Treat as name or text
                    data['patient_id'] = qr_string  # Use QR text as identifier
                    data['name'] = qr_string
                    logger.info(f"Detected as text/name: {qr_string}")
            
            # Default prescription nếu chưa có
            if 'prescription' not in data:
                data['prescription'] = '(Không có thông tin)'
            
            # Default name nếu chưa có
            if 'name' not in data:
                data['name'] = qr_string
            
            return data if data.get('patient_id') else None
            
        except Exception as e:
            logger.warning(f"Lỗi parse advanced QR data: {e}")
            return None

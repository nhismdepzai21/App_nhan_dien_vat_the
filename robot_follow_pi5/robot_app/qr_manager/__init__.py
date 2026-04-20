"""
Gói QR Code Management - Quản lý mã QR cho bệnh nhân.

Module này cung cấp các công cụ để:
- Sinh mã QR cho bệnh nhân
- Lưu trữ bệnh nhân trong cơ sở dữ liệu SQLite
- Quét QR từ camera
- CLI interative cho quản lý bệnh nhân
"""

from .manager import PatientManagerQR, remove_vietnamese_accents
from .cli import run_qr_management_cli

__all__ = [
    'PatientManagerQR',
    'remove_vietnamese_accents',
    'run_qr_management_cli'
]

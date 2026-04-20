"""
CLI (Command Line Interface) cho quản lý bệnh nhân QR code.
Cung cấp menu interative để thêm, xem, xóa bệnh nhân.
"""

from .manager import PatientManagerQR
from tabulate import tabulate


def run_qr_management_cli():
    """
    Chạy CLI quản lý QR code.
    Menu interative cho người dùng chọn thao tác.
    """
    manager = PatientManagerQR()
    
    print("\n" + "="*60)
    print("       HỆ THỐNG QUẢN LÝ MÃ QR BỆNH NHÂN")
    print("="*60 + "\n")
    
    while True:
        print("\n--- MENU CHÍNH ---")
        print("1. Thêm bệnh nhân mới")
        print("2. Xem tất cả bệnh nhân")
        print("3. Xem thông tin bệnh nhân")
        print("4. Xóa bệnh nhân")
        print("5. Thoát")
        
        choice = input("\nChọn tùy chọn (1-5): ").strip()
        
        if choice == '1':
            add_patient_cli(manager)
        elif choice == '2':
            view_patients_cli(manager)
        elif choice == '3':
            view_patient_info_cli(manager)
        elif choice == '4':
            delete_patient_cli(manager)
        elif choice == '5':
            print("\nTạm biệt!")
            break
        else:
            print("❌ Tùy chọn không hợp lệ. Vui lòng thử lại.")


def add_patient_cli(manager):
    """
    Thêm bệnh nhân mới từ giao diện CLI.
    
    Args:
        manager (PatientManagerQR): Instance quản lý bệnh nhân
    """
    print("\n--- THÊM BỆNH NHÂN MỚI ---")
    
    patient_id = input("Nhập mã bệnh nhân (VD: BN001): ").strip()
    if not patient_id:
        print("❌ Mã bệnh nhân không được để trống!")
        return
    
    name = input("Nhập họ tên bệnh nhân (VD: Nguyễn Văn A): ").strip()
    if not name:
        print("❌ Họ tên không được để trống!")
        return
    
    medication = input("Nhập thông tin thuốc (VD: Paracetamol 500mg): ").strip()
    if not medication:
        print("❌ Thông tin thuốc không được để trống!")
        return
    
    phone = input("Nhập số điện thoại (tùy chọn): ").strip()
    
    # Kiểm tra xem bệnh nhân đã tồn tại chưa
    existing = manager.get_patient_by_id(patient_id)
    if existing:
        print(f"❌ Mã bệnh nhân {patient_id} đã tồn tại!")
        return
    
    # Thêm bệnh nhân
    result = manager.them_benh_nhan(patient_id, name, medication, phone)
    
    if result['success']:
        print(f"\n✅ Thêm bệnh nhân thành công!")
        print(f"   Mã: {result['patient_id']}")
        print(f"   Tên: {result.get('name', '')}")
        print(f"   SDT: {result.get('phone', '')}")
        print(f"   Thuốc: {result.get('medication', '')}")
        print(f"   QR: {result['qr_path']}")
    else:
        print(f"❌ {result['message']}")


def view_patients_cli(manager):
    """
    Xem tất cả bệnh nhân dưới dạng bảng.
    
    Args:
        manager (PatientManagerQR): Instance quản lý bệnh nhân
    """
    print("\n--- DANH SÁCH TẤT CẢ BỆNH NHÂN ---")
    
    patients = manager.get_all_patients()
    
    if not patients:
        print("📋 Chưa có bệnh nhân nào.")
        return
    
    # Chuẩn bị dữ liệu cho bảng
    table_data = []
    for patient in patients:
        table_data.append([
            patient['patient_id'],
            patient['name'],
            patient.get('phone', ''),
            patient['medication'],
            patient['created_at']
        ])
    
    # In bảng
    print("\n" + tabulate(
        table_data,
        headers=['Mã BN', 'Tên', 'SDT', 'Thuốc', 'Ngày tạo'],
        tablefmt='grid'
    ))
    print(f"\n📊 Tổng cộng: {len(patients)} bệnh nhân")


def view_patient_info_cli(manager):
    """
    Xem thông tin chi tiết một bệnh nhân.
    
    Args:
        manager (PatientManagerQR): Instance quản lý bệnh nhân
    """
    print("\n--- XEM THÔNG TIN BỆNH NHÂN ---")
    
    patient_id = input("Nhập mã bệnh nhân: ").strip()
    
    if not patient_id:
        print("❌ Mã bệnh nhân không được để trống!")
        return
    
    patient = manager.get_patient_by_id(patient_id)
    
    if patient:
        print(f"\n✅ Thông tin bệnh nhân:")
        print(f"   Mã: {patient['patient_id']}")
        print(f"   Tên: {patient['name']}")
        print(f"   SDT: {patient.get('phone', '')}")
        print(f"   Thuốc: {patient['medication']}")
        print(f"   Ngày tạo: {patient['created_at']}")
        print(f"   Đường dẫn QR: {patient['qr_path']}")
    else:
        print(f"❌ Không tìm thấy bệnh nhân với mã {patient_id}")


def delete_patient_cli(manager):
    """
    Xóa một bệnh nhân.
    
    Args:
        manager (PatientManagerQR): Instance quản lý bệnh nhân
    """
    print("\n--- XÓA BỆNH NHÂN ---")
    
    patient_id = input("Nhập mã bệnh nhân cần xóa: ").strip()
    
    if not patient_id:
        print("❌ Mã bệnh nhân không được để trống!")
        return
    
    # Kiểm tra xem bệnh nhân có tồn tại không
    patient = manager.get_patient_by_id(patient_id)
    if not patient:
        print(f"❌ Không tìm thấy bệnh nhân {patient_id}")
        return
    
    # Xác nhận xóa
    print(f"\n⚠️  Bạn sắp xóa bệnh nhân:")
    print(f"   Mã: {patient['patient_id']}")
    print(f"   Tên: {patient['name']}")
    
    confirm = input("\nBạn có chắc chắn muốn xóa? (Y/N): ").strip().upper()
    
    if confirm == 'Y':
        if manager.delete_patient(patient_id):
            print(f"✅ Xóa bệnh nhân {patient_id} thành công!")
        else:
            print("❌ Lỗi khi xóa bệnh nhân!")
    else:
        print("❌ Hủy bỏ thao tác xóa.")

import sys
import os
import argparse
import logging
from pathlib import Path

_project_root = Path(__file__).parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

os.chdir(_project_root)

_early_import_errors = []
try:
    import onnxruntime as _ort  # noqa: F401
except Exception as e:
    _early_import_errors.append(("onnxruntime", repr(e)))

try:
    import torch as _torch  # noqa: F401
except Exception as e:
    _early_import_errors.append(("torch", repr(e)))

if _early_import_errors:
    try:
        for name, err in _early_import_errors:
            logging.getLogger(__name__).warning("Early import of %s failed: %s", name, err)
    except Exception:
        for name, err in _early_import_errors:
            print(f"Early import of {name} failed: {err}")

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QPalette, QColor
from PyQt5.QtCore import Qt

from robot_app.giao_dien.cua_so_chinh import RobotControlWindow


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )


def kiem_tra_model(model_path: str):
    """Kiểm tra file model có tồn tại và đúng định dạng .pt hoặc .onnx"""
    if not model_path:
        raise ValueError("Chưa cung cấp đường dẫn model.")

    path = Path(model_path)

    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy model: {model_path}")

    if path.suffix.lower() not in [".pt", ".onnx"]:
        raise ValueError("Chỉ hỗ trợ model .pt hoặc .onnx")

    return str(path)


def main():
    setup_logging()
    logger = logging.getLogger(__name__)

    parser = argparse.ArgumentParser(
        description="Giao diện điều khiển Robot Y tế"
    )

    parser.add_argument(
        "--camera",
        type=int,
        default=0,
        help="ID camera, mặc định = 0"
    )

    parser.add_argument(
        "--model",
        type=str,
        default="robot_app/models/pro.onnx",
        help="Đường dẫn model mặc định khi khởi động"
    )

    parser.add_argument(
        "--pi5-optimize",
        action="store_true",
        help="Bật tối ưu cho Raspberry Pi 5"
    )

    parser.add_argument(
        "--resolution",
        type=str,
        default="640x480",
        help="Độ phân giải camera dạng WxH, ví dụ 640x480"
    )

    parser.add_argument(
        "--fps",
        type=int,
        default=15,
        help="FPS mục tiêu, mặc định = 15"
    )

    parser.add_argument(
        "--frame-skip",
        type=int,
        default=3,
        help="Process every Nth frame (frame-skip=3 means process 1/3 frames). Higher = faster but less frequent detection. Mặc định = 3"
    )

    parser.add_argument(
        "--inference-resolution",
        type=int,
        default=640,
        choices=[320, 416, 512, 640],
        help="Model input resolution (smaller = faster but less accurate). Options: 320, 416, 512, 640. Mặc định = 640"
    )

    parser.add_argument(
        "--display-resolution",
        type=str,
        default="",
        help="Display frame resolution WxH (e.g. 960x720). Leave empty to use full camera resolution. Smaller = faster rendering"
    )

    args = parser.parse_args()

    # Parse display resolution if provided
    display_res = None
    if args.display_resolution:
        try:
            w, h = map(int, args.display_resolution.split('x'))
            display_res = (w, h)
            logger.info(f"Display resolution set to: {display_res}")
        except:
            logger.warning(f"Invalid display resolution format: {args.display_resolution}, using full resolution")

    try:
        model_path = kiem_tra_model(args.model)
        logger.info(f"Đã nhận model: {model_path}")
    except Exception as e:
        logger.error(f"Lỗi model: {e}")
        sys.exit(1)

    app = QApplication(sys.argv)

    if args.pi5_optimize:
        app.setAttribute(Qt.AA_EnableHighDpiScaling, False)
        logger.info("Pi 5 optimizations enabled")

    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(53, 53, 53))
    palette.setColor(QPalette.WindowText, QColor(255, 255, 255))
    app.setPalette(palette)

    window = RobotControlWindow(
        camera_id=args.camera,
        model_path=model_path,
        frame_skip=args.frame_skip,
        optimize_for_pi5=args.pi5_optimize,
        inference_resolution=args.inference_resolution,
        display_resolution=display_res
    )
    window.showFullScreen()

    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
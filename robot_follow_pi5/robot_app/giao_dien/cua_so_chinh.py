import sys
from pathlib import Path
import logging
import json
import sqlite3
import subprocess
from threading import Thread, Event
from collections import Counter
import time
from datetime import datetime

import cv2
import numpy as np

from PyQt5.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QSizePolicy,
    QFileDialog,
    QPushButton,
    QMessageBox,
)
from robot_app.servo_control import rotate_servo, reset_servo_state
from PyQt5.QtGui import QImage, QPixmap, QFont, QIcon
from PyQt5.QtCore import Qt, pyqtSignal, QObject

_current_dir = Path(__file__).parent
_project_root = _current_dir.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from robot_app.giao_dien.thanh_phan import (
    CameraDisplay,
    ControlPanel,
    ComponentsPanel,
    PatientInfoPanel,
)
from robot_app.giao_dien.ql_benhnhan import PatientManagementWindow
from robot_app.giao_dien.ql_thuoc import MedicineSelectionDialog
from robot_app.giao_dien.thong_ke import StatisticsWindow

logger = logging.getLogger(__name__)

CLASS_NAMES = [
    "Bac si",
    "Benh nhan",
    "Cai can",
    "Cang cuu thuong",
    "Dung dich sat khuan tay",
    "Giuong benh",
    "Khong deo khau trang",
    "May chup CT",
    "May chup X-Quang",
    "May do huyet ap",
    "May khu rung tim",
    "May loc mau",
    "Ong nghe",
    "Xe lan",
]

CLASS_COLORS = {
    0: (0, 255, 0),
    1: (0, 165, 255),
    2: (255, 0, 0),
    3: (255, 255, 0),
    4: (255, 0, 255),
    5: (0, 255, 255),
    6: (128, 255, 0),
    7: (255, 128, 0),
    8: (128, 0, 255),
    9: (0, 128, 255),
    10: (255, 0, 128),
    11: (128, 128, 255),
    12: (128, 255, 128),
    13: (255, 128, 128),
}


def draw_box_with_label(frame, x1, y1, x2, y2, label, color):
    h, w = frame.shape[:2]

    box_thickness = max(2, int(min(w, h) * 0.0025))
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, box_thickness)

    bw = max(1, x2 - x1)
    bh = max(1, y2 - y1)

    font = cv2.FONT_HERSHEY_SIMPLEX
    padding_x = 6
    padding_y = 4

    font_scale = 0.4
    max_iterations = 20
    iteration = 0

    while iteration < max_iterations:
        (tw, th), baseline = cv2.getTextSize(label, font, font_scale, 1)
        text_width = tw + padding_x * 2
        text_height = th + baseline + padding_y * 2

        if text_width <= bw * 0.95 and text_height <= bh * 0.95:
            break
        font_scale *= 0.95
        iteration += 1

    font_scale = max(0.35, font_scale)
    thickness = max(1, int(font_scale * 1.5))

    (tw, th), baseline = cv2.getTextSize(label, font, font_scale, thickness)

    label_h = th + baseline + padding_y * 2
    label_w = tw + padding_x * 2

    if y1 - label_h >= 0:
        box_top = y1 - label_h
        box_bottom = y1
    else:
        box_top = min(y1 + 2, y2 - label_h - 2)
        box_bottom = box_top + label_h

    box_left = max(0, min(x1, w - label_w))
    box_right = min(w, box_left + label_w)
    box_top = max(0, min(box_top, h - label_h))
    box_bottom = min(h, box_top + label_h)

    text_x = box_left + padding_x
    text_y = box_bottom - baseline - padding_y

    cv2.rectangle(
        frame,
        (box_left, box_top),
        (box_right, box_bottom),
        (255, 255, 255),
        -1
    )

    cv2.rectangle(
        frame,
        (box_left, box_top),
        (box_right, box_bottom),
        color,
        2
    )

    cv2.putText(
        frame,
        label,
        (text_x, text_y),
        font,
        font_scale,
        (0, 0, 0),
        thickness,
        cv2.LINE_AA
    )


class DetectionStabilizer:
    """
    Ổn định box theo thời gian:
    - ghép detection giữa các frame
    - giữ box vài frame khi detector hụt ngắn hạn
    - làm mượt tọa độ để giảm rung
    """

    def __init__(
        self,
        max_missing_frames=6,
        distance_threshold=90,
        ema_alpha=0.65
    ):
        self.max_missing_frames = max_missing_frames
        self.distance_threshold = distance_threshold
        self.ema_alpha = ema_alpha
        self.tracks = {}
        self.next_track_id = 0

    @staticmethod
    def _bbox_center(bbox):
        x1, y1, x2, y2 = bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    @staticmethod
    def _bbox_area(bbox):
        x1, y1, x2, y2 = bbox
        return max(0, x2 - x1) * max(0, y2 - y1)

    @staticmethod
    def _distance(b1, b2):
        c1 = DetectionStabilizer._bbox_center(b1)
        c2 = DetectionStabilizer._bbox_center(b2)
        return ((c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2) ** 0.5

    def _smooth_bbox(self, old_bbox, new_bbox):
        ox1, oy1, ox2, oy2 = old_bbox
        nx1, ny1, nx2, ny2 = new_bbox
        a = self.ema_alpha
        return (
            int(a * nx1 + (1 - a) * ox1),
            int(a * ny1 + (1 - a) * oy1),
            int(a * nx2 + (1 - a) * ox2),
            int(a * ny2 + (1 - a) * oy2),
        )

    def update(self, detections):
        for track in self.tracks.values():
            track["updated"] = False

        matched_tracks = set()
        matched_detections = set()

        detection_order = sorted(
            range(len(detections)),
            key=lambda i: self._bbox_area(detections[i]["bbox"]),
            reverse=True
        )

        for det_idx in detection_order:
            det = detections[det_idx]
            best_track_id = None
            best_distance = float("inf")

            for track_id, track in self.tracks.items():
                if track_id in matched_tracks:
                    continue
                if track["class"] != det["class"]:
                    continue

                dist = self._distance(track["bbox"], det["bbox"])
                if dist < best_distance and dist <= self.distance_threshold:
                    best_distance = dist
                    best_track_id = track_id

            if best_track_id is not None:
                track = self.tracks[best_track_id]
                smoothed_bbox = self._smooth_bbox(track["bbox"], det["bbox"])

                track["bbox"] = smoothed_bbox
                track["confidence"] = max(track["confidence"] * 0.6, det["confidence"])
                track["label"] = det["label"]
                track["class"] = det["class"]
                track["missing"] = 0
                track["updated"] = True

                matched_tracks.add(best_track_id)
                matched_detections.add(det_idx)

        for det_idx, det in enumerate(detections):
            if det_idx in matched_detections:
                continue

            self.tracks[self.next_track_id] = {
                "bbox": det["bbox"],
                "confidence": det["confidence"],
                "class": det["class"],
                "label": det["label"],
                "missing": 0,
                "updated": True,
            }
            self.next_track_id += 1

        tracks_to_delete = []
        for track_id, track in self.tracks.items():
            if not track["updated"]:
                track["missing"] += 1

            if track["missing"] > self.max_missing_frames:
                tracks_to_delete.append(track_id)

        for track_id in tracks_to_delete:
            del self.tracks[track_id]

        stable_detections = []
        for track_id, track in self.tracks.items():
            stable_detections.append({
                "track_id": track_id,
                "bbox": track["bbox"],
                "confidence": track["confidence"],
                "class": track["class"],
                "label": track["label"],
                "missing": track["missing"],
            })

        return stable_detections


class ONNXDetector:
    def __init__(
        self,
        model_path: str,
        conf_threshold: float = 0.50,
        iou_threshold: float = 0.40,
        img_size: int = 640,
        min_box_area: int = 1500,
        optimize_for_pi5: bool = False
    ):
        import onnxruntime as ort

        # Select best execution providers for Pi 5
        providers = ["CPUExecutionProvider"]
        
        if optimize_for_pi5:
            # Prioritize providers that work well on ARM/Pi 5
            providers = []
            available_providers = ort.get_available_providers()
            
            # Prefer CoreML on Apple Silicon or NNPACK for ARM
            if "CoreMLExecutionProvider" in available_providers:
                providers.append("CoreMLExecutionProvider")
            if "NNPACKExecutionProvider" in available_providers:
                providers.append("NNPACKExecutionProvider")
            
            providers.append("CPUExecutionProvider")
            
            logger.info(f"Available providers for Pi 5: {available_providers}")
            logger.info(f"Selected providers: {providers}")
        
        # Session options for optimization
        sess_options = ort.SessionOptions()
        sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess_options.intra_op_num_threads = 2  # Limited threads on Pi 5
        sess_options.inter_op_num_threads = 1
        sess_options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        
        self.session = ort.InferenceSession(
            model_path,
            sess_options=sess_options,
            providers=providers
        )
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        self.img_size = img_size
        self.min_box_area = min_box_area

        self.class_conf_thresholds = {
            0: 0.45,
            1: 0.05,
        }

        logger.info(f"Đã tạo ONNX session với model: {model_path}")
        logger.info(f"Input name: {self.input_name}")
        logger.info(f"Output name: {self.output_name}")
        logger.info(f"Input shape: {self.session.get_inputs()[0].shape}")
        logger.info(f"Optimization level: ORT_ENABLE_ALL")
        logger.info(f"Execution mode: Sequential")

    def preprocess(self, frame):
        h, w = frame.shape[:2]
        scale = min(self.img_size / w, self.img_size / h)
        nw, nh = int(w * scale), int(h * scale)

        # Use faster cv2.INTER_LINEAR for speed on Pi 5
        resized = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
        canvas = np.full((self.img_size, self.img_size, 3), 114, dtype=np.uint8)

        top = (self.img_size - nh) // 2
        left = (self.img_size - nw) // 2
        canvas[top:top + nh, left:left + nw] = resized

        # More efficient color conversion
        img = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
        img = img.astype(np.float32) * (1.0 / 255.0)  # Faster than division
        img = np.transpose(img, (2, 0, 1))
        img = np.expand_dims(img, axis=0)

        return img, scale, left, top

    def nms(self, boxes, scores):
        if not boxes:
            return []

        indices = cv2.dnn.NMSBoxes(
            bboxes=boxes,
            scores=scores,
            score_threshold=0.05,
            nms_threshold=self.iou_threshold
        )

        if len(indices) == 0:
            return []

        return indices.flatten().tolist()

    def postprocess(self, pred, frame, scale, pad_x, pad_y):
        h, w = frame.shape[:2]
        boxes = []
        scores = []
        class_ids = []

        for det in pred:
            if len(det) < 6:
                continue

            x1, y1, x2, y2, conf, cls_id = det[:6]

            if conf > 1:
                continue

            cls_id = int(cls_id)
            if cls_id < 0 or cls_id >= len(CLASS_NAMES):
                continue

            class_threshold = self.class_conf_thresholds.get(cls_id, self.conf_threshold)
            if conf < class_threshold:
                continue

            x1 = (x1 - pad_x) / scale
            y1 = (y1 - pad_y) / scale
            x2 = (x2 - pad_x) / scale
            y2 = (y2 - pad_y) / scale

            x1 = max(0, min(int(x1), w - 1))
            y1 = max(0, min(int(y1), h - 1))
            x2 = max(0, min(int(x2), w - 1))
            y2 = max(0, min(int(y2), h - 1))

            bw = x2 - x1
            bh = y2 - y1
            area = bw * bh

            if bw <= 0 or bh <= 0:
                continue
            if area < self.min_box_area:
                continue

            boxes.append([x1, y1, bw, bh])
            scores.append(float(conf))
            class_ids.append(cls_id)

        keep = self.nms(boxes, scores)

        results = []
        for i in keep:
            x, y, bw, bh = boxes[i]

            class Box:
                def __init__(self, x1v, y1v, x2v, y2v, confv, clsv):
                    self.xyxy = [np.array([x1v, y1v, x2v, y2v], dtype=np.float32)]
                    self.conf = [np.array(confv, dtype=np.float32)]
                    self.cls = [np.array(clsv, dtype=np.float32)]

            results.append(Box(x, y, x + bw, y + bh, scores[i], class_ids[i]))

        return results

    def __call__(self, frame, verbose=False):
        input_tensor, scale, pad_x, pad_y = self.preprocess(frame)
        outputs = self.session.run([self.output_name], {self.input_name: input_tensor})
        pred = outputs[0]

        if len(pred.shape) == 3:
            pred = pred[0]

        boxes = self.postprocess(pred, frame, scale, pad_x, pad_y)

        class Results:
            def __init__(self, boxes):
                self.boxes = boxes

        return [Results(boxes)]


class DoctorTracker:
    """Theo dõi bác sĩ và gán ID - nếu cùng người trong vài frame liên tiếp thì giữ ID"""
    
    def __init__(self, distance_threshold=100, max_missing_frames=15, db_path=None):
        """
        Args:
            distance_threshold: Khoảng cách tối đa giữa 2 frame để coi là cùng người (pixel)
            max_missing_frames: Số frame tối đa mà bác sĩ không được phát hiện mà vẫn giữ ID
                                Nếu vượt quá giá trị này → xóa khỏi tracking (mặc định 15 frame)
        """
        self.distance_threshold = distance_threshold
        self.max_missing_frames = max_missing_frames
        self.db_path = Path(db_path) if db_path else (_project_root / "data" / "thongke.db")
        self.state_path = self.db_path.with_name("doctor_tracker_state.json")
        
        # Danh sách bác sĩ đang theo dõi: {doctor_id: {"bbox": (x1,y1,x2,y2), "missing_frames": 0, "confidence": 0.5}}
        self.tracked_doctors = {}
        self.current_day = self._today_string()
        self.next_doctor_id = self._load_next_doctor_id_for_day(self.current_day)
        self._restore_runtime_state()

    @staticmethod
    def _today_string():
        return datetime.now().strftime("%Y-%m-%d")

    def _load_next_doctor_id_for_day(self, day_string):
        try:
            if not self.db_path.exists():
                return 1

            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='doctor_detections'")
            if not cursor.fetchone():
                conn.close()
                return 1

            cursor.execute(
                """
                SELECT COALESCE(MAX(doctor_id), 0)
                FROM doctor_detections
                WHERE DATE(detected_at) = ?
                """,
                (day_string,),
            )
            max_doctor_id = cursor.fetchone()[0] or 0
            conn.close()
            next_doctor_id = int(max_doctor_id) + 1
            logger.info(
                f"[DOCTOR TRACKER] Restored next_doctor_id={next_doctor_id} "
                f"from {self.db_path} for day {day_string}"
            )
            return next_doctor_id
        except Exception as e:
            logger.warning(f"[DOCTOR TRACKER] Failed to restore doctor ID state: {e}")
            return 1

    def reset_if_new_day(self):
        today = self._today_string()
        if today == self.current_day:
            return False

        previous_day = self.current_day
        self.current_day = today
        self.tracked_doctors.clear()
        self.next_doctor_id = self._load_next_doctor_id_for_day(today)
        self.save_runtime_state()
        logger.info(
            f"[DOCTOR TRACKER] Daily reset applied: {previous_day} -> {today}, "
            f"next_doctor_id={self.next_doctor_id}"
        )
        return True

    def _restore_runtime_state(self):
        try:
            if not self.state_path.exists():
                return

            state = json.loads(self.state_path.read_text(encoding="utf-8"))
            if state.get("day") != self.current_day:
                return

            restored_tracks = {}
            for doctor_id_str, info in state.get("tracked_doctors", {}).items():
                bbox = info.get("bbox")
                if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
                    continue

                doctor_id = int(doctor_id_str)
                restored_tracks[doctor_id] = {
                    "bbox": tuple(int(value) for value in bbox),
                    "missing_frames": int(info.get("missing_frames", 0)),
                    "confidence": float(info.get("confidence", 0.5)),
                }

            self.tracked_doctors = restored_tracks
            self.next_doctor_id = max(self.next_doctor_id, int(state.get("next_doctor_id", self.next_doctor_id)))
            logger.info(
                f"[DOCTOR TRACKER] Restored {len(self.tracked_doctors)} active doctor IDs "
                f"from {self.state_path}"
            )
        except Exception as e:
            logger.warning(f"[DOCTOR TRACKER] Failed to restore runtime state: {e}")

    def save_runtime_state(self):
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "day": self.current_day,
                "next_doctor_id": self.next_doctor_id,
                "tracked_doctors": {
                    str(doctor_id): {
                        "bbox": list(info["bbox"]),
                        "missing_frames": info.get("missing_frames", 0),
                        "confidence": info.get("confidence", 0.5),
                    }
                    for doctor_id, info in self.tracked_doctors.items()
                },
            }
            self.state_path.write_text(
                json.dumps(payload, ensure_ascii=True, indent=2),
                encoding="utf-8",
            )
        except Exception as e:
            logger.warning(f"[DOCTOR TRACKER] Failed to save runtime state: {e}")
    
    def _get_bbox_center(self, bbox):
        """Lấy tâm của bounding box"""
        x1, y1, x2, y2 = bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)
    
    def _calculate_distance(self, bbox1, bbox2):
        """Tính khoảng cách Euclidean giữa 2 bounding box"""
        center1 = self._get_bbox_center(bbox1)
        center2 = self._get_bbox_center(bbox2)
        dist = np.sqrt((center1[0] - center2[0])**2 + (center1[1] - center2[1])**2)
        return dist
    
    def update(self, detections):
        """
        Cập nhật theo dõi với detections mới
        Args:
            detections: List of {"bbox": (x1,y1,x2,y2), "confidence": conf, "label": "Bac si"}
        Returns:
            List of tracked detections với thêm "doctor_id"
        """
        # Nếu không có phát hiện, tăng missing_frames cho tất cả
        if not detections:
            # Tăng missing frames
            for doctor_id in list(self.tracked_doctors.keys()):
                self.tracked_doctors[doctor_id]["missing_frames"] += 1
                # Xóa nếu quá lâu mà không thấy (10 frame liên tiếp)
                if self.tracked_doctors[doctor_id]["missing_frames"] > self.max_missing_frames:
                    logger.info(f"[DOCTOR TRACKER] Doctor #{doctor_id} removed (missing {self.tracked_doctors[doctor_id]['missing_frames']} frames)")
                    del self.tracked_doctors[doctor_id]
            logger.info(f"[DOCTOR TRACKER] No doctors detected - {len(self.tracked_doctors)} still being tracked")
            return []
        
        # Ghi nhận detections mới với ID
        tracked_detections = []
        matched_doctor_ids = set()
        
        for det in detections:
            bbox = det["bbox"]
            confidence = det.get("confidence", 0.5)
            
            # Tìm bác sĩ gần nhất trong danh sách đang theo dõi
            best_match_id = None
            best_distance = self.distance_threshold
            
            for doctor_id, tracked_info in self.tracked_doctors.items():
                if doctor_id in matched_doctor_ids:
                    continue  # Bác sĩ này đã được match
                
                tracked_bbox = tracked_info["bbox"]
                distance = self._calculate_distance(bbox, tracked_bbox)
                
                if distance < best_distance:
                    best_distance = distance
                    best_match_id = doctor_id
            
            # Nếu tìm được match, cập nhật info; nếu không, tạo ID mới
            if best_match_id is not None:
                doctor_id = best_match_id
                matched_doctor_ids.add(doctor_id)
                self.tracked_doctors[doctor_id]["bbox"] = bbox
                self.tracked_doctors[doctor_id]["missing_frames"] = 0
                self.tracked_doctors[doctor_id]["confidence"] = confidence
            else:
                # Tạo ID mới
                doctor_id = self.next_doctor_id
                self.next_doctor_id += 1
                self.tracked_doctors[doctor_id] = {
                    "bbox": bbox,
                    "missing_frames": 0,
                    "confidence": confidence
                }
                matched_doctor_ids.add(doctor_id)
            
            # Thêm doctor_id vào detection
            det_with_id = det.copy()
            det_with_id["doctor_id"] = doctor_id
            tracked_detections.append(det_with_id)
        
        # Tăng missing_frames cho bác sĩ không được phát hiện trong frame này
        for doctor_id in list(self.tracked_doctors.keys()):
            if doctor_id not in matched_doctor_ids:
                self.tracked_doctors[doctor_id]["missing_frames"] += 1
                # Xóa nếu quá lâu mà không thấy (10 frame liên tiếp)
                if self.tracked_doctors[doctor_id]["missing_frames"] > self.max_missing_frames:
                    logger.info(f"[DOCTOR TRACKER] Doctor #{doctor_id} removed (missing {self.tracked_doctors[doctor_id]['missing_frames']} frames)")
                    del self.tracked_doctors[doctor_id]
        
        logger.info(f"[DOCTOR TRACKER] Updated tracking - {len(tracked_detections)} doctors detected, IDs={[d['doctor_id'] for d in tracked_detections]}")
        logger.info(f"[DOCTOR TRACKER] Active tracking list: {len(self.tracked_doctors)} doctors (IDs: {list(self.tracked_doctors.keys())})")
        
        # Debug: Show tracking status
        for doctor_id, info in self.tracked_doctors.items():
            logger.debug(f"[DOCTOR TRACKER] Doctor #{doctor_id}: missing_frames={info['missing_frames']}, confidence={info['confidence']:.2f}")
        
        return tracked_detections


class CameraThread(QObject):
    frame_ready = pyqtSignal(QPixmap)
    detection_ready = pyqtSignal(list, QPixmap)
    status_update = pyqtSignal(dict)
    qr_detected = pyqtSignal(str) 

    def __init__(
        self,
        camera_id=0,
        model_path="robot_app/models/pro.onnx",
        camera_width=1920,
        camera_height=1080,
        camera_fps=30,
        frame_skip=2,
        optimize_for_pi5=False,
        inference_resolution=640,
        display_resolution=None
    ):
        super().__init__()
        self.camera_id = camera_id
        self.model_path = model_path
        self.camera_width = camera_width
        self.camera_height = camera_height
        self.camera_fps = camera_fps
        self.frame_skip = max(1, frame_skip)  # Process every Nth frame
        self.optimize_for_pi5 = optimize_for_pi5
        self.inference_resolution = inference_resolution  # Model input size: 320, 416, 512, or 640
        # Display resolution: if None, use camera resolution; else scale down
        self.display_resolution = display_resolution or (camera_width, camera_height)
        
        self.running = False
        self.stop_event = Event()
        self.frame_count = 0
        self.skipped_frames = 0

        # Detection modes
        self.enable_detection = True   # ONNX detection - bật mặc định
        self.enable_qr_scanning = False  # QR scanning - tắt mặc định
        
        # QR debounce tracking - đảm bảo quét lại cùng mã vẫn được xử lý
        self.last_qr_data = None
        self.last_qr_time = 0
        self.qr_debounce_ms = 500  # Debounce interval (ms)

        # Apply Pi 5 optimizations to camera settings
        if optimize_for_pi5:
            # Use MJPEG for better bandwidth on Pi 5
            self.cap = cv2.VideoCapture(camera_id, cv2.CAP_V4L2)
        else:
            self.cap = cv2.VideoCapture(camera_id, cv2.CAP_V4L2)
            
        if not self.cap.isOpened():
            logger.warning(f"Không mở được camera {camera_id} với CAP_V4L2, thử backend mặc định...")
            self.cap = cv2.VideoCapture(camera_id)

        if not self.cap.isOpened():
            logger.error(f"Không mở được camera {camera_id}")
            self.cap = None
        else:
            # Optimize camera for Pi 5
            self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.camera_width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.camera_height)
            self.cap.set(cv2.CAP_PROP_FPS, self.camera_fps)
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Minimal buffer to avoid lag
            self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
            
            # Additional Pi 5 optimizations
            if optimize_for_pi5:
                # Reduce frame delay
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                logger.info("Pi 5 camera optimizations applied")

            ret, test_frame = self.cap.read()
            if not ret or test_frame is None:
                logger.error("Mở được camera nhưng không đọc được khung hình đầu tiên")
                self.cap.release()
                self.cap = None

        self.detector = None
        self.model_type = "Không có"
        self.init_detector()

        self.stabilizer = DetectionStabilizer(
            max_missing_frames=10,
            distance_threshold=120,
            ema_alpha=0.7
        )
        
        # Doctor tracking - gán ID cho bác sĩ
        # Tối ưu cho FPS thấp (9fps):
        # - distance_threshold=150: Tăng từ 100 vì frame cách nhau lâu hơn
        # - max_missing_frames=15: Cho phép 15 frame không thấy trước khi xóa
        self.doctor_tracker = DoctorTracker(
            distance_threshold=150,
            max_missing_frames=15,
            db_path=_project_root / "data" / "thongke.db",
        )
        
        # Lưu doctor_ids từ frame trước để detect khi có ID mới hoặc ID thay đổi
        self.previous_doctor_ids = set()
        self.seen_doctor_ids_today = self._load_seen_doctor_ids_today()
        self.pending_doctor_ids_today = set()

        self.fps = 0
        self.process_fps = 0
        self.last_fps_time = time.time()

    def init_detector(self):
        model_path = Path(self.model_path)
        logger.info(f"Đang kiểm tra model: {model_path}")

        if not model_path.exists():
            logger.warning(f"Không tìm thấy model: {self.model_path}")
            self.detector = None
            self.model_type = "Không có"
            return

        suffix = model_path.suffix.lower()

        if suffix == ".pt":
            try:
                from ultralytics import YOLO
                self.detector = YOLO(str(model_path))
                self.model_type = model_path.name
                logger.info(f"Đã nạp model PyTorch: {model_path}")
            except Exception as e:
                logger.error(f"Lỗi khi nạp model .pt: {e}")
                self.detector = None
                self.model_type = "Lỗi .pt"

        elif suffix == ".onnx":
            try:
                self.detector = ONNXDetector(
                    str(model_path),
                    img_size=self.inference_resolution,
                    optimize_for_pi5=self.optimize_for_pi5
                )
                self.model_type = model_path.name
                logger.info(f"Đã nạp model ONNX: {model_path}")
                logger.info(f"Inference resolution: {self.inference_resolution}x{self.inference_resolution}")
                logger.info(f"Frame skip: {self.frame_skip} (process 1 frame per {self.frame_skip})")
            except (ImportError, ModuleNotFoundError) as e:
                logger.error(f"Chưa cài onnxruntime: {e}")
                self.detector = None
                self.model_type = "Thiếu onnxruntime"
            except Exception as e:
                logger.error(f"Lỗi khi nạp model .onnx: {e}", exc_info=True)
                self.detector = None
                self.model_type = "Lỗi .onnx"

        else:
            logger.error("Chỉ hỗ trợ file .pt hoặc .onnx")
            self.detector = None
            self.model_type = "Không hỗ trợ"

    def _load_seen_doctor_ids_today(self):
        today = datetime.now().strftime("%Y-%m-%d")
        db_path = _project_root / "data" / "thongke.db"
        seen_ids = set()

        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)

            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()
            self._ensure_doctor_daily_seen_table(cursor)

            cursor.execute(
                """
                SELECT DISTINCT doctor_id
                FROM doctor_daily_seen_ids
                WHERE state_date = ?
                """,
                (today,),
            )
            seen_ids = {int(row[0]) for row in cursor.fetchall() if row[0] is not None}

            if not seen_ids:
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='doctor_detections'")
                if cursor.fetchone():
                    cursor.execute(
                        """
                        SELECT DISTINCT doctor_id
                        FROM doctor_detections
                        WHERE DATE(detected_at) = ?
                        """,
                        (today,),
                    )
                    seen_ids = {int(row[0]) for row in cursor.fetchall() if row[0] is not None}
                    for doctor_id in seen_ids:
                        cursor.execute(
                            """
                            INSERT OR IGNORE INTO doctor_daily_seen_ids (state_date, doctor_id, first_detected_at)
                            VALUES (?, ?, ?)
                            """,
                            (today, doctor_id, f"{today} 00:00:00"),
                        )
                    conn.commit()

            conn.close()
            logger.info(f"[DOCTOR TRACKER] Loaded {len(seen_ids)} seen doctor IDs for {today}")
        except Exception as e:
            logger.warning(f"[DOCTOR TRACKER] Failed to load seen doctor IDs: {e}")

        return seen_ids

    def _ensure_doctor_daily_seen_table(self, cursor):
        cursor.execute(
            '''
            CREATE TABLE IF NOT EXISTS doctor_daily_seen_ids (
                state_date TEXT NOT NULL,
                doctor_id INTEGER NOT NULL,
                first_detected_at TIMESTAMP,
                PRIMARY KEY (state_date, doctor_id)
            )
            '''
        )

    def mark_doctor_id_seen_today(self, doctor_id):
        if doctor_id is None:
            return

        self.pending_doctor_ids_today.discard(doctor_id)
        self.seen_doctor_ids_today.add(doctor_id)

    def mark_doctor_id_log_failed(self, doctor_id):
        if doctor_id is None:
            return

        self.pending_doctor_ids_today.discard(doctor_id)

    def _raw_detect(self, frame):
        detections = []

        if not self.detector:
            return detections

        try:
            results = self.detector(frame, verbose=False)

            if results and len(results) > 0:
                result = results[0]
                if hasattr(result, "boxes"):
                    for box in result.boxes:
                        coords = box.xyxy[0]
                        score = box.conf[0]
                        cls_id = box.cls[0]

                        if hasattr(coords, "cpu"):
                            coords = coords.cpu().numpy()
                        if hasattr(score, "cpu"):
                            score = score.cpu().numpy()
                        if hasattr(cls_id, "cpu"):
                            cls_id = cls_id.cpu().numpy()

                        x1, y1, x2, y2 = coords.astype(int)
                        conf = float(score)
                        cls = int(cls_id)

                        if cls < 0 or cls >= len(CLASS_NAMES):
                            continue

                        # Ổn định nhận dạng cho FPS thấp (9fps)
                        # Class 0 (Bac si): Giảm threshold từ 0.50 -> 0.35 để bắt được tốt hơn
                        if cls == 0 and conf < 0.35:
                            continue
                        if cls == 1 and conf < 0.05:
                            continue
                        if cls not in [0, 1] and conf < 0.35:
                            continue

                        # Giảm size filter từ 1000 -> 600 cho FPS thấp
                        if (x2 - x1) * (y2 - y1) < 600:
                            continue

                        detections.append({
                            "bbox": (x1, y1, x2, y2),
                            "confidence": conf,
                            "class": cls,
                            "label": CLASS_NAMES[cls],
                        })

        except Exception as e:
            logger.warning(f"Lỗi nhận diện: {e}")

        return detections

    def run(self):
        if not self.cap:
            logger.error("Camera chưa khởi tạo")
            return

        self.running = True
        last_fps_time = time.time()
        fps_count = 0
        process_count = 0
        
        # Keep last detections for skipped frames
        last_detections = []
        frame_buffer = None

        while self.running and not self.stop_event.is_set():
            ret, frame = self.cap.read()
            if not ret:
                logger.warning("Không đọc được khung hình từ camera")
                continue

            # Scale down display frame if needed (separate from inference)
            display_frame = frame
            if self.display_resolution != (self.camera_width, self.camera_height):
                disp_w, disp_h = self.display_resolution
                display_frame = cv2.resize(frame, (disp_w, disp_h), interpolation=cv2.INTER_LINEAR)

            # Process detection only for selected frames
            should_process = (self.frame_count % self.frame_skip == 0)
            
            if should_process and self.detector and self.enable_detection:
                # Run inference on original frame
                raw_detections = self._raw_detect(frame)
                last_detections = self.stabilizer.update(raw_detections)
                process_count += 1
            else:
                # Keep and age last detections for skipped frames
                last_detections = self.stabilizer.update([])
            
            # Track doctors with ID assignment
            if self.doctor_tracker.reset_if_new_day():
                self.previous_doctor_ids.clear()
                self.seen_doctor_ids_today = self._load_seen_doctor_ids_today()
                self.pending_doctor_ids_today.clear()
                logger.info("[DOCTOR TRACKER] Reloaded daily doctor ID state after daily reset")

            doctor_detections = [det for det in last_detections if det.get("label") == "Bac si"]
            tracked_doctors = self.doctor_tracker.update(doctor_detections)
            
            # Merge tracked doctors back into detections
            if tracked_doctors:
                # Loại bỏ các bác sĩ cũ từ last_detections
                last_detections = [det for det in last_detections if det.get("label") != "Bac si"]
                # Thêm lại các bác sĩ đã track
                last_detections.extend(tracked_doctors)

            # QR Code scanning
            if self.enable_qr_scanning and should_process:
                try:
                    from pyzbar import pyzbar
                    qr_codes = pyzbar.decode(frame)
                    print(f"[QR SCAN] Found {len(qr_codes)} QR codes in frame")
                    for qr_code in qr_codes:
                        # Debug: show raw bytes
                        raw_bytes = qr_code.data
                        print(f"[QR RAW BYTES] {raw_bytes[:100]}")
                        print(f"[QR RAW HEX] {raw_bytes[:100].hex()}")
                        
                        # Try UTF-8 decode with error handling
                        try:
                            qr_data = raw_bytes.decode('utf-8', errors='replace')
                        except:
                            # Fallback: try latin-1 or other encodings
                            try:
                                qr_data = raw_bytes.decode('latin-1')
                            except:
                                qr_data = str(raw_bytes)
                        
                        qr_data = qr_data.strip()
                        print(f"[QR DECODED] {qr_data[:100]}")
                        
                        # QR Debounce check - cho phép quét lại cùng mã sau debounce interval
                        current_time = time.time() * 1000  # Convert to ms
                        is_same_qr = (qr_data == self.last_qr_data)
                        time_since_last = current_time - self.last_qr_time if self.last_qr_data else float('inf')
                        
                        print(f"[QR DEBOUNCE] Same QR: {is_same_qr}, Time since last: {time_since_last}ms, Threshold: {self.qr_debounce_ms}ms")
                        
                        # Emit nếu: QR khác hoặc đã qua debounce time
                        if not is_same_qr or time_since_last >= self.qr_debounce_ms:
                            print(f"[QR EMIT] Emitting signal... (same={is_same_qr}, time_passed={time_since_last}ms)")
                            self.last_qr_data = qr_data
                            self.last_qr_time = current_time
                            self.qr_detected.emit(qr_data)
                            print(f"[QR EMIT] Signal emitted successfully")
                            logger.info(f"QR Code detected: {qr_data[:50]}")
                        else:
                            print(f"[QR DEBOUNCE] Skipped duplicate QR within debounce interval")
                        
                        break  # Chỉ xử lý 1 QR code trong mỗi frame
                except ImportError as e:
                    print(f"[QR ERROR] ImportError: {e}")
                    pass
                except Exception as e:
                    print(f"[QR ERROR] Exception: {e}")
                    import traceback
                    print(traceback.format_exc())
                    logger.debug(f"QR scanning error: {e}")

            # Annotate frame with detections (always use display frame)
            annotated_frame = display_frame.copy()
            for det in last_detections:
                # Scale box coordinates to display resolution if needed
                x1, y1, x2, y2 = det["bbox"]
                
                if self.display_resolution != (self.camera_width, self.camera_height):
                    disp_w, disp_h = self.display_resolution
                    scale_x = disp_w / self.camera_width
                    scale_y = disp_h / self.camera_height
                    x1, y1, x2, y2 = int(x1 * scale_x), int(y1 * scale_y), int(x2 * scale_x), int(y2 * scale_y)
                
                cls = det["class"]
                label = det["label"]
                
                # Thêm doctor_id vào label nếu là bác sĩ
                if label == "Bac si" and det.get("doctor_id"):
                    label = f"{label} #{det['doctor_id']}"
                
                color = CLASS_COLORS.get(cls, (200, 200, 200))

                # Dim color if box is being held due to short-term miss
                if det.get("missing", 0) > 0:
                    color = tuple(int(c * 0.7) for c in color)

                draw_box_with_label(
                    annotated_frame,
                    x1, y1, x2, y2,
                    label,
                    color
                )

            # Track doctor ID changes - mark new IDs for database logging
            current_doctor_ids = set()
            for det in last_detections:
                if det.get("label") == "Bac si" and det.get("doctor_id"):
                    current_doctor_ids.add(det["doctor_id"])
                    doctor_id = det["doctor_id"]
                    # Nếu là ID chưa từng ghi trong ngày và chưa đang chờ ghi → đánh dấu để ghi database
                    if (
                        doctor_id not in self.seen_doctor_ids_today
                        and doctor_id not in self.pending_doctor_ids_today
                    ):
                        det["is_new_doctor_id"] = True
                        self.pending_doctor_ids_today.add(doctor_id)
                        logger.info(f"[DOCTOR ID CHANGE] New doctor_id pending log: #{doctor_id}")
                    else:
                        det["is_new_doctor_id"] = False
            
            # Phát hiện ID mất (doctor rời đi) - optional log
            removed_ids = self.previous_doctor_ids - current_doctor_ids
            if removed_ids:
                logger.info(f"[DOCTOR ID CHANGE] Doctor IDs removed: {removed_ids}")
            
            # Update previous IDs
            self.previous_doctor_ids = current_doctor_ids

            # Efficient Qt image conversion
            rgb_frame = cv2.cvtColor(annotated_frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_frame.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
            pixmap = QPixmap.fromImage(qt_image)

            self.frame_ready.emit(pixmap)
            self.detection_ready.emit(last_detections, pixmap)

            # FPS calculation
            self.frame_count += 1
            fps_count += 1
            current_time = time.time()
            
            if current_time - last_fps_time >= 1.0:
                self.fps = fps_count  # Display/render FPS
                self.process_fps = process_count  # Inference FPS
                fps_count = 0
                process_count = 0
                last_fps_time = current_time

                label_list = [det["label"] for det in last_detections]

                if label_list:
                    dem_nhan = Counter(label_list)
                    doi_tuong_text = ", ".join(
                        [f"{ten} ({so_luong})" if so_luong > 1 else ten for ten, so_luong in dem_nhan.items()]
                    )
                    nhat_ky = f"[{time.strftime('%H:%M:%S')}] Phát hiện {len(last_detections)} đối tượng: {doi_tuong_text}"
                else:
                    doi_tuong_text = "Không có"
                    nhat_ky = ""

                status_dict = {
                    "FPS": self.fps,
                    "Inference FPS": self.process_fps,
                    "Frame skip": f"1/{self.frame_skip}",
                    "Số đối tượng phát hiện": len(last_detections),
                    "Đối tượng cụ thể": doi_tuong_text,
                    "Camera": f"ID {self.camera_id}",
                    "Model": self.model_type,
                    "Trạng thái": "Đang chạy",
                }

                if nhat_ky:
                    status_dict["Nhật ký"] = nhat_ky

                self.status_update.emit(status_dict)

        if hasattr(self, "doctor_tracker") and self.doctor_tracker:
            self.doctor_tracker.save_runtime_state()

    def stop(self):
        self.running = False
        self.stop_event.set()
        if self.cap:
            self.cap.release()



class RobotControlWindow(QMainWindow):
    def __init__(self, *args, **kwargs):
        self.last_qr = None
        self.last_qr_time = 0
        self.camera_id = kwargs.pop("camera_id", 0)
        self.model_path = kwargs.pop("model_path", "robot_app/models/pro.onnx")
        self.camera_width = kwargs.pop("camera_width", 1280)
        self.camera_height = kwargs.pop("camera_height", 720)
        self.camera_fps = kwargs.pop("camera_fps", 30)
        self.frame_skip = kwargs.pop("frame_skip", 2)
        self.optimize_for_pi5 = kwargs.pop("optimize_for_pi5", False)
        self.inference_resolution = kwargs.pop("inference_resolution", 640)
        self.display_resolution = kwargs.pop("display_resolution", None)
        super().__init__(*args, **kwargs)

        # Set window icon from assets
        icon_path = _project_root / "assets" / "logo.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.detections = []
        self.current_frame = None
        self.stats_window = None  # Khởi tạo stats_window = None

        # Track doctor detection state
        self.has_doctor_detected = False
        
        # Track no-mask detection for audio playback
        self.last_no_mask_detection_time = 0
        self.mask_detection_cooldown = 30  # 30 seconds cooldown
        self.audio_file_path = _project_root / "audio" / "thongbao.wav"
        
        # Responsive design - detect screen size
        self.screen_diagonal = 10  # default 10 inch
        self.is_small_screen = True
        self.is_portrait = False
        self.base_font_size = 13
        self.ui_scale = 1.0  # 100% scale
        self._detect_screen_size()

        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        self.init_ui()
        self.init_camera()
        
        # Khởi tạo stats_window sớm để ghi dữ liệu phát hiện bác sĩ
        logger.info("[INIT] Starting stats_window initialization...")
        try:
            db_path = _project_root / "data" / "thongke.db"
            logger.info(f"[INIT] Creating StatisticsWindow with db_path: {db_path}")
            self.stats_window = StatisticsWindow(None, db_path)
            logger.info(f"[INIT] Statistics window created successfully!")
            logger.info(f"[INIT] stats_window = {self.stats_window}")
        except Exception as e:
            import traceback
            logger.error(f"[INIT] Failed to initialize stats_window: {e}")
            logger.error(f"[INIT] Traceback: {traceback.format_exc()}")
    
    def _detect_screen_size(self):
        """Phát hiện kích thước màn hình và điều chỉnh font sizes"""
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
        
        # Điều chỉnh font size dựa trên diagonal
        if self.screen_diagonal < 6:
            self.base_font_size = 9
        elif self.screen_diagonal < 8:
            self.base_font_size = 10
        else:
            self.base_font_size = 11
        
        logger.info(f"Screen detected: {self.screen_diagonal:.1f}\" ({geometry.width()}x{geometry.height()}px) "
                   f"- {'Small' if self.is_small_screen else 'Normal'} screen, "
                   f"Orientation: {'Portrait' if self.is_portrait else 'Landscape'}")

    def init_ui(self):
        self.setWindowTitle("Robot Hỗ Trợ Y Tế Thông Minh")
        self.setWindowIcon(QIcon("assets/logo.png"))
        
        # Set default window size to 1024x768 (4:3 aspect ratio) - optimized for Pi5
        self.setGeometry(50, 50, 1024, 768)
        
        # Responsive style sheet
        font_size = int(self.base_font_size * self.ui_scale)
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: #F4F8FB;
                color: #1F2937;
            }}
            QWidget {{
                color: #1F2937;
                font-family: Arial, Helvetica, sans-serif;
                font-size: {font_size}px;
            }}
            QLabel {{
                color: #1F2937;
                border: none;
                background: transparent;
            }}
            QTextEdit, QPlainTextEdit {{
                background-color: #FFFFFF;
                color: #1F2937;
                border: 1px solid #D6E4F0;
                border-radius: 8px;
                padding: 8px;
                font-size: {int((self.base_font_size - 1) * self.ui_scale)}px;
            }}
        """)

        panel_style = """
            QWidget {
                background-color: #FFFFFF;
                border: 1px solid #D6E4F0;
                border-radius: 10px;
            }
        """

        padding_val = int((8 if self.is_small_screen else 10) * self.ui_scale)
        header_style = f"""
            background-color: #EAF3FF;
            color: #2F80ED;
            padding: {padding_val}px {padding_val}px;
            border-bottom: 1px solid #D6E4F0;
            font-weight: bold;
            font-size: {int(self.base_font_size * self.ui_scale)}px;
        """

        central = QWidget()
        central.setStyleSheet("background-color: #F4F8FB;")
        self.setCentralWidget(central)

        # Chọn layout dựa trên kích thước màn hình
        if self.is_small_screen and self.is_portrait:
            # Layout dọc cho màn hình nhỏ chiều dọc
            main_layout = QVBoxLayout()
        else:
            # Layout ngang (mặc định)
            main_layout = QHBoxLayout()
        
        margin_val = int((10 if self.is_small_screen else 15) * self.ui_scale)
        spacing_val = int((12 if self.is_small_screen else 15) * self.ui_scale)
        main_layout.setContentsMargins(margin_val, margin_val, margin_val, margin_val)
        main_layout.setSpacing(spacing_val)

        left_container = QWidget()
        left_container.setStyleSheet(panel_style)
        
        # Responsive sizing cho left container
        if not self.is_small_screen:
            left_container.setMinimumWidth(int(400 * self.ui_scale))
        left_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        left_layout = QVBoxLayout()
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)

        # Header with exit button and camera label
        camera_header_layout = QHBoxLayout()
        camera_header_layout.setContentsMargins(int(10 * self.ui_scale), 0, int(10 * self.ui_scale), 0)
        camera_header_layout.setSpacing(int(8 * self.ui_scale))

        # Exit button - modern style
        exit_button = QPushButton("✕")
        exit_button_size = int(40 * self.ui_scale)
        exit_button.setFixedSize(exit_button_size, exit_button_size)
        exit_button.setFont(QFont("Arial", int(18 * self.ui_scale), QFont.Bold))
        exit_button.setCursor(Qt.PointingHandCursor)
        exit_button.setStyleSheet("""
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
        exit_button.clicked.connect(self.on_exit_app)
        camera_header_layout.addWidget(exit_button, 0, Qt.AlignLeft | Qt.AlignVCenter)

        camera_label = QLabel("CAMERA GIÁM SÁT")
        camera_font_size = int(11 * self.ui_scale)
        camera_label.setFont(QFont("Arial", camera_font_size, QFont.Bold))
        camera_label.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        camera_label.setStyleSheet("background: transparent; border: none; color: #2F80ED;")
        camera_header_layout.addWidget(camera_label, 1)

        camera_header_widget = QWidget()
        camera_header_widget.setLayout(camera_header_layout)
        camera_header_widget.setMinimumHeight(int((36 if self.is_small_screen else 44) * self.ui_scale))
        camera_header_widget.setStyleSheet(header_style)
        left_layout.addWidget(camera_header_widget, 0)

        camera_wrapper = QWidget()
        camera_wrapper.setStyleSheet("""
            border: none;
            background-color: #111111;
            border-bottom-left-radius: 10px;
            border-bottom-right-radius: 10px;
        """)
        camera_wrapper.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        camera_wrapper_layout = QHBoxLayout()
        camera_wrapper_layout.setContentsMargins(0, 0, 0, 0)
        camera_wrapper_layout.setAlignment(Qt.AlignCenter)

        self.camera_display = CameraDisplay()
        # Responsive minimum size
        if self.is_small_screen:
            self.camera_display.setMinimumSize(int(480 * self.ui_scale), int(360 * self.ui_scale))
        else:
            self.camera_display.setMinimumSize(int(640 * self.ui_scale), int(480 * self.ui_scale))
        self.camera_display.setAlignment(Qt.AlignCenter)
        self.camera_display.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.camera_display.setStyleSheet("""
            border: none;
            background-color: #111111;
        """)

        camera_wrapper_layout.addWidget(self.camera_display)
        camera_wrapper.setLayout(camera_wrapper_layout)

        left_layout.addWidget(camera_wrapper, 1)
        left_container.setLayout(left_layout)

        right_container = QWidget()
        # Responsive sizing cho right container - reduced width for camera to occupy more space
        if self.is_small_screen:
            if self.is_portrait:
                right_container.setMinimumWidth(int(280 * self.ui_scale))
                right_container.setMaximumHeight(int(320 * self.ui_scale))
            else:
                right_container.setMinimumWidth(int(180 * self.ui_scale))
                right_container.setMaximumWidth(int(280 * self.ui_scale))
        else:
            right_container.setMinimumWidth(int(200 * self.ui_scale))
            right_container.setMaximumWidth(int(300 * self.ui_scale))
        
        right_container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding if self.is_portrait else QSizePolicy.Expanding)

        right_layout = QVBoxLayout()
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(spacing_val)

        # Control Panel (System Overview)
        control_container = QWidget()
        control_container.setStyleSheet(panel_style)
        control_container.setMaximumHeight(int(80 * self.ui_scale))

        self.control_panel = ControlPanel()
        self.control_panel.setStyleSheet("background-color: transparent; border: none;")

        control_layout = QVBoxLayout()
        control_layout.setContentsMargins(0, 0, 0, 0)
        control_layout.addWidget(self.control_panel)
        control_container.setLayout(control_layout)

        # Components Panel
        log_container = QWidget()
        log_container.setStyleSheet(panel_style)

        self.log_panel = ComponentsPanel()
        self.log_panel.setStyleSheet("background-color: transparent; border: none;")

        self.patient_info_panel = PatientInfoPanel()
        self.patient_info_panel.setStyleSheet("background-color: transparent; border: none;")

        log_layout = QVBoxLayout()
        log_layout.setContentsMargins(0, 0, 0, 0)
        log_layout.addWidget(self.log_panel)
        log_layout.addWidget(self.patient_info_panel)
        log_layout.addStretch()
        log_container.setLayout(log_layout)

        # Add both to right layout
        right_layout.addWidget(control_container, 0)
        right_layout.addWidget(log_container, 0)
        right_layout.addStretch()
        right_container.setLayout(right_layout)

        if self.is_small_screen and self.is_portrait:
            main_layout.addWidget(left_container, 6)
            main_layout.addWidget(right_container, 4)
        else:
            main_layout.addWidget(left_container, 6)
            main_layout.addWidget(right_container, 3)
        central.setLayout(main_layout)

        # Connect mode toggle signals
        self.log_panel.restart_system_clicked.connect(self.on_restart_system)
        self.log_panel.onnx_mode_toggled.connect(self.on_onnx_mode_toggled)
        self.log_panel.qr_mode_toggled.connect(self.on_qr_mode_toggled)
        self.log_panel.patient_management_clicked.connect(self.on_patient_management)
        self.log_panel.medicine_add_clicked.connect(self.on_medicine_add)
        self.log_panel.statistics_clicked.connect(self.on_statistics)

        self.setup_keyboard_shortcuts()

    def init_camera(self):
        self.camera_thread = CameraThread(
            camera_id=self.camera_id,
            model_path=self.model_path,
            camera_width=self.camera_width,
            camera_height=self.camera_height,
            camera_fps=self.camera_fps,
            frame_skip=self.frame_skip,
            optimize_for_pi5=self.optimize_for_pi5,
            inference_resolution=self.inference_resolution,
            display_resolution=self.display_resolution
        )

        if self.camera_thread.cap is None:
            self.camera_display.setText(
                f"Không mở được camera ID {self.camera_id}\nHãy kiểm tra cổng USB hoặc đổi --camera"
            )
            return

        self.camera_thread.frame_ready.connect(self.on_frame_ready)
        self.camera_thread.detection_ready.connect(self.on_detection)
        self.camera_thread.status_update.connect(self.on_status_update)

        self.camera_thread.qr_detected.connect(self.on_qr_detected)

        self.camera_thread_obj = Thread(target=self.camera_thread.run, daemon=True)
        self.camera_thread_obj.start()

    def setup_keyboard_shortcuts(self):
        self.keyPressEvent = self.on_key_press

    def on_key_press(self, event):
        if event.isAutoRepeat():
            return

        key = event.text().upper()

        if key == "C":
            self.on_clear()
        elif key == "R":
            self.on_reset()
        elif key == "Q":
            self.close()

    def on_frame_ready(self, pixmap):
        self.current_frame = pixmap

        scaled = pixmap.scaled(
            self.camera_display.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )

        if hasattr(self.camera_display, "setPixmap"):
            self.camera_display.setPixmap(scaled)
            self.camera_display.setAlignment(Qt.AlignCenter)
        else:
            self.camera_display.display_frame(scaled)

    def _play_audio_alert(self):
        """Play audio alert in background"""
        try:
            if not self.audio_file_path.exists():
                logger.warning(f"Audio file not found: {self.audio_file_path}")
                return
            
            audio_path = str(self.audio_file_path)
            played = False
            
            # Try Python-based playback first (more reliable)
            try:
                import pygame
                import threading
                
                def play_with_pygame():
                    try:
                        pygame.mixer.init()
                        sound = pygame.mixer.Sound(audio_path)
                        sound.play()
                        logger.info(f"Audio alert played using pygame: {audio_path}")
                    except Exception as e:
                        logger.debug(f"pygame playback failed: {e}")
                
                # Play in background thread
                audio_thread = threading.Thread(target=play_with_pygame, daemon=True)
                audio_thread.start()
                played = True
            except (ImportError, Exception) as e:
                logger.debug(f"pygame not available: {e}")
            
            # If pygame failed, try system commands
            if not played:
                try:
                    # Try paplay first (PulseAudio - Linux)
                    subprocess.Popen(
                        ["paplay", audio_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                    logger.info(f"Audio alert played using paplay: {audio_path}")
                    played = True
                except FileNotFoundError:
                    pass
            
            if not played:
                try:
                    # Fallback to aplay (ALSA - Linux)
                    subprocess.Popen(
                        ["aplay", audio_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                    logger.info(f"Audio alert played using aplay: {audio_path}")
                    played = True
                except FileNotFoundError:
                    pass
            
            if not played:
                try:
                    # Fallback to ffplay
                    subprocess.Popen(
                        ["ffplay", "-nodisp", "-autoexit", audio_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                    logger.info(f"Audio alert played using ffplay: {audio_path}")
                    played = True
                except FileNotFoundError:
                    pass
            
            if not played:
                try:
                    # Windows winsound fallback
                    import winsound
                    winsound.PlaySound(audio_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
                    logger.info(f"Audio alert played using winsound: {audio_path}")
                    played = True
                except (ImportError, Exception) as e:
                    logger.debug(f"winsound not available or failed: {e}")
            
            if not played:
                logger.warning(f"Could not play audio - no audio player available. File: {audio_path}")
                
        except Exception as e:
            logger.error(f"Error playing audio alert: {e}", exc_info=True)

    def on_detection(self, detections, pixmap):
        self.detections = detections
        self.current_frame = pixmap

        # Check if doctor is currently detected
        doctor_detected = any(det.get('label') == 'Bac si' for det in detections)

        # Update medicine button state based on doctor detection
        if doctor_detected != self.has_doctor_detected:
            self.has_doctor_detected = doctor_detected
            self.log_panel.set_medicine_button_enabled(doctor_detected)
            if doctor_detected:
                logger.info("[DOCTOR DETECTION] Bác sĩ được phát hiện - Nút thêm thuốc được bật")
            else:
                logger.info("[DOCTOR DETECTION] Không phát hiện bác sĩ - Nút thêm thuốc bị tắt")

        # Check for "Khong deo khau trang" (no mask) detection and play alert
        no_mask_detected = any(det.get('label') == 'Khong deo khau trang' for det in detections)
        if no_mask_detected:
            current_time = time.time()
            time_since_last_alert = current_time - self.last_no_mask_detection_time
            
            # Play audio only if cooldown period has passed
            if time_since_last_alert >= self.mask_detection_cooldown:
                logger.info(f"[NO MASK ALERT] Phát hiện người không đeo khẩu trang - Phát âm thanh cảnh báo")
                self._play_audio_alert()
                self.last_no_mask_detection_time = current_time
            else:
                logger.debug(f"[NO MASK ALERT] Skip audio - cooldown in progress ({time_since_last_alert:.1f}s/{self.mask_detection_cooldown}s)")

        # Ghi log phát hiện bác sĩ nếu có - CHỈ ghi khi có ID mới hoặc ID thay đổi
        if detections:
            logger.info(f"[DETECTION] on_detection called with {len(detections)} detections")
            for det in detections:
                label = det.get('label')
                logger.debug(f"[DETECTION] Checking detection: label={label}, det={det}")

                if label == 'Bac si':
                    doctor_id = det.get('doctor_id')
                    confidence = det.get('confidence', 0.5)
                    is_new = det.get('is_new_doctor_id', False)

                    logger.info(f"[DETECTION] Found Bac si: doctor_id={doctor_id}, confidence={confidence}, is_new={is_new}")

                    # Chỉ ghi database khi có ID mới hoặc ID thay đổi
                    if is_new and self.stats_window:
                        logger.info(f"[DETECTION] *** NEW DOCTOR *** ID={doctor_id} - Writing to database")
                        try:
                            self.stats_window.log_doctor_detection(confidence=confidence, doctor_id=doctor_id)
                            if self.camera_thread:
                                self.camera_thread.mark_doctor_id_seen_today(doctor_id)
                            logger.info(f"[DETECTION] Successfully logged: doctor_id={doctor_id}")
                        except Exception as e:
                            if self.camera_thread:
                                self.camera_thread.mark_doctor_id_log_failed(doctor_id)
                            logger.error(f"Failed to log doctor detection: {e}")
                    elif is_new and self.camera_thread:
                        self.camera_thread.mark_doctor_id_log_failed(doctor_id)

    def on_status_update(self, status_dict):
        self.control_panel.update_summary_status(
            fps=status_dict.get("FPS", None),
            obj_count=status_dict.get("Số đối tượng phát hiện", None)
        )

    def on_restart_system(self):
        """Khởi động lại hệ thống"""
        logger.info("Khởi động lại hệ thống...")

        # Stop camera thread
        if hasattr(self, "camera_thread") and self.camera_thread:
            self.camera_thread.stop()

        # Wait for thread to finish
        if hasattr(self, "camera_thread_obj") and self.camera_thread_obj:
            self.camera_thread_obj.join(timeout=2)

        # Clear detections
        self.detections.clear()
        self.current_frame = None

        # Reset doctor detection state and disable medicine button
        self.has_doctor_detected = False
        self.log_panel.set_medicine_button_enabled(False)

        # Clear patient info
        self.patient_info_panel.clear_patient_info()

        # Clear control panel status
        self.control_panel.update_summary_status(fps="--", obj_count="--")

        # Reinitialize camera
        self.init_camera()

        logger.info("Đã khởi động lại hệ thống thành công")

    def on_onnx_mode_toggled(self, active):
        """Xử lý khi ONNX mode được bật/tắt"""
        if active and self.camera_thread:
            self.camera_thread.enable_detection = True
            self.camera_thread.enable_qr_scanning = False
            logger.info("ONNX mode ON - Nhận diện bật, QR scanning tắt")
        elif not active and self.camera_thread:
            self.camera_thread.enable_detection = False
            logger.info("ONNX mode OFF")

    def on_qr_mode_toggled(self, active):
        if active and self.camera_thread:
            self.camera_thread.enable_detection = False
            self.camera_thread.enable_qr_scanning = True
            logger.info("QR mode ON - QR scanning bật, nhận diện tắt")

            print("[SERVO] Reset về vị trí mặc định")
            try:
                reset_servo_state()
                rotate_servo(4)
                self.last_servo_pos = None
            except Exception as e:
                logger.warning(f"Servo control error: {e}")
                print(f"[SERVO WARNING] {e}")

        elif not active and self.camera_thread:
            self.camera_thread.enable_qr_scanning = False
            logger.info("QR mode OFF")

    def on_qr_detected(self, qr_data):
        import time

        now = time.time()

        # 🔥 chống quét lặp
        if qr_data == self.last_qr and (now - self.last_qr_time) < 2:
          print("[QR] Bỏ qua do trùng")
          return

        self.last_qr = qr_data
        self.last_qr_time = now
        """Xử lý khi QR code được quét"""
        import json
        import base64
        from robot_app.qr_manager.manager import PatientManagerQR
        
        print(f"\n{'='*60}")
        print(f"[ON_QR_DETECTED] Handler called!")
        print(f"[ON_QR_DETECTED] Raw data received: {repr(qr_data[:100] if len(qr_data) > 100 else qr_data)}")
        print(f"[ON_QR_DETECTED] Type: {type(qr_data)}")
        
        logger.info(f"Received QR data: {qr_data[:100]}")
        try:
            # Đảm bảo QR data được decode với UTF-8 nếu là bytes
            if isinstance(qr_data, bytes):
                qr_data = qr_data.decode('utf-8')
            
            qr_data_str = str(qr_data).strip()
            print(f"[ON_QR_DETECTED] After decode: {qr_data_str[:100]}")
            
            # QR chỉ chứa patient_id - tìm trong database
            try:
                patient_manager = PatientManagerQR()
                print(f"[ON_QR_DETECTED] Looking up patient: {qr_data_str}")
                patient_info = patient_manager.get_patient_by_id(qr_data_str)
                print(f"[ON_QR_DETECTED] Lookup result: {patient_info}")
                
                if patient_info:
                    print(f"[ON_QR_DETECTED] Found patient in database: {patient_info}")
                    logger.info(f"Found patient: {patient_info.get('name')}")
                    print(f"[ON_QR_DETECTED] Calling set_patient_info...")
                    self.patient_info_panel.set_patient_info(patient_info)

                    from threading import Thread

                    try:
                       pid = str(patient_info.get("patient_id", "")).strip().upper()

                       mapping = {
                                   "B01": 1,
                                   "B02": 2,
                                   "B03": 3,
                                   "B04": 4,
                                             }

                       pos = mapping.get(pid, 1)

                       print(f"[SERVO] {pid} → pos {pos}")
                       print(f"[SERVO] Position = {pos}")

                       # 🔥 CHẶN QUAY LẠI
                       if not hasattr(self, "last_servo_pos"):
                           self.last_servo_pos = None

                       if pos != self.last_servo_pos:
                           print(f"[SERVO] Quay tới {pos}")
                           rotate_servo(pos)
                           self.last_servo_pos = pos
                       else:
                           print("[SERVO] Bỏ qua vì cùng vị trí")

                    except Exception as e:
                           print(f"[SERVO ERROR] {e}")
                    print(f"[ON_QR_DETECTED] set_patient_info completed")
                    # Ghi log quét QR
                    if self.stats_window:
                        try:
                            self.stats_window.log_qr_interaction(qr_data_str)
                        except Exception as e:
                            logger.error(f"Failed to log QR interaction: {e}")
                    print(f"[ON_QR_DETECTED] Handler completed - patient found")
                    print(f"{'='*60}\n")
                    return
                else:
                    print(f"[ON_QR_DETECTED] Patient ID not found in database: {qr_data_str}")
                    logger.warning(f"Patient ID {qr_data_str} not found in database")
                    # Hiển thị thông báo lỗi trên panel thông tin
                    self.patient_info_panel.show_error(qr_data_str)
                    # Không ghi log thống kê nếu QR không có dữ liệu bệnh nhân hợp lệ
                    print(f"[ON_QR_DETECTED] Handler completed - patient not found")
                    print(f"{'='*60}\n")
                    return
            except Exception as e:
                print(f"[ON_QR_DETECTED] Database query error: {e}")
                logger.error(f"Database query error: {e}")
            
            # Thử decode Base64 (format cũ - backward compatibility)
            try:
                json_bytes = base64.b64decode(qr_data_str)
                json_str = json_bytes.decode('utf-8')
                patient_info = json.loads(json_str)
                print(f"[QR DEBUG] Base64 decode successful: {patient_info}")
                logger.info(f"Parsed patient info from Base64: {patient_info}")
                self.patient_info_panel.set_patient_info(patient_info)
                return
            except Exception as e:
                print(f"[QR DEBUG] Base64 decode failed: {e}, trying JSON parse...")
            
            # Fallback: thử parse JSON trực tiếp (format cũ - backward compatibility)
            if qr_data_str.startswith("{"):
                try:
                    patient_info = json.loads(qr_data_str)
                    print(f"[QR DEBUG] JSON parse successful: {patient_info}")
                    logger.info(f"Parsed patient info from JSON: {patient_info}")
                    self.patient_info_panel.set_patient_info(patient_info)
                except json.JSONDecodeError as je:
                    print(f"[QR DEBUG] JSON parse error: {je}")
                    logger.error(f"JSON decode error: {je}")
                    self.patient_info_panel.set_patient_info({"raw_data": qr_data_str})
            else:
                # Không phải JSON cũng không phải Base64 - hiển thị QR text
                print(f"[QR DEBUG] Data không phải JSON hoặc Base64")
                logger.info("QR data is not JSON or Base64 format")
                self.patient_info_panel.set_patient_info({"raw_data": qr_data_str})
                
        except Exception as e:
            print(f"[QR DEBUG] Exception: {e}")
            logger.error(f"Error parsing QR data: {e}", exc_info=True)
            self.patient_info_panel.set_patient_info({"raw_data": str(qr_data)})

    def on_patient_management(self):
        """Xử lý khi nút Quản lý bệnh nhân được ấn"""
        try:
            self.patient_mgmt_window = PatientManagementWindow(None)
            # Delay showMaximized() để đảm bảo window được khởi tạo hoàn toàn
            self.patient_mgmt_window.showMaximized()
        except Exception as e:
            logger.error(f"Lỗi khi mở cửa sổ quản lý bệnh nhân: {e}", exc_info=True)
            QMessageBox.critical(self, "Lỗi", f"Không thể mở cửa sổ quản lý bệnh nhân:\n{str(e)}")

    def on_medicine_add(self):
        """Xử lý khi nút Thêm thuốc được ấn"""
        # Pass camera_thread to dialog so it can disable QR scanning during servo operation
        dialog = MedicineSelectionDialog(self, camera_thread=self.camera_thread)
        dialog.medicine_selected.connect(self.on_medicine_selected)
        dialog.exec_()

    def on_medicine_selected(self, medicine_num):
        """Xử lý khi chọn vị trí thuốc"""
        logger.info(f"Chọn vị trí thuốc: {medicine_num}")
        # Ghi log thêm thuốc
        if self.stats_window:
            try:
                self.stats_window.log_medicine_interaction(medicine_num)
            except Exception as e:
                logger.error(f"Failed to log medicine interaction: {e}")
        # Thêm logic xử lý ở đây (ví dụ: ghi vào database, gửi lệnh đến robot, v.v.)

    def on_statistics(self):
        """Xử lý khi nút Thống kê được ấn"""
        try:
            if self.stats_window:
                # Hiển thị cửa sổ thống kê đã tạo sẵn
                self.stats_window.refresh_all_charts()
                self.stats_window.showMaximized()
            else:
                # Nếu chưa có, tạo mới
                db_path = _project_root / "data" / "thongke.db"
                self.stats_window = StatisticsWindow(None, db_path)
                self.stats_window.showMaximized()
        except Exception as e:
            logger.error(f"Lỗi khi mở cửa sổ thống kê: {e}", exc_info=True)
            QMessageBox.critical(self, "Lỗi", f"Không thể mở cửa sổ thống kê:\n{str(e)}")

    def on_exit_app(self):
        """Xử lý khi ấn nút thoát - hiển thị xác nhận"""
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Xác nhận thoát")
        msg_box.setText("Bạn có chắc chắn muốn thoát ứng dụng?")
        msg_box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        msg_box.setDefaultButton(QMessageBox.No)
        
        # Set background trắng
        msg_box.setStyleSheet("""
            QMessageBox {
                background-color: #FFFFFF;
            }
            QMessageBox QLabel {
                color: #1F2937;
                background-color: transparent;
            }
            QPushButton {
                background-color: #2F80ED;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 20px;
                font-weight: bold;
                min-width: 60px;
            }
            QPushButton:hover {
                background-color: #1E40AF;
            }
            QPushButton:pressed {
                background-color: #1535A1;
            }
        """)
        
        reply = msg_box.exec_()
        
        if reply == QMessageBox.Yes:
            self.close()

    def closeEvent(self, event):
        logger.info("Đang đóng ứng dụng...")

        if hasattr(self, "camera_thread") and self.camera_thread:
            self.camera_thread.stop()

        if hasattr(self, "camera_thread_obj") and self.camera_thread_obj:
            self.camera_thread_obj.join(timeout=2)

        event.accept()

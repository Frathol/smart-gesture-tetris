"""Threaded offline hand-gesture vision engine (Picamera2 + OpenCV DNN ONNX)."""

import os
import threading
import time
import cv2
import numpy as np

import config
from core.gesture_rules import (
    HAND_CONNECTIONS,
    GestureDebouncer,
    classify_landmarks,
    parse_handpose_output,
)
from core.mp_handpose import MPHandPose
from core.mp_palmdet import MPPalmDet


def read_cpu_temp():
    """Baca suhu CPU Raspberry Pi (derajat Celsius)."""
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r", encoding="utf-8") as f:
            return round(int(f.read().strip()) / 1000.0, 1)
    except Exception:
        return None


class VisionEngine:
    def __init__(self, simulasi=False, on_action=None):
        self.simulasi = simulasi
        self._on_action = on_action or (lambda action, meta: None)

        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        palm_path = os.path.join(root_dir, config.PALM_MODEL_PATH)
        hand_path = os.path.join(root_dir, config.HANDPOSE_MODEL_PATH)

        self._palm_det = MPPalmDet(
            modelPath=palm_path,
            nmsThreshold=0.3,
            scoreThreshold=config.MIN_DETECTION_CONF,
            topK=500,
            backendId=cv2.dnn.DNN_BACKEND_OPENCV,
            targetId=cv2.dnn.DNN_TARGET_CPU,
        )
        self._hand_det = MPHandPose(
            modelPath=hand_path,
            confThreshold=config.MIN_TRACKING_CONF,
            backendId=cv2.dnn.DNN_BACKEND_OPENCV,
            targetId=cv2.dnn.DNN_TARGET_CPU,
        )
        self._debouncer = GestureDebouncer()

        self._picam2 = None
        self._cap = None
        self._running = False
        self._thread = None
        self._lock = threading.Lock()
        self._latest_jpeg = None
        self._telemetry = {
            "fps": 0.0,
            "latency_ms": 0.0,
            "hand_detected": False,
            "raw_gesture": "NONE",
            "last_action": "-",
            "confidence": 0.0,
            "pattern": "0000",
            "cpu_temp_c": read_cpu_temp(),
        }

    def _open_camera(self):
        if not self.simulasi:
            from picamera2 import Picamera2

            self._picam2 = Picamera2(config.CAMERA_NUM)
            cam_cfg = self._picam2.create_preview_configuration(
                main={
                    "size": (config.FRAME_WIDTH, config.FRAME_HEIGHT),
                    "format": "RGB888",
                }
            )
            self._picam2.configure(cam_cfg)
            self._picam2.start()
            time.sleep(0.8)
        else:
            self._cap = cv2.VideoCapture(0)
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_WIDTH)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)

    def capture_frame(self):
        """Ambil 1 frame BGR yang sudah disesuaikan orientasinya."""
        if self._picam2 is not None:
            frame = self._picam2.capture_array()
        elif self._cap is not None and self._cap.isOpened():
            ok, frame = self._cap.read()
            if not ok:
                return None
        else:
            return None

        if config.CAMERA_FLIP_H:
            frame = cv2.flip(frame, 1)
        if config.CAMERA_FLIP_V:
            frame = cv2.flip(frame, 0)
        return frame

    def process_frame(self, frame, annotate=True):
        """Jalankan inferensi ONNX pada 1 frame dan kembalikan hasil + frame beranotasi."""
        t0 = time.perf_counter()
        palms = self._palm_det.infer(frame)
        hand_res = None
        if palms is not None and len(palms) > 0:
            hand_res = self._hand_det.infer(frame, palms[0])
        latency_ms = (time.perf_counter() - t0) * 1000.0

        info = {
            "hand_detected": False,
            "raw_gesture": "NONE",
            "pattern": (0, 0, 0, 0),
            "confidence": 0.0,
            "handedness": "-",
            "latency_ms": latency_ms,
        }

        out = frame.copy() if annotate else frame
        if hand_res is not None:
            bbox, landmarks, handedness, conf = parse_handpose_output(hand_res)
            raw_gesture, pattern = classify_landmarks(landmarks)
            info.update(
                {
                    "hand_detected": True,
                    "raw_gesture": raw_gesture,
                    "pattern": pattern,
                    "confidence": conf,
                    "handedness": handedness,
                }
            )
            if annotate:
                self._draw_overlay(out, bbox, landmarks, info)
        elif annotate:
            self._draw_hud_bar(out, info)

        return info, out

    def _draw_overlay(self, img, bbox, landmarks, info):
        x1, y1, x2, y2 = bbox
        cv2.rectangle(img, (x1, y1), (x2, y2), (56, 189, 248), 1)
        for a, b in HAND_CONNECTIONS:
            p1 = (int(landmarks[a][0]), int(landmarks[a][1]))
            p2 = (int(landmarks[b][0]), int(landmarks[b][1]))
            cv2.line(img, p1, p2, (16, 185, 129), 1)
        for x, y, _ in landmarks:
            cv2.circle(img, (int(x), int(y)), 2, (250, 204, 21), -1)
        self._draw_hud_bar(img, info)

    def _draw_hud_bar(self, img, info):
        cv2.rectangle(img, (0, 0), (img.shape[1], 22), (15, 23, 42), -1)
        pat_str = "".join(str(v) for v in info["pattern"])
        txt = f"{info['raw_gesture']} [{pat_str}] | {info['latency_ms']:.1f}ms"
        color = (52, 211, 153) if info["raw_gesture"] != "NONE" else (148, 163, 184)
        cv2.putText(
            img, txt, (6, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA
        )

    def start(self):
        if self._running:
            return
        self._open_camera()
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self):
        fps_smooth = 0.0
        last_t = time.perf_counter()
        frame_idx = 0

        while self._running:
            frame = self.capture_frame()
            if frame is None:
                time.sleep(0.05)
                continue

            info, annotated = self.process_frame(frame, annotate=True)
            now = time.perf_counter()
            dt = max(now - last_t, 1e-3)
            last_t = now
            inst_fps = 1.0 / dt
            fps_smooth = (
                inst_fps if fps_smooth == 0.0 else (0.85 * fps_smooth + 0.15 * inst_fps)
            )

            fired = self._debouncer.update(info["raw_gesture"])
            ok, buf = cv2.imencode(
                ".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 75]
            )

            frame_idx += 1
            cpu_temp = (
                read_cpu_temp()
                if (frame_idx % 20 == 1)
                else self._telemetry["cpu_temp_c"]
            )

            with self._lock:
                if ok:
                    self._latest_jpeg = buf.tobytes()
                self._telemetry["fps"] = round(fps_smooth, 1)
                self._telemetry["latency_ms"] = round(info["latency_ms"], 1)
                self._telemetry["hand_detected"] = info["hand_detected"]
                self._telemetry["raw_gesture"] = info["raw_gesture"]
                self._telemetry["confidence"] = round(info["confidence"], 2)
                self._telemetry["pattern"] = "".join(str(v) for v in info["pattern"])
                self._telemetry["cpu_temp_c"] = cpu_temp
                if fired:
                    self._telemetry["last_action"] = fired

            if fired:
                self._on_action(fired, info)

    def get_jpeg(self):
        with self._lock:
            return self._latest_jpeg

    def get_telemetry(self):
        with self._lock:
            return dict(self._telemetry)

    def stop(self):
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        if self._picam2 is not None:
            try:
                self._picam2.stop()
            except Exception:
                pass
            self._picam2 = None
        if self._cap is not None:
            self._cap.release()
            self._cap = None

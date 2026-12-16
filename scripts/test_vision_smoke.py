"""
Step 0 Smoke Test: Verifikasi kamera CSI (Picamera2) + MediaPipe Tasks HandLandmarker offline.
Jalankan lewat SSH: python3 scripts/test_vision_smoke.py
"""

import os
import time
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
from picamera2 import Picamera2

MODEL_PATH = "models/hand_landmarker.task"

if not os.path.exists(MODEL_PATH):
    print(f"ERROR: Model tidak ditemukan di {MODEL_PATH}")
    raise SystemExit(1)

print(f"OpenCV version   : {cv2.__version__}")
print(f"MediaPipe version: {mp.__version__}")
print(f"Model lokal      : {MODEL_PATH} ({os.path.getsize(MODEL_PATH) / 1e6:.2f} MB)")

# Inisialisasi kamera CSI Raspberry Pi 5
picam2 = Picamera2()
cam_cfg = picam2.create_preview_configuration(
    main={"size": (320, 240), "format": "RGB888"}
)
picam2.configure(cam_cfg)
picam2.start()
time.sleep(1.0)  # tunggu auto-exposure stabil

# Inisialisasi MediaPipe HandLandmarker (Tasks API, 100% offline)
base_options = mp_python.BaseOptions(model_asset_path=MODEL_PATH)
options = mp_vision.HandLandmarkerOptions(
    base_options=base_options,
    running_mode=mp_vision.RunningMode.VIDEO,
    num_hands=1,
    min_hand_detection_confidence=0.6,
    min_hand_presence_confidence=0.5,
    min_tracking_confidence=0.5,
)
landmarker = mp_vision.HandLandmarker.create_from_options(options)

latencies_ms = []
detected_count = 0
total_frames = 30
last_ts_ms = 0
saved_preview = False

print(
    f"\nMemproses {total_frames} frame (arahkan 1 telapak tangan ~30-50 cm di depan lensa)..."
)
try:
    for i in range(total_frames):
        # Format "RGB888" pada Picamera2 menghasilkan urutan memori BGR (cocok untuk OpenCV)
        frame_bgr = picam2.capture_array()
        frame_rgb = np.ascontiguousarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)

        # Timestamp untuk RunningMode.VIDEO wajib selalu naik (strictly monotonic)
        ts_ms = max(last_ts_ms + 1, int(time.monotonic() * 1000))
        last_ts_ms = ts_ms

        t0 = time.perf_counter()
        result = landmarker.detect_for_video(mp_image, ts_ms)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(dt_ms)

        found = bool(result.hand_landmarks)
        if found:
            detected_count += 1
            if not saved_preview:
                h, w = frame_bgr.shape[:2]
                for lm in result.hand_landmarks[0]:
                    cv2.circle(
                        frame_bgr, (int(lm.x * w), int(lm.y * h)), 3, (0, 255, 0), -1
                    )
                cv2.imwrite("/tmp/smoke_preview.jpg", frame_bgr)
                saved_preview = True

        if (i + 1) % 5 == 0:
            label = "-"
            if found and result.handedness:
                cat = result.handedness[0][0]
                label = f"{cat.category_name} ({cat.score:.2f})"
            print(
                f"  Frame {i + 1:02d}/{total_frames} | inferensi: {dt_ms:6.1f} ms | "
                f"tangan: {'YA ' + label if found else 'tidak'}"
            )
finally:
    landmarker.close()
    picam2.stop()

if latencies_ms:
    avg_ms = sum(latencies_ms) / len(latencies_ms)
    # Abaikan frame pertama (cold-start) untuk estimasi steady-state
    steady_ms = (
        sum(latencies_ms[1:]) / len(latencies_ms[1:])
        if len(latencies_ms) > 1
        else avg_ms
    )
    fps_est = 1000.0 / steady_ms if steady_ms > 0 else 0.0
    print("\n=== HASIL SMOKE TEST PI 5 (TASKS API) ===")
    print(f"Frame sukses             : {len(latencies_ms)}/{total_frames}")
    print(f"Tangan terdeteksi        : {detected_count}/{len(latencies_ms)} frame")
    print(f"Rata-rata total          : {avg_ms:.1f} ms/frame")
    print(f"Rata-rata steady-state   : {steady_ms:.1f} ms/frame (~{fps_est:.1f} FPS)")
    if saved_preview:
        print("Preview titik landmark   : /tmp/smoke_preview.jpg")

"""
Step 0 Smoke Test (Opsi B): Verifikasi kamera CSI (Picamera2) + ONNX Palm & HandPose via OpenCV DNN.
Jalankan lewat SSH: python3 scripts/test_vision_smoke.py
"""

import os
import sys
import time

# Pastikan root proyek masuk sys.path saat dijalankan dari folder mana saja
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import cv2
from picamera2 import Picamera2

from core.mp_palmdet import MPPalmDet
from core.mp_handpose import MPHandPose

PALM_MODEL = os.path.join(ROOT_DIR, "models/palm_detection_mediapipe_2023feb.onnx")
HAND_MODEL = os.path.join(ROOT_DIR, "models/handpose_estimation_mediapipe_2023feb.onnx")

for path in (PALM_MODEL, HAND_MODEL):
    if not os.path.exists(path) or os.path.getsize(path) < 100_000:
        print(f"ERROR: Model tidak valid atau terlalu kecil -> {path}")
        raise SystemExit(1)

print(f"OpenCV version : {cv2.__version__}")
print(f"Palm ONNX      : {os.path.getsize(PALM_MODEL) / 1e6:.2f} MB")
print(f"HandPose ONNX  : {os.path.getsize(HAND_MODEL) / 1e6:.2f} MB")

# Muat kedua model ONNX di CPU (bebas masalah 16 KB page size)
palm_detector = MPPalmDet(
    modelPath=PALM_MODEL,
    nmsThreshold=0.3,
    scoreThreshold=0.6,
    topK=500,
    keepTopK=50,
    backendId=cv2.dnn.DNN_BACKEND_OPENCV,
    targetId=cv2.dnn.DNN_TARGET_CPU,
)
handpose_detector = MPHandPose(
    modelPath=HAND_MODEL,
    confThreshold=0.6,
    backendId=cv2.dnn.DNN_BACKEND_OPENCV,
    targetId=cv2.dnn.DNN_TARGET_CPU,
)
print("ONNX MODELS LOADED OK")

# Inisialisasi kamera CSI Raspberry Pi 5
picam2 = Picamera2()
cam_cfg = picam2.create_preview_configuration(
    main={"size": (320, 240), "format": "RGB888"}
)
picam2.configure(cam_cfg)
picam2.start()
time.sleep(1.0)

latencies_ms = []
detected_count = 0
total_frames = 30
saved_preview = False

print(
    f"\nMemproses {total_frames} frame (arahkan 1 telapak tangan ~30-50 cm di depan lensa)..."
)
try:
    for i in range(total_frames):
        # Format RGB888 Picamera2 menghasilkan array BGR yang langsung cocok untuk OpenCV
        frame = picam2.capture_array()

        t0 = time.perf_counter()
        palms = palm_detector.infer(frame)
        hand_res = None
        if palms is not None and len(palms) > 0:
            hand_res = handpose_detector.infer(frame, palms[0])
        dt_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(dt_ms)

        found = hand_res is not None
        if found:
            detected_count += 1
            if not saved_preview:
                # Visualisasi 21 titik sendi (indeks 4..67 -> 21 x 3 koordinat x,y,z)
                arr = hand_res.reshape(-1)
                landmarks = arr[4:67].reshape(21, 3)
                for x, y, _ in landmarks:
                    cv2.circle(frame, (int(x), int(y)), 3, (0, 255, 0), -1)
                cv2.imwrite("/tmp/smoke_preview.jpg", frame)
                saved_preview = True

        if (i + 1) % 5 == 0:
            info = "tidak"
            if found:
                arr = hand_res.reshape(-1)
                conf = float(arr[-1])
                side = "Right" if arr[-2] >= 0.5 else "Left"
                info = f"YA ({side}, conf={conf:.2f}, shape={hand_res.shape})"
            print(
                f"  Frame {i + 1:02d}/{total_frames} | inferensi: {dt_ms:6.1f} ms | tangan: {info}"
            )
finally:
    picam2.stop()

if latencies_ms:
    avg_ms = sum(latencies_ms) / len(latencies_ms)
    steady_ms = (
        sum(latencies_ms[1:]) / len(latencies_ms[1:])
        if len(latencies_ms) > 1
        else avg_ms
    )
    fps_est = 1000.0 / steady_ms if steady_ms > 0 else 0.0
    print("\n=== HASIL SMOKE TEST PI 5 (OPENCV DNN ONNX) ===")
    print(f"Frame sukses           : {len(latencies_ms)}/{total_frames}")
    print(f"Tangan terdeteksi      : {detected_count}/{len(latencies_ms)} frame")
    print(f"Rata-rata total        : {avg_ms:.1f} ms/frame")
    print(f"Rata-rata steady-state : {steady_ms:.1f} ms/frame (~{fps_est:.1f} FPS)")
    if saved_preview:
        print("Preview titik landmark : /tmp/smoke_preview.jpg")

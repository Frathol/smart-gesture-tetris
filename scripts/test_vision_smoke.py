"""
Step 0 Smoke Test: Verifikasi kamera CSI (Picamera2) + inferensi offline MediaPipe Hands di Pi 5.
Jalankan lewat SSH: python3 scripts/test_vision_smoke.py
"""

import time
import cv2
import mediapipe as mp
from picamera2 import Picamera2

print(f"OpenCV version   : {cv2.__version__}")
print(f"MediaPipe version: {mp.__version__}")
print(f"Has mp.solutions : {hasattr(mp, 'solutions')}")

if not hasattr(mp, "solutions"):
    print("INFO: MediaPipe versi ini memakai Tasks API (HandLandmarker).")
    print(
        "Kirim output ini agar kita siapkan backend HandLandmarker + file hand_landmarker.task."
    )
    raise SystemExit(0)

picam2 = Picamera2()
config = picam2.create_preview_configuration(
    main={"size": (320, 240), "format": "RGB888"}
)
picam2.configure(config)
picam2.start()
time.sleep(1.0)  # beri waktu auto-exposure kamera stabil

hands = mp.solutions.hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    model_complexity=0,
    min_detection_confidence=0.6,
    min_tracking_confidence=0.5,
)

latencies_ms = []
detected_count = 0
total_frames = 30

print(
    f"\nMemproses {total_frames} frame (arahkan 1 telapak tangan ~30-50 cm di depan lensa)..."
)
try:
    for i in range(total_frames):
        # Catatan Picamera2: format "RGB888" menghasilkan urutan byte BGR (cocok langsung untuk OpenCV)
        frame_bgr = picam2.capture_array()
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        t0 = time.perf_counter()
        result = hands.process(frame_rgb)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(dt_ms)

        found = bool(result.multi_hand_landmarks)
        if found:
            detected_count += 1
        if (i + 1) % 5 == 0:
            print(
                f"  Frame {i + 1:02d}/{total_frames} | inferensi: {dt_ms:6.1f} ms | tangan: {'YA' if found else 'tidak'}"
            )
finally:
    hands.close()
    picam2.stop()

if latencies_ms:
    avg_ms = sum(latencies_ms) / len(latencies_ms)
    fps_est = 1000.0 / avg_ms if avg_ms > 0 else 0.0
    print("\n=== HASIL SMOKE TEST PI 5 ===")
    print(f"Frame sukses        : {len(latencies_ms)}/{total_frames}")
    print(f"Tangan terdeteksi   : {detected_count}/{len(latencies_ms)} frame")
    print(f"Rata-rata inferensi : {avg_ms:.1f} ms/frame")
    print(f"Estimasi throughput : {fps_est:.1f} FPS")

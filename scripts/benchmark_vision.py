"""
Step 2 Benchmark: Uji akurasi & latensi inferensi 4 gestur tangan (untuk Tabel 8 & Gambar 13 LK).
Jalankan di Pi 5: python3 scripts/benchmark_vision.py
"""

import os
import sys
import time
import cv2

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core.logger import DataLogger
from core.vision import VisionEngine
from collections import Counter  # tambahkan di bagian import atas


CLASSES = [
    ("LEFT", "1 Jari (Telunjuk tegak, jari lain tutup)"),
    ("RIGHT", "2 Jari (Peace / V: Telunjuk & Tengah tegak)"),
    ("ROTATE", "5 Jari (Telapak tangan terbuka lebar)"),
    ("SOFT_DROP", "Kepalan (0 jari terangkat / Fist)"),
]
TRIALS_PER_CLASS = 20


def main():
    os.makedirs(os.path.join(ROOT_DIR, "docs/assets"), exist_ok=True)
    logger = DataLogger()
    vision = VisionEngine(simulasi=False)
    vision._open_camera()

    summary = []
    print("=== STEP 2: BENCHMARK INFERENSI LOKAL (TABEL 8 LK) ===")
    print(f"Jumlah percobaan per kelas: {TRIALS_PER_CLASS} frame\n")

    try:
        for label, desc in CLASSES:
            correct = 0
            hand_ok = 0
            latencies = []
            pred_counts = Counter()
            pattern_counts = Counter()
            saved_img = False

            for i in range(TRIALS_PER_CLASS):
                frame = vision.capture_frame()
                if frame is None:
                    continue
                info, annotated = vision.process_frame(frame, annotate=True)
                pred = info["raw_gesture"]
                is_ok = pred == label
                if info["hand_detected"]:
                    hand_ok += 1
                    pattern_counts["".join(str(v) for v in info["pattern"])] += 1
                if is_ok:
                    correct += 1
                pred_counts[pred] += 1
                latencies.append(info["latency_ms"])
                fps = 1000.0 / info["latency_ms"] if info["latency_ms"] > 0 else 0.0

                logger.log_inference(
                    expected=label,
                    predicted=pred,
                    correct=is_ok,
                    confidence=info["confidence"],
                    latency_ms=info["latency_ms"],
                    fps=fps,
                )

                if is_ok and not saved_img:
                    out_path = os.path.join(
                        ROOT_DIR, f"docs/assets/infer_{label.lower()}.jpg"
                    )
                    cv2.imwrite(out_path, annotated)
                    saved_img = True
                time.sleep(0.05)

            avg_ms = sum(latencies) / len(latencies) if latencies else 0.0
            acc = (correct / len(latencies) * 100.0) if latencies else 0.0
            summary.append((label, len(latencies), correct, acc, avg_ms))
            print(
                f"  -> {label}: Benar {correct}/{len(latencies)} ({acc:.1f}%) | "
                f"tangan terdeteksi {hand_ok}/{len(latencies)} | rata-rata {avg_ms:.1f} ms"
            )
            if correct < len(latencies):
                print(
                    f"     Prediksi : {dict(pred_counts)} | Pola jari: {dict(pattern_counts)}"
                )
            print()
    finally:
        vision.stop()

    print("=== RINGKASAN TABEL 8 LK (HASIL INFERENSI LOKAL) ===")
    print(
        f"{'Kelas':<12} | {'Percobaan':>9} | {'Benar':>5} | {'Akurasi':>8} | {'Rata-rata (ms)':>14}"
    )
    print("-" * 60)
    tot_n = sum(r[1] for r in summary)
    tot_ok = sum(r[2] for r in summary)
    tot_ms = sum(r[4] for r in summary) / len(summary) if summary else 0.0
    for label, n, ok, acc, ms in summary:
        print(f"{label:<12} | {n:>9d} | {ok:>5d} | {acc:>7.1f}% | {ms:>14.1f}")
    print("-" * 60)
    overall_acc = (tot_ok / tot_n * 100.0) if tot_n else 0.0
    print(
        f"{'TOTAL/AVG':<12} | {tot_n:>9d} | {tot_ok:>5d} | {overall_acc:>7.1f}% | {tot_ms:>14.1f}"
    )
    print("\nLog tersimpan di : logs/inference_log.csv")
    print("Gambar bukti     : docs/assets/infer_*.jpg")


if __name__ == "__main__":
    main()

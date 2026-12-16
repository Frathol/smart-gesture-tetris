"""
Step 1 Hardware Test: Verifikasi OLED I2C, LED status, dan Button 1 (short & hold).
Jalankan di Pi 5: python3 scripts/test_hardware.py
"""

import os
import socket
import sys
import time

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core.hardware import HardwareController


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def main():
    ip = get_local_ip()
    counts = {"HARD_DROP": 0, "TOGGLE_PAUSE": 0}

    def on_event(evt, src):
        counts[evt] = counts.get(evt, 0) + 1
        print(f"  [EVENT] {evt:13s} dari {src} (total={counts[evt]})")
        hw.oled.render_hud(
            ip=ip,
            state="TEST OK",
            gesture=evt,
            score=counts["HARD_DROP"] * 100,
            lines=counts["TOGGLE_PAUSE"],
            fps=44.9,
        )

    hw = HardwareController(simulasi=False, on_event=on_event)
    try:
        print("=== STEP 1: HARDWARE UNIT TEST ===")
        print(f"IP Lokal    : {ip}")
        print(f"OLED Aktif  : {'YA' if hw.oled.enabled else 'TIDAK'}")

        print("\n[1/3] Menguji tampilan OLED...")
        hw.oled.render_message("HARDWARE TEST", f"IP: {ip}", "LED & BTN Check")
        time.sleep(1.5)

        print("[2/3] Menguji kedip LED 3x pada GPIO 22...")
        hw.flash_ok(times=3, on_time=0.25, off_time=0.25)
        time.sleep(1.8)
        if hw._led_ok is not None:
            hw._led_ok.on()

        hw.oled.render_hud(
            ip=ip, state="WAIT BTN", gesture="PRESS NOW", score=0, lines=0, fps=44.9
        )

        print("[3/3] Uji Tombol 1 (GPIO 17):")
        print("      - Tekan SINGKAT (<1 dtk) -> harus muncul HARD_DROP + LED kedip 1x")
        print(
            "      - Tekan TAHAN (>=1.5 dtk) -> harus muncul TOGGLE_PAUSE + LED kedip 2x"
        )
        print("      Tekan Ctrl+C setelah selesai menguji.\n")

        while True:
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("\nMenghentikan uji & membersihkan GPIO...")
    finally:
        hw.close()
        print("Selesai (GPIO & OLED bersih).")


if __name__ == "__main__":
    main()

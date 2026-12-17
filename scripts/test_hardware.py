"""
Hardware Unit Test (Final): Verifikasi OLED I2C, Passive Buzzer PWM, dan 1 Control Button.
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
    counts = {"TOGGLE_PAUSE": 0, "RESTART": 0}

    def on_event(evt, src):
        counts[evt] = counts.get(evt, 0) + 1
        print(f"  [EVENT] {evt:13s} dari {src} (total={counts[evt]})")
        hw.oled.render_hud(
            ip=ip,
            state="TEST OK",
            gesture=evt,
            score=counts["TOGGLE_PAUSE"] * 100,
            lines=counts["RESTART"],
            fps=42.0,
        )

    hw = HardwareController(simulasi=False, on_event=on_event)
    try:
        print("=== HARDWARE UNIT TEST (1 BUTTON + BUZZER + OLED) ===")
        print(f"IP Lokal     : {ip}")
        print(f"OLED Aktif   : {'YA' if hw.oled.enabled else 'TIDAK'}")
        print(f"Buzzer Aktif : {'YA' if hw._buzzer is not None else 'TIDAK'}")

        print("\n[1/3] Menguji tampilan OLED...")
        hw.oled.render_message("HARDWARE TEST", f"IP: {ip}", "1 BTN + BUZZER")
        time.sleep(1.2)

        print("[2/3] Menguji melodi Passive Buzzer pada GPIO 18...")
        hw.play_sfx("clear")
        time.sleep(0.8)

        hw.oled.render_hud(
            ip=ip, state="WAIT BTN", gesture="PRESS BTN", score=0, lines=0, fps=42.0
        )

        print("[3/3] Uji Tombol Kontrol (GPIO 17):")
        print("      - Tekan SINGKAT (< 1.5 dtk) -> TOGGLE_PAUSE (Start/Pause)")
        print("      - Tekan TAHAN   (>= 1.5 dtk) -> RESTART")
        print("      Tekan Ctrl+C setelah selesai.\n")

        while True:
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("\nMenghentikan uji & membersihkan GPIO...")
    finally:
        hw.close()
        print("Selesai (GPIO, Buzzer & OLED bersih).")


if __name__ == "__main__":
    main()

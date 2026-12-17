"""GPIO hardware controller (1 control button, 2-pin Active Buzzer, and I2C OLED HUD)."""

import threading
import time
import config
from core.oled_display import OLEDDisplay


class HardwareController:
    def __init__(self, simulasi=False, on_event=None):
        self.simulasi = simulasi
        self._on_event = on_event or (lambda evt, src: None)
        self._lock = threading.Lock()
        self._ctrl_was_held = False

        self.oled = OLEDDisplay(simulasi=simulasi)
        self._btn_ctrl = None
        self._buzzer = None

        if not simulasi:
            self._init_gpio()

    def _init_gpio(self):
        from gpiozero import Button, Buzzer

        if config.ENABLE_BUZZER:
            self._buzzer = Buzzer(config.PIN_BUZZER)
            self._buzzer.off()  # pastikan diam saat startup

        if config.ENABLE_BTN_CTRL:
            # 1 tombol kontrol: singkat = Start/Pause/Resume, tahan 1,5 dtk = Restart
            self._btn_ctrl = Button(
                config.PIN_BTN_CTRL,
                bounce_time=config.BTN_BOUNCE_SEC,
                hold_time=config.BTN_HOLD_SEC,
            )
            self._btn_ctrl.when_pressed = self._handle_ctrl_press
            self._btn_ctrl.when_held = self._handle_ctrl_hold
            self._btn_ctrl.when_released = self._handle_ctrl_release

    # --- Callback tombol (hening, tanpa bunyi buzzer) ---
    def _handle_ctrl_press(self):
        self._ctrl_was_held = False

    def _handle_ctrl_hold(self):
        self._ctrl_was_held = True
        self._on_event("RESTART", "button_hold")

    def _handle_ctrl_release(self):
        if not self._ctrl_was_held:
            self._on_event("TOGGLE_PAUSE", "button_short")

    # --- Feedback aktuator ---
    def flash_ok(self, times=1, on_time=0.08, off_time=0.08):
        """No-op: LED tidak dipakai, status visual tampil di web lokal & OLED."""
        return

    def set_danger(self, active):
        """No-op: indikator danger hanya tampil di web lokal (tanpa bunyi buzzer)."""
        return

    def play_sfx(self, kind, count=1):
        """Putar pola beep khusus LINE_CLEAR (per baris) & GAMEOVER (ritme kalah)."""
        if self._buzzer is None:
            return

        if kind == "clear":
            n = max(1, int(count))
            # 1 beep singkat per baris yang di-clear (misal 2 baris -> 2x beep cepat)
            pulses = [(0.08, 0.07 if i < n - 1 else 0.0) for i in range(n)]
        elif kind == "gameover":
            # Ritme kalah / sad trombone: "tet.. tet.. tet.. teeeeet"
            pulses = [(0.18, 0.12), (0.18, 0.12), (0.18, 0.12), (0.65, 0.0)]
        else:
            return

        def _worker():
            with self._lock:
                try:
                    for on_dur, off_dur in pulses:
                        if self._buzzer is None:
                            break
                        self._buzzer.on()
                        time.sleep(on_dur)
                        if self._buzzer is None:
                            break
                        self._buzzer.off()
                        if off_dur > 0:
                            time.sleep(off_dur)
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def status(self):
        return {
            "oled": self.oled.enabled,
            "btn_ctrl_pressed": bool(self._btn_ctrl.is_pressed)
            if self._btn_ctrl
            else False,
            "buzzer_enabled": self._buzzer is not None,
        }

    def close(self):
        """Kembalikan semua aktuator ke keadaan aman."""
        self.oled.render_message("SHUTDOWN", "System stopped", "GPIO released")
        time.sleep(0.3)
        self.oled.close()
        if self._buzzer is not None:
            self._buzzer.off()
            self._buzzer.close()
            self._buzzer = None
        if self._btn_ctrl is not None:
            self._btn_ctrl.close()

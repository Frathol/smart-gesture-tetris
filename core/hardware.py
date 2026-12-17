"""GPIO hardware controller (2 buttons, PWM buzzer, and I2C OLED HUD — no LEDs)."""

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
        self._btn_drop = None
        self._btn_ctrl = None
        self._buzzer = None

        if not simulasi:
            self._init_gpio()

    def _init_gpio(self):
        from gpiozero import Button, TonalBuzzer

        if config.ENABLE_BUZZER:
            self._buzzer = TonalBuzzer(config.PIN_BUZZER)

        if config.ENABLE_BTN_DROP:
            # Button 1: langsung Hard Drop saat ditekan (zero delay)
            self._btn_drop = Button(
                config.PIN_BTN_DROP, bounce_time=config.BTN_BOUNCE_SEC
            )
            self._btn_drop.when_pressed = self._handle_hard_drop

        if config.ENABLE_BTN_CTRL:
            # Button 2: tekan singkat = Start/Pause, tahan 1,5 dtk = Restart
            self._btn_ctrl = Button(
                config.PIN_BTN_CTRL,
                bounce_time=config.BTN_BOUNCE_SEC,
                hold_time=config.BTN_HOLD_SEC,
            )
            self._btn_ctrl.when_pressed = self._handle_ctrl_press
            self._btn_ctrl.when_held = self._handle_ctrl_hold
            self._btn_ctrl.when_released = self._handle_ctrl_release

    # --- Callback tombol ---
    def _handle_hard_drop(self):
        self._on_event("HARD_DROP", "button1")

    def _handle_ctrl_press(self):
        self._ctrl_was_held = False

    def _handle_ctrl_hold(self):
        self._ctrl_was_held = True
        self.play_sfx("restart")
        self._on_event("RESTART", "button2_hold")

    def _handle_ctrl_release(self):
        if not self._ctrl_was_held:
            self.play_sfx("pause")
            self._on_event("TOGGLE_PAUSE", "button2_short")

    # --- Feedback aktuator ---
    def flash_ok(self, times=1, on_time=0.08, off_time=0.08):
        """No-op: LED tidak dipakai, status visual tampil di web lokal & OLED."""
        return

    def set_danger(self, active):
        """Bunyikan nada peringatan saat tumpukan melewati batas bahaya (>75%)."""
        if active:
            self.play_sfx("danger")

    def play_sfx(self, kind):
        """Putar nada chiptune di thread terpisah jika Passive Buzzer aktif."""
        if self._buzzer is None:
            return
        patterns = {
            "move": [("A4", 0.03)],
            "rotate": [("C5", 0.04)],
            "drop": [("E5", 0.05)],
            "pause": [("D5", 0.06)],
            "restart": [("C5", 0.06), ("G5", 0.08)],
            "clear": [("C5", 0.07), ("E5", 0.07), ("G5", 0.12)],
            "danger": [("A5", 0.07), ("F5", 0.07)],
            "gameover": [("G4", 0.12), ("E4", 0.12), ("C4", 0.25)],
        }
        notes = patterns.get(kind)
        if not notes:
            return

        def _worker():
            with self._lock:
                try:
                    for tone, dur in notes:
                        if self._buzzer is None:
                            break
                        self._buzzer.play(tone)
                        time.sleep(dur)
                    if self._buzzer is not None:
                        self._buzzer.stop()
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def status(self):
        return {
            "oled": self.oled.enabled,
            "btn_drop_pressed": bool(self._btn_drop.is_pressed)
            if self._btn_drop
            else False,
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
            self._buzzer.stop()
            self._buzzer.close()
            self._buzzer = None
        for btn in (self._btn_drop, self._btn_ctrl):
            if btn is not None:
                btn.close()

"""GPIO hardware controller (buttons, LEDs, optional PWM buzzer, and OLED HUD)."""

import threading
import time
import config
from core.oled_display import OLEDDisplay


class HardwareController:
    def __init__(self, simulasi=False, on_event=None):
        self.simulasi = simulasi
        self._on_event = on_event or (lambda evt, src: None)
        self._lock = threading.Lock()
        self._was_held = False

        self.oled = OLEDDisplay(simulasi=simulasi)
        self._btn_drop = None
        self._btn_ctrl = None
        self._led_ok = None
        self._led_warn = None
        self._buzzer = None

        if not simulasi:
            self._init_gpio()

    def _init_gpio(self):
        from gpiozero import Button, LED, TonalBuzzer

        if config.ENABLE_LED_OK:
            self._led_ok = LED(config.PIN_LED_OK)
            self._led_ok.on()  # indikator sistem hidup

        if config.ENABLE_LED_WARN:
            self._led_warn = LED(config.PIN_LED_WARN)
            self._led_warn.off()

        if config.ENABLE_BUZZER:
            self._buzzer = TonalBuzzer(config.PIN_BUZZER)

        if config.ENABLE_BTN_DROP:
            if config.ENABLE_BTN_CTRL:
                # Mode 2 tombol: Button 1 langsung Hard Drop saat ditekan (zero delay)
                self._btn_drop = Button(
                    config.PIN_BTN_DROP, bounce_time=config.BTN_BOUNCE_SEC
                )
                self._btn_drop.when_pressed = self._handle_hard_drop
            else:
                # Mode 1 tombol: tekan singkat = HARD_DROP, tahan 1,5 dtk = TOGGLE_PAUSE
                self._btn_drop = Button(
                    config.PIN_BTN_DROP,
                    bounce_time=config.BTN_BOUNCE_SEC,
                    hold_time=config.BTN_HOLD_SEC,
                )
                self._btn_drop.when_pressed = self._handle_single_btn_press
                self._btn_drop.when_held = self._handle_single_btn_hold
                self._btn_drop.when_released = self._handle_single_btn_release

        if config.ENABLE_BTN_CTRL:
            self._btn_ctrl = Button(
                config.PIN_BTN_CTRL, bounce_time=config.BTN_BOUNCE_SEC
            )
            self._btn_ctrl.when_pressed = self._handle_toggle_pause

    # --- Callback tombol ---
    def _handle_hard_drop(self):
        self.flash_ok()
        self._on_event("HARD_DROP", "button1")

    def _handle_toggle_pause(self):
        self.flash_ok(times=2)
        self._on_event("TOGGLE_PAUSE", "button2")

    def _handle_single_btn_press(self):
        self._was_held = False

    def _handle_single_btn_hold(self):
        self._was_held = True
        self.flash_ok(times=2)
        self._on_event("TOGGLE_PAUSE", "button1_hold")

    def _handle_single_btn_release(self):
        if not self._was_held:
            self.flash_ok(times=1)
            self._on_event("HARD_DROP", "button1_short")

    # --- Feedback aktuator ---
    def flash_ok(self, times=1, on_time=0.08, off_time=0.08):
        """Kedipkan LED status non-blocking agar tidak menahan thread lain."""
        if self._led_ok is not None:
            self._led_ok.blink(
                on_time=on_time, off_time=off_time, n=times, background=True
            )

    def set_danger(self, active):
        """Tandai kondisi bahaya (tumpukan >75%)."""
        if self._led_warn is not None:
            if active:
                self._led_warn.blink(on_time=0.2, off_time=0.2, background=True)
            else:
                self._led_warn.off()
        elif self._led_ok is not None:
            # Fallback sementara saat baru ada 1 LED: berkedip cepat saat danger
            if active:
                self._led_ok.blink(on_time=0.15, off_time=0.15, background=True)
            else:
                self._led_ok.on()

    def play_sfx(self, kind):
        """Putar nada chiptune di thread terpisah jika Passive Buzzer sudah aktif."""
        if self._buzzer is None:
            return
        patterns = {
            "move": [("A4", 0.04)],
            "rotate": [("C5", 0.05)],
            "drop": [("E5", 0.06)],
            "clear": [("C5", 0.07), ("E5", 0.07), ("G5", 0.12)],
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
            "led_ok": bool(self._led_ok.is_lit) if self._led_ok else False,
            "led_warn": bool(self._led_warn.is_lit) if self._led_warn else False,
            "buzzer_enabled": self._buzzer is not None,
        }

    def close(self):
        """Kembalikan semua aktuator ke keadaan aman."""
        self.oled.render_message("SHUTDOWN", "System stopped", "GPIO released")
        time.sleep(0.3)
        self.oled.close()
        for dev in (self._led_ok, self._led_warn):
            if dev is not None:
                dev.off()
                dev.close()
        if self._buzzer is not None:
            self._buzzer.stop()
            self._buzzer.close()
            self._buzzer = None
        for btn in (self._btn_drop, self._btn_ctrl):
            if btn is not None:
                btn.close()

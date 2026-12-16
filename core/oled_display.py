"""Thread-safe local HUD driver for 0.96" I2C OLED (SSD1306 / SH1106)."""

import threading
import config


class OLEDDisplay:
    def __init__(self, simulasi=False):
        self.enabled = False
        self._lock = threading.Lock()
        self._device = None
        self._font = None

        if simulasi or not config.ENABLE_OLED:
            return

        try:
            from luma.core.interface.serial import i2c
            from luma.oled.device import sh1106, ssd1306
            from PIL import ImageFont

            serial = i2c(port=config.OLED_I2C_PORT, address=config.OLED_I2C_ADDR)
            driver_cls = sh1106 if config.OLED_DRIVER.lower() == "sh1106" else ssd1306
            self._device = driver_cls(serial, width=128, height=64)
            self._font = ImageFont.load_default()
            self.enabled = True
        except Exception as err:
            print(f"[OLED] Tidak aktif (fallback tanpa layar): {err}")

    def render_hud(self, ip="-", state="READY", gesture="-", score=0, lines=0, fps=0.0):
        """Gambar 4 baris status konsol ke OLED 128x64."""
        if not self.enabled or self._device is None:
            return

        from luma.core.render import canvas

        with self._lock:
            try:
                with canvas(self._device) as draw:
                    # Header bar
                    draw.rectangle((0, 0, 127, 13), fill="white")
                    draw.text(
                        (3, 2), f"TETRIS {ip[:15]}", fill="black", font=self._font
                    )

                    # Isi telemetri
                    draw.text(
                        (2, 18), f"STATE : {state[:12]}", fill="white", font=self._font
                    )
                    draw.text(
                        (2, 31),
                        f"GEST  : {gesture[:12]}",
                        fill="white",
                        font=self._font,
                    )
                    draw.text(
                        (2, 44),
                        f"SCORE : {score:05d} LN:{lines:02d}",
                        fill="white",
                        font=self._font,
                    )
                    draw.text(
                        (2, 55),
                        f"VISION: {fps:4.1f} FPS",
                        fill="white",
                        font=self._font,
                    )
            except Exception as err:
                print(f"[OLED] Gagal render: {err}")

    def render_message(self, title, line1="", line2=""):
        """Tampilkan pesan singkat (startup, uji hardware, atau shutdown)."""
        if not self.enabled or self._device is None:
            return

        from luma.core.render import canvas

        with self._lock:
            try:
                with canvas(self._device) as draw:
                    draw.rectangle((0, 0, 127, 14), fill="white")
                    draw.text((4, 3), title[:20], fill="black", font=self._font)
                    draw.text((4, 24), line1[:20], fill="white", font=self._font)
                    draw.text((4, 40), line2[:20], fill="white", font=self._font)
            except Exception as err:
                print(f"[OLED] Gagal render pesan: {err}")

    def close(self):
        if not self.enabled or self._device is None:
            return
        with self._lock:
            try:
                self._device.clear()
                self._device.cleanup()
            except Exception:
                pass
            self.enabled = False

"""Central configuration for pins (BCM), CSI camera, OLED, feature flags, and paths."""

# Feature Flags (ubah ke True nanti saat komponen tambahan sudah dipasang)
ENABLE_OLED = True
ENABLE_BTN_DROP = True
ENABLE_BTN_CTRL = (
    False  # False = Button 1 otomatis aktif mode ganda (short=Drop, hold=Pause)
)
ENABLE_LED_OK = True
ENABLE_LED_WARN = False
ENABLE_BUZZER = False

# GPIO Pin Mapping (BCM)
PIN_BTN_DROP = 17  # Physical Pin 11 - Hard Drop (dan Hold = Pause jika 1 tombol)
PIN_BTN_CTRL = 27  # Physical Pin 13 - Start / Pause / Reset (cadangan)
PIN_BUZZER = 18  # Physical Pin 12 - Passive Buzzer PWM (cadangan)
PIN_LED_OK = 22  # Physical Pin 15 - Status LED
PIN_LED_WARN = 23  # Physical Pin 16 - Danger LED (cadangan)

# Button Timing
BTN_BOUNCE_SEC = 0.05
BTN_HOLD_SEC = 1.5  # Tahan 1,5 detik pada mode 1 tombol -> TOGGLE_PAUSE

# OLED I2C Configuration
OLED_I2C_PORT = 1
OLED_I2C_ADDR = 0x3C  # Ubah ke 0x3D jika hasil i2cdetect -y 1 menunjukkan 3d
OLED_DRIVER = "ssd1306"  # Ubah ke "sh1106" jika tampilan bergeser/bergaris (OLED 1.3")

# Camera & Vision Settings (Pi 5 CSI via Picamera2 + OpenCV DNN ONNX)
CAMERA_NUM = 0
FRAME_WIDTH = 320
FRAME_HEIGHT = 240
PALM_MODEL_PATH = "models/palm_detection_mediapipe_2023feb.onnx"
HANDPOSE_MODEL_PATH = "models/handpose_estimation_mediapipe_2023feb.onnx"
GESTURE_COOLDOWN_SEC = 0.45
MIN_DETECTION_CONF = 0.35
MIN_TRACKING_CONF = 0.50
# Orientasi frame kamera (ubah CAMERA_FLIP_V = True jika gambar kamera terbalik atas-bawah)
CAMERA_FLIP_H = True  # Mode cermin agar gerakan kiri/kanan terasa natural
CAMERA_FLIP_V = False

# Debounce & cooldown per aksi (detik) agar 1 gestur tidak memicu input ganda liar
GESTURE_STABLE_FRAMES = (
    2  # Minimal 2 frame berturut-turut identik sebelum menembak event
)
ACTION_COOLDOWN_SEC = {
    "LEFT": 0.35,
    "RIGHT": 0.35,
    "ROTATE": 0.55,
    "SOFT_DROP": 0.18,
}

# Server & Logging
HOST = "0.0.0.0"
PORT = 5000
SESSION_LOG_PATH = "logs/session_log.csv"
INFERENCE_LOG_PATH = "logs/inference_log.csv"

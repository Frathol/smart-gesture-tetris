"""Central configuration for pins (BCM), CSI camera, OLED, feature flags, and paths."""

# Feature Flags (Full Hardware tanpa LED)
ENABLE_OLED = True
ENABLE_BTN_DROP = True
ENABLE_BTN_CTRL = True
ENABLE_BUZZER = True

# GPIO Pin Mapping (BCM)
PIN_BTN_DROP = 17  # Physical Pin 11 - Hard Drop (instan)
PIN_BTN_CTRL = 27  # Physical Pin 13 - Short: Start/Pause | Hold 1.5s: Restart
PIN_BUZZER = 18  # Physical Pin 12 - Passive Buzzer (PWM)

# Button Timing
BTN_BOUNCE_SEC = 0.05
BTN_HOLD_SEC = 1.5  # Tahan 1,5 detik pada Button 2 -> RESTART

# OLED I2C Configuration
OLED_I2C_PORT = 1
OLED_I2C_ADDR = 0x3C
OLED_DRIVER = "ssd1306"

# Camera & Vision Settings (Pi 5 CSI via Picamera2 + OpenCV DNN ONNX)
CAMERA_NUM = 0
FRAME_WIDTH = 320
FRAME_HEIGHT = 240
PALM_MODEL_PATH = "models/palm_detection_mediapipe_2023feb.onnx"
HANDPOSE_MODEL_PATH = "models/handpose_estimation_mediapipe_2023feb.onnx"
GESTURE_COOLDOWN_SEC = 0.45
MIN_DETECTION_CONF = 0.35
MIN_TRACKING_CONF = 0.50

# Orientasi frame kamera
CAMERA_FLIP_H = True
CAMERA_FLIP_V = False

# Debounce & cooldown per aksi (detik)
GESTURE_STABLE_FRAMES = 2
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

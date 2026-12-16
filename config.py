"""Central configuration for pins (BCM), CSI camera, gesture timing, and paths."""

# GPIO Pin Mapping (BCM)
PIN_BTN_DROP = 17  # Physical Pin 11 - Hard Drop
PIN_BTN_CTRL = 27  # Physical Pin 13 - Start / Pause / Reset
PIN_BUZZER = 18  # Physical Pin 12 - Passive Buzzer (PWM)
PIN_LED_OK = 22  # Physical Pin 15 - Green LED
PIN_LED_WARN = 23  # Physical Pin 16 - Red LED

# Camera & Vision Settings (Pi 5 CSI via Picamera2)
CAMERA_NUM = 0  # 0 = CAM/DISP 0, 1 = CAM/DISP 1
FRAME_WIDTH = 320  # Resolusi ringan agar FPS tinggi & latensi rendah
FRAME_HEIGHT = 240
GESTURE_COOLDOWN_SEC = 0.45
MIN_DETECTION_CONF = 0.65
MIN_TRACKING_CONF = 0.55
PALM_MODEL_PATH = "models/palm_detection_mediapipe_2023feb.onnx"
HANDPOSE_MODEL_PATH = "models/handpose_estimation_mediapipe_2023feb.onnx"


# Server & Logging
HOST = "0.0.0.0"
PORT = 5000
SESSION_LOG_PATH = "logs/session_log.csv"
INFERENCE_LOG_PATH = "logs/inference_log.csv"

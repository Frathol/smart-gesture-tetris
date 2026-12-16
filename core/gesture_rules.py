"""Geometric hand-landmark classifier (rotation-tolerant) & debouncer for Tetris."""

import math
import time
import config

# Koneksi 21 landmark tangan untuk menggambar kerangka (skeleton) di feed video
HAND_CONNECTIONS = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),  # Ibu jari
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),  # Telunjuk
    (5, 9),
    (9, 10),
    (10, 11),
    (11, 12),  # Jari tengah
    (9, 13),
    (13, 14),
    (14, 15),
    (15, 16),  # Jari manis
    (13, 17),
    (17, 18),
    (18, 19),
    (19, 20),  # Kelingking
    (0, 17),  # Pangkal telapak
)

# Indeks (MCP, PIP, TIP) untuk 4 jari utama
FINGER_JOINTS = (
    (5, 6, 8),  # Telunjuk (Index)
    (9, 10, 12),  # Tengah (Middle)
    (13, 14, 16),  # Manis (Ring)
    (17, 18, 20),  # Kelingking (Pinky)
)


def _dist(p1, p2):
    return math.hypot(float(p1[0] - p2[0]), float(p1[1] - p2[1]))


def parse_handpose_output(hand_res):
    """
    Ekstrak bbox, 21 landmark piksel (x, y, z), handedness, dan confidence
    dari array output MPHandPose berdimensi 132.
    """
    arr = hand_res.reshape(-1)
    bbox = arr[0:4].astype(int)
    landmarks = arr[4:67].reshape(21, 3)
    handedness = "Right" if arr[130] >= 0.5 else "Left"
    confidence = float(arr[131])
    return bbox, landmarks, handedness, confidence


def classify_landmarks(landmarks):
    """
    Klasifikasikan 21 titik sendi menjadi aksi Tetris.
    Mengembalikan tuple: (action, finger_pattern)
    """
    wrist = landmarks[0]
    palm_len = _dist(wrist, landmarks[9])
    if palm_len < 1e-3:
        return "NONE", (0, 0, 0, 0)

    states = []
    for mcp_i, pip_i, tip_i in FINGER_JOINTS:
        d_tip_wrist = _dist(landmarks[tip_i], wrist)
        d_pip_wrist = _dist(landmarks[pip_i], wrist)
        d_tip_mcp = _dist(landmarks[tip_i], landmarks[mcp_i])
        d_pip_mcp = _dist(landmarks[pip_i], landmarks[mcp_i])

        # Jari dianggap terangkat bila ujung jauh lebih panjang dari sendi tengah
        # extended = (d_tip_wrist > d_pip_wrist * 1.12) and (d_tip_mcp > d_pip_mcp * 1.10)
        extended = (d_tip_wrist > d_pip_wrist * 1.08) and (d_tip_mcp > d_pip_mcp * 1.05)
        states.append(1 if extended else 0)

    pattern = tuple(states)
    if pattern == (1, 0, 0, 0):
        return "LEFT", pattern
    if pattern == (1, 1, 0, 0):
        return "RIGHT", pattern
    if pattern in ((1, 1, 1, 1), (1, 1, 1, 0)):
        return "ROTATE", pattern
    if pattern == (0, 0, 0, 0):
        return "SOFT_DROP", pattern
    return "NONE", pattern


class GestureDebouncer:
    """Filter stabilitas frame + cooldown per aksi agar kontrol Tetris presisi."""

    def __init__(self, stable_frames=None, cooldowns=None):
        self.stable_frames = stable_frames or config.GESTURE_STABLE_FRAMES
        self.cooldowns = cooldowns or config.ACTION_COOLDOWN_SEC
        self._candidate = "NONE"
        self._streak = 0
        self._last_fire = {}

    def update(self, raw_action):
        """
        Terima hasil klasifikasi mentah tiap frame.
        Mengembalikan nama aksi saat valid dipicu, atau None bila ditahan cooldown/debounce.
        """
        if raw_action == "NONE":
            self._candidate = "NONE"
            self._streak = 0
            return None

        if raw_action == self._candidate:
            self._streak += 1
        else:
            self._candidate = raw_action
            self._streak = 1

        if self._streak < self.stable_frames:
            return None

        now = time.monotonic()
        cd = self.cooldowns.get(raw_action, config.GESTURE_COOLDOWN_SEC)
        if (now - self._last_fire.get(raw_action, 0.0)) >= cd:
            self._last_fire[raw_action] = now
            return raw_action
        return None

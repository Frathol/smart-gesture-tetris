"""Thread-safe CSV data logger for gameplay sessions and offline ML inference."""

import csv
import os
import threading
from datetime import datetime
import config


class DataLogger:
    def __init__(
        self,
        session_path=config.SESSION_LOG_PATH,
        inference_path=config.INFERENCE_LOG_PATH,
    ):
        self.session_path = session_path
        self.inference_path = inference_path
        self._lock = threading.Lock()

        for path in (self.session_path, self.inference_path):
            parent = os.path.dirname(path)
            if parent:
                os.makedirs(parent, exist_ok=True)

        self._ensure_header(
            self.session_path,
            ["Timestamp", "Event", "Source", "Score", "Lines", "Level", "CPU_Temp_C"],
        )
        self._ensure_header(
            self.inference_path,
            [
                "Timestamp",
                "Expected",
                "Predicted",
                "Correct",
                "Confidence",
                "Latency_ms",
                "FPS",
            ],
        )

    def _ensure_header(self, path, header):
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            with open(path, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(header)

    def log_session(self, event, source, score=0, lines=0, level=1, cpu_temp=None):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        row = [
            ts,
            event,
            source,
            score,
            lines,
            level,
            "" if cpu_temp is None else round(cpu_temp, 1),
        ]
        with self._lock:
            with open(self.session_path, "a", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(row)

    def log_inference(self, expected, predicted, correct, confidence, latency_ms, fps):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        row = [
            ts,
            expected,
            predicted,
            int(bool(correct)),
            round(float(confidence), 3),
            round(float(latency_ms), 2),
            round(float(fps), 1),
        ]
        with self._lock:
            with open(self.inference_path, "a", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(row)

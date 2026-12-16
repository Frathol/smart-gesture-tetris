"""
app.py - Main Flask Server for Smart Gesture Tetris Console.

Menghubungkan VisionEngine (ONNX), HardwareController (GPIO/OLED), DataLogger (CSV),
dan browser (HTML5 Canvas Tetris) melalui MJPEG + Server-Sent Events (SSE).

Jalankan di Raspberry Pi 5:
    python3 app.py
Jalankan mode simulasi di laptop (tanpa GPIO/OLED):
    python3 app.py --simulasi
"""

import argparse
import json
import os
import queue
import socket
import threading
import time

from flask import Flask, Response, jsonify, render_template, request, send_file

import config
from core.hardware import HardwareController
from core.logger import DataLogger
from core.vision import VisionEngine, read_cpu_temp


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class EventBus:
    """Pub/Sub sederhana berbasis Queue agar banyak browser bisa menerima SSE serentak."""

    def __init__(self):
        self._lock = threading.Lock()
        self._clients = set()

    def subscribe(self):
        q = queue.Queue(maxsize=32)
        with self._lock:
            self._clients.add(q)
        return q

    def unsubscribe(self, q):
        with self._lock:
            self._clients.discard(q)

    def publish(self, payload):
        with self._lock:
            targets = list(self._clients)
        for q in targets:
            try:
                q.put_nowait(payload)
            except queue.Full:
                try:
                    q.get_nowait()
                    q.put_nowait(payload)
                except queue.Empty:
                    pass


app = Flask(__name__)
event_bus = EventBus()
state_lock = threading.Lock()

vision = None
hw = None
logger = None
server_ip = "127.0.0.1"
running = True

game_state = {
    "status": "READY",  # READY | PLAYING | PAUSED | GAMEOVER
    "score": 0,
    "lines": 0,
    "level": 1,
    "danger": False,
    "last_input": "-",
    "last_source": "-",
}


# ---------------------------------------------------------------------------
# Callback dari Vision Thread & GPIO Hardware Thread
# ---------------------------------------------------------------------------
def on_vision_action(action, info):
    with state_lock:
        game_state["last_input"] = action
        game_state["last_source"] = "camera"
        score = game_state["score"]
        lines = game_state["lines"]
        level = game_state["level"]

    event_bus.publish(
        {
            "action": action,
            "source": "camera",
            "confidence": round(float(info.get("confidence", 0.0)), 2),
            "ts": round(time.time(), 3),
        }
    )

    if hw is not None:
        hw.play_sfx("rotate" if action == "ROTATE" else "move")
    if logger is not None:
        logger.log_session(action, "camera", score, lines, level, read_cpu_temp())


def on_hardware_event(action, source):
    with state_lock:
        game_state["last_input"] = action
        game_state["last_source"] = source
        score = game_state["score"]
        lines = game_state["lines"]
        level = game_state["level"]

    event_bus.publish({"action": action, "source": source, "ts": round(time.time(), 3)})

    if hw is not None and action == "HARD_DROP":
        hw.play_sfx("drop")
    if logger is not None:
        logger.log_session(action, source, score, lines, level, read_cpu_temp())


# ---------------------------------------------------------------------------
# Thread Pembaru OLED HUD (hemat bus I2C, hanya render saat ada perubahan)
# ---------------------------------------------------------------------------
def oled_updater_loop():
    last_snapshot = None
    while running:
        time.sleep(0.4)
        if hw is None or not hw.oled.enabled:
            continue
        tel = (
            vision.get_telemetry()
            if vision is not None
            else {"fps": 0.0, "raw_gesture": "-"}
        )
        with state_lock:
            st = game_state["status"]
            sc = game_state["score"]
            ln = game_state["lines"]
            last_in = game_state["last_input"]

        gest_text = (
            tel["raw_gesture"] if tel.get("raw_gesture", "NONE") != "NONE" else last_in
        )
        fps_rounded = round(float(tel.get("fps", 0.0)), 1)
        snapshot = (st, gest_text, sc, ln, fps_rounded)
        if snapshot != last_snapshot:
            hw.oled.render_hud(
                ip=server_ip,
                state=st,
                gesture=gest_text,
                score=sc,
                lines=ln,
                fps=fps_rounded,
            )
            last_snapshot = snapshot


# ---------------------------------------------------------------------------
# Rute Halaman, Video MJPEG, SSE Events, Telemetri & Kontrol Game
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html", server_ip=server_ip, port=config.PORT)


@app.route("/video_feed")
def video_feed():
    def generate():
        while running:
            jpeg = vision.get_jpeg() if vision is not None else None
            if jpeg is None:
                time.sleep(0.05)
                continue
            yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n")
            time.sleep(0.035)  # ~28 FPS max stream ke browser agar CPU tetap adem

    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/events")
def api_events():
    def stream():
        q = event_bus.subscribe()
        try:
            yield "event: connected\ndata: {}\n\n"
            while running:
                try:
                    msg = q.get(timeout=15.0)
                    yield f"data: {json.dumps(msg)}\n\n"
                except queue.Empty:
                    yield ": ping\n\n"
        finally:
            event_bus.unsubscribe(q)

    return Response(
        stream(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.route("/api/telemetry")
def api_telemetry():
    tel = vision.get_telemetry() if vision is not None else {}
    hw_stat = hw.status() if hw is not None else {}
    with state_lock:
        gs = dict(game_state)
    return jsonify(
        {
            "ip": server_ip,
            "vision": tel,
            "hardware": hw_stat,
            "game": gs,
        }
    )


@app.route("/api/game_state", methods=["POST"])
def api_game_state():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON payload tidak valid"}), 400

    event = str(data.get("event", "SYNC")).upper()
    status = str(data.get("status", "PLAYING")).upper()
    score = int(data.get("score", 0))
    lines = int(data.get("lines", 0))
    level = int(data.get("level", 1))
    danger = bool(data.get("danger", False))

    with state_lock:
        prev_danger = game_state["danger"]
        game_state["status"] = status
        game_state["score"] = score
        game_state["lines"] = lines
        game_state["level"] = level
        game_state["danger"] = danger

    if hw is not None:
        if danger != prev_danger:
            hw.set_danger(danger)
        if event == "LINE_CLEAR":
            hw.flash_ok(times=2, on_time=0.07, off_time=0.07)
            hw.play_sfx("clear")
        elif event == "GAMEOVER":
            hw.set_danger(True)
            hw.play_sfx("gameover")
        elif event in ("START", "RESTART"):
            hw.set_danger(False)
            hw.flash_ok(times=1)

    if logger is not None and event in (
        "START",
        "PAUSE",
        "RESUME",
        "LINE_CLEAR",
        "DANGER_ON",
        "DANGER_OFF",
        "GAMEOVER",
    ):
        logger.log_session(event, "web", score, lines, level, read_cpu_temp())

    return jsonify({"ok": True})


@app.route("/unduh/<jenis>")
def unduh_csv(jenis):
    peta = {
        "session": config.SESSION_LOG_PATH,
        "inference": config.INFERENCE_LOG_PATH,
    }
    path = peta.get(jenis)
    if path is None or not os.path.exists(path):
        return jsonify({"error": "berkas log tidak ditemukan"}), 404
    return send_file(
        os.path.abspath(path),
        as_attachment=True,
        download_name=os.path.basename(path),
        mimetype="text/csv",
    )


def main():
    global vision, hw, logger, server_ip, running

    parser = argparse.ArgumentParser(description="Smart Gesture Tetris Console Server")
    parser.add_argument(
        "--simulasi", action="store_true", help="Mode laptop tanpa GPIO/OLED/CSI"
    )
    parser.add_argument("--port", type=int, default=config.PORT)
    args = parser.parse_args()

    server_ip = get_local_ip()
    logger = DataLogger()
    hw = HardwareController(simulasi=args.simulasi, on_event=on_hardware_event)
    vision = VisionEngine(simulasi=args.simulasi, on_action=on_vision_action)

    hw.oled.render_message("STARTING...", f"IP: {server_ip}", f"Port: {args.port}")
    logger.log_session("SYSTEM_START", "server", 0, 0, 1, read_cpu_temp())

    vision.start()
    threading.Thread(target=oled_updater_loop, daemon=True).start()

    print(f"\nSmart Gesture Tetris Console aktif di: http://{server_ip}:{args.port}/")
    print(
        f"Mode simulasi : {'YA' if args.simulasi else 'TIDAK (Raspberry Pi Hardware)'}"
    )
    print("Tekan Ctrl+C untuk berhenti dan membersihkan GPIO/kamera.\n")

    try:
        app.run(
            host=config.HOST,
            port=args.port,
            debug=False,
            use_reloader=False,
            threaded=True,
        )
    except KeyboardInterrupt:
        pass
    finally:
        running = False
        print("\nMenghentikan sistem & melepaskan perangkat keras...")
        if logger is not None:
            with state_lock:
                logger.log_session(
                    "SYSTEM_STOP",
                    "server",
                    game_state["score"],
                    game_state["lines"],
                    game_state["level"],
                    read_cpu_temp(),
                )
        if vision is not None:
            vision.stop()
        if hw is not None:
            hw.close()
        print("Shutdown bersih selesai.")


if __name__ == "__main__":
    main()

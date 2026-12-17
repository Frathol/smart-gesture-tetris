"""
scripts/plot_logs.py - Visualisasi Data Log untuk Dokumentasi LK UAS.

Menghasilkan 2 figur 300 DPI di docs/assets/:
  1. fig1_inference_benchmark.png : Distribusi latensi ONNX & akurasi/confusion matrix
  2. fig2_session_telemetry.png   : Progresi skor, distribusi input, & suhu CPU Pi 5

Cara pakai:
    python3 scripts/plot_logs.py
    python3 scripts/plot_logs.py --session logs/session_log.csv --inference logs/inference_log.csv
"""

import argparse
import csv
import os
from collections import Counter
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


# ---------------------------------------------------------------------------
# Utilitas Pembacaan CSV Fleksibel
# ---------------------------------------------------------------------------
def read_csv_rows(path):
    if not path or not os.path.exists(path):
        return []
    with open(path, mode="r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = []
        for row in reader:
            cleaned = {
                k.strip().lower(): (v.strip() if isinstance(v, str) else v)
                for k, v in row.items()
                if k is not None
            }
            if any(cleaned.values()):
                rows.append(cleaned)
        return rows


def pick(row, candidates, default=""):
    for key in candidates:
        if key in row and row[key] not in ("", None):
            return row[key]
    return default


def to_float(val, default=None):
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def parse_elapsed_seconds(rows):
    """Konversi kolom timestamp (ISO-8601 atau epoch) ke detik relatif (t - t0)."""
    stamps = []
    for row in rows:
        raw = pick(row, ("timestamp", "time", "ts", "datetime"))
        if not raw:
            stamps.append(None)
            continue
        fval = to_float(raw)
        if fval is not None:
            stamps.append(fval)
            continue
        parsed = None
        for fmt in (
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%d %H:%M:%S",
            "%H:%M:%S",
        ):
            try:
                parsed = datetime.strptime(raw.replace("Z", ""), fmt).timestamp()
                break
            except ValueError:
                continue
        stamps.append(parsed)

    valid = [t for t in stamps if t is not None]
    if len(valid) < 2:
        return np.arange(len(rows), dtype=float), "Indeks Event"

    t0 = valid[0]
    elapsed = []
    last = 0.0
    for t in stamps:
        if t is not None:
            last = max(0.0, t - t0)
        elapsed.append(last)
    return np.array(elapsed, dtype=float), "Waktu Sesi (detik)"


def setup_style():
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "#f8fafc",
            "axes.edgecolor": "#cbd5e1",
            "axes.grid": True,
            "grid.color": "#e2e8f0",
            "grid.linestyle": "--",
            "grid.linewidth": 0.7,
            "font.size": 9.5,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
        }
    )


# ---------------------------------------------------------------------------
# Grafik 1: Performa Inferensi ONNX (inference_log.csv)
# ---------------------------------------------------------------------------
def plot_inference_log(rows, out_path):
    latencies = []
    gt_list = []
    pred_list = []
    confs = []

    for r in rows:
        lat = to_float(pick(r, ("latency_ms", "infer_ms", "inference_ms", "duration_ms")))
        if lat is not None and lat > 0:
            latencies.append(lat)

        gt = pick(r, ("ground_truth", "expected", "target", "true_label", "label")).upper()
        pred = pick(r, ("predicted", "pred", "gesture", "detected", "action")).upper()
        if gt and pred:
            gt_list.append(gt)
            pred_list.append(pred)
        elif pred:
            pred_list.append(pred)

        c = to_float(pick(r, ("confidence", "conf", "score")))
        if c is not None:
            confs.append(c)

    if not latencies and not pred_list:
        print("[SKIP] inference_log.csv kosong atau format kolom tidak dikenali.")
        return

    lat_arr = np.array(latencies, dtype=float) if latencies else np.array([])
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.8), dpi=300)
    fig.suptitle(
        "Evaluasi Performa Edge-AI Vision Pipeline (OpenCV DNN ONNX pada Raspberry Pi 5)",
        fontsize=12.5,
        fontweight="bold",
        y=0.98,
    )

    # --- Panel A: Distribusi Latensi Inferensi ---
    ax0 = axes[0]
    if lat_arr.size > 0:
        mean_lat = float(np.mean(lat_arr))
        p95_lat = float(np.percentile(lat_arr, 95))
        fps_est = 1000.0 / mean_lat if mean_lat > 0 else 0.0

        bins = min(25, max(8, int(np.sqrt(lat_arr.size))))
        ax0.hist(lat_arr, bins=bins, color="#0284c7", alpha=0.82, edgecolor="white")
        ax0.axvline(mean_lat, color="#dc2626", linestyle="--", linewidth=1.8, label=f"Mean: {mean_lat:.1f} ms")
        ax0.axvline(p95_lat, color="#d97706", linestyle=":", linewidth=1.8, label=f"P95: {p95_lat:.1f} ms")
        ax0.set_title("Distribusi Latensi Inferensi per Frame")
        ax0.set_xlabel("Latensi Inferensi (ms)")
        ax0.set_ylabel("Jumlah Sampel Frame")
        ax0.legend(loc="upper right", frameon=True)

        summary = (
            f"N = {lat_arr.size} frame\n"
            f"Min / Max = {lat_arr.min():.1f} / {lat_arr.max():.1f} ms\n"
            f"Est. Throughput = {fps_est:.1f} FPS"
        )
        ax0.text(
            0.97,
            0.70,
            summary,
            transform=ax0.transAxes,
            ha="right",
            va="top",
            fontsize=8.5,
            bbox=dict(boxstyle="round,pad=0.4", facecolor="white", edgecolor="#94a3b8"),
        )
    else:
        ax0.text(0.5, 0.5, "Kolom latency_ms tidak tersedia", ha="center", va="center")
        ax0.set_title("Distribusi Latensi Inferensi")

    # --- Panel B: Akurasi per Kelas / Confusion Matrix ---
    ax1 = axes[1]
    if gt_list and len(gt_list) == len(pred_list):
        preferred_order = ["LEFT", "RIGHT", "ROTATE", "SOFT_DROP", "NONE"]
        present = set(gt_list) | set(pred_list)
        classes = [c for c in preferred_order if c in present] + sorted(
            c for c in present if c not in preferred_order
        )
        idx = {c: i for i, c in enumerate(classes)}
        cm = np.zeros((len(classes), len(classes)), dtype=int)
        for g, p in zip(gt_list, pred_list):
            cm[idx[g], idx[p]] += 1

        total = len(gt_list)
        correct = sum(1 for g, p in zip(gt_list, pred_list) if g == p)
        acc = (correct / total * 100.0) if total else 0.0

        im = ax1.imshow(cm, interpolation="nearest", cmap="Blues")
        ax1.grid(False)
        ax1.set_title(f"Confusion Matrix Klasifikasi Gestur (Akurasi: {acc:.2f}%)")
        ax1.set_xticks(range(len(classes)))
        ax1.set_yticks(range(len(classes)))
        ax1.set_xticklabels(classes, rotation=25, ha="right")
        ax1.set_yticklabels(classes)
        ax1.set_xlabel("Prediksi Sistem")
        ax1.set_ylabel("Gestur Aktual (Ground Truth)")

        thresh = cm.max() / 2.0 if cm.max() > 0 else 0
        for r in range(cm.shape[0]):
            for c in range(cm.shape[1]):
                val = cm[r, c]
                ax1.text(
                    c,
                    r,
                    str(val),
                    ha="center",
                    va="center",
                    fontweight="bold" if r == c else "normal",
                    color="white" if val > thresh else "#0f172a",
                )
        fig.colorbar(im, ax=ax1, fraction=0.046, pad=0.04)
    else:
        counts = Counter(pred_list)
        labels = list(counts.keys())
        values = [counts[k] for k in labels]
        bars = ax1.bar(labels, values, color="#10b981", edgecolor="white")
        ax1.set_title("Distribusi Gestur Terdeteksi")
        ax1.set_xlabel("Kelas Gestur")
        ax1.set_ylabel("Frekuensi Deteksi")
        for bar, val in zip(bars, values):
            ax1.text(bar.get_x() + bar.get_width() / 2, val + 0.5, str(val), ha="center", va="bottom", fontsize=8.5)

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(out_path, dpi=300)
    plt.close(fig)

    # Ringkasan stdout untuk tabel LK UAS
    print("\n=== RINGKASAN INFERENCE LOG ===")
    print(f"Total baris       : {len(rows)}")
    if lat_arr.size > 0:
        print(
            f"Latensi (ms)      : mean={lat_arr.mean():.2f}, median={np.median(lat_arr):.2f}, "
            f"p95={np.percentile(lat_arr, 95):.2f}, min={lat_arr.min():.2f}, max={lat_arr.max():.2f}"
        )
        print(f"Estimasi FPS      : {1000.0 / lat_arr.mean():.2f} FPS")
    if gt_list:
        acc = sum(1 for g, p in zip(gt_list, pred_list) if g == p) / len(gt_list) * 100.0
        print(f"Akurasi total     : {acc:.2f}% ({sum(g == p for g, p in zip(gt_list, pred_list))}/{len(gt_list)})")
        for cls in sorted(set(gt_list)):
            n_cls = sum(1 for g in gt_list if g == cls)
            ok_cls = sum(1 for g, p in zip(gt_list, pred_list) if g == cls and g == p)
            print(f"  - {cls:10s}   : {ok_cls}/{n_cls} ({ok_cls / n_cls * 100.0:.1f}%)")
    if confs:
        print(f"Confidence mean   : {np.mean(confs):.3f}")
    print(f"Grafik tersimpan  : {out_path}")


# ---------------------------------------------------------------------------
# Grafik 2: Telemetri Sesi Bermain & Suhu CPU (session_log.csv)
# ---------------------------------------------------------------------------
def plot_session_log(rows, out_path):
    if not rows:
        print("[SKIP] session_log.csv kosong.")
        return

    elapsed, x_label = parse_elapsed_seconds(rows)
    events = [pick(r, ("event", "action", "cmd"), "-").upper() for r in rows]
    sources = [pick(r, ("source", "src"), "-").lower() for r in rows]
    scores = [to_float(pick(r, ("score",)), 0.0) or 0.0 for r in rows]
    lines = [to_float(pick(r, ("lines",)), 0.0) or 0.0 for r in rows]
    temps = [to_float(pick(r, ("cpu_temp_c", "cpu_temp", "temp_c"))) for r in rows]

    fig = plt.figure(figsize=(12.2, 7.6), dpi=300)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.1, 1.0], hspace=0.35, wspace=0.26)
    fig.suptitle(
        "Telemetri Sesi Permainan & Stabilitas Termal Smart Gesture Tetris (Raspberry Pi 5)",
        fontsize=12.5,
        fontweight="bold",
        y=0.98,
    )

    # --- Panel A (Atas penuh): Progresi Skor & Baris ---
    ax_top = fig.add_subplot(gs[0, :])
    ax_top.plot(elapsed, scores, color="#0284c7", linewidth=2.0, label="Skor Permainan")
    ax_top.fill_between(elapsed, scores, color="#38bdf8", alpha=0.14)
    ax_top.set_title("Progresi Skor & Jumlah Baris (Lines) Selama Sesi Uji")
    ax_top.set_xlabel(x_label)
    ax_top.set_ylabel("Skor", color="#0284c7")
    ax_top.tick_params(axis="y", labelcolor="#0284c7")

    # Tandai titik LINE_CLEAR dan GAMEOVER
    clear_idx = [i for i, e in enumerate(events) if e == "LINE_CLEAR"]
    over_idx = [i for i, e in enumerate(events) if e == "GAMEOVER"]
    if clear_idx:
        ax_top.scatter(
            [elapsed[i] for i in clear_idx],
            [scores[i] for i in clear_idx],
            color="#10b981",
            s=42,
            zorder=5,
            label="Line Clear",
        )
    if over_idx:
        ax_top.scatter(
            [elapsed[i] for i in over_idx],
            [scores[i] for i in over_idx],
            color="#ef4444",
            marker="X",
            s=65,
            zorder=6,
            label="Game Over",
        )

    ax_lines = ax_top.twinx()
    ax_lines.grid(False)
    ax_lines.step(elapsed, lines, where="post", color="#7c3aed", linestyle="--", linewidth=1.6, label="Lines Cleared")
    ax_lines.set_ylabel("Total Lines", color="#7c3aed")
    ax_lines.tick_params(axis="y", labelcolor="#7c3aed")

    h1, l1 = ax_top.get_legend_handles_labels()
    h2, l2 = ax_lines.get_legend_handles_labels()
    ax_top.legend(h1 + h2, l1 + l2, loc="upper left", frameon=True, ncol=4, fontsize=8.5)

    # --- Panel B (Kiri Bawah): Distribusi Input Kamera vs Tombol ---
    ax_bl = fig.add_subplot(gs[1, 0])
    input_events = [
        e
        for e, s in zip(events, sources)
        if s.startswith("camera") or s.startswith("button")
    ]
    if not input_events:
        input_events = [e for e in events if e not in ("SYSTEM_START", "SYSTEM_STOP", "SYNC", "-")]

    counts = Counter(input_events)
    if counts:
        sorted_items = counts.most_common()
        labels = [k for k, _ in sorted_items]
        vals = [v for _, v in sorted_items]
        colors = [
            "#f59e0b" if lbl in ("TOGGLE_PAUSE", "RESTART", "HARD_DROP") else "#0284c7"
            for lbl in labels
        ]
        bars = ax_bl.barh(labels[::-1], vals[::-1], color=colors[::-1], edgecolor="white")
        ax_bl.set_title("Frekuensi Perintah Input (Biru: Kamera, Kuning: Tombol)")
        ax_bl.set_xlabel("Jumlah Pemicu")
        for bar, val in zip(bars, vals[::-1]):
            ax_bl.text(val + max(vals) * 0.02, bar.get_y() + bar.get_height() / 2, str(val), va="center", fontsize=8.5)
        ax_bl.set_xlim(0, max(vals) * 1.15)
    else:
        ax_bl.text(0.5, 0.5, "Belum ada event input tercatat", ha="center", va="center")
        ax_bl.set_title("Frekuensi Perintah Input")

    # --- Panel C (Kanan Bawah): Suhu CPU Raspberry Pi 5 ---
    ax_br = fig.add_subplot(gs[1, 1])
    valid_pts = [(t, c) for t, c in zip(elapsed, temps) if c is not None]
    if valid_pts:
        t_vals = np.array([p[0] for p in valid_pts], dtype=float)
        c_vals = np.array([p[1] for p in valid_pts], dtype=float)
        mean_c = float(np.mean(c_vals))

        ax_br.plot(t_vals, c_vals, color="#ea580c", linewidth=1.8, label="Suhu CPU (°C)")
        ax_br.axhline(mean_c, color="#0f172a", linestyle="--", linewidth=1.2, label=f"Rata-rata: {mean_c:.1f} °C")
        ax_br.axhline(80.0, color="#dc2626", linestyle=":", linewidth=1.3, label="Batas Throttling (80 °C)")
        ax_br.set_ylim(max(25.0, float(c_vals.min()) - 5.0), max(85.0, float(c_vals.max()) + 5.0))
        ax_br.set_title("Stabilitas Suhu CPU Raspberry Pi 5")
        ax_br.set_xlabel(x_label)
        ax_br.set_ylabel("Suhu CPU (°C)")
        ax_br.legend(loc="lower right", frameon=True, fontsize=8.5)
    else:
        ax_br.text(0.5, 0.5, "Data suhu CPU tidak tersedia (mode simulasi)", ha="center", va="center")
        ax_br.set_title("Stabilitas Suhu CPU")

    fig.subplots_adjust(top=0.90, bottom=0.09, left=0.07, right=0.93)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)

    # Ringkasan stdout untuk tabel LK UAS
    cam_cnt = sum(1 for s in sources if s.startswith("camera"))
    btn_cnt = sum(1 for s in sources if s.startswith("button"))
    print("\n=== RINGKASAN SESSION LOG ===")
    print(f"Total event log   : {len(rows)}")
    print(f"Input kamera      : {cam_cnt} | Input tombol fisik : {btn_cnt}")
    print(f"Skor maksimum     : {int(max(scores))} | Lines maksimum : {int(max(lines))}")
    print(f"Event LINE_CLEAR  : {len(clear_idx)} | Event GAMEOVER : {len(over_idx)}")
    if valid_pts:
        c_only = [p[1] for p in valid_pts]
        print(f"Suhu CPU (°C)     : min={min(c_only):.1f}, mean={np.mean(c_only):.1f}, max={max(c_only):.1f}")
    print(f"Grafik tersimpan  : {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Generate grafik Matplotlib untuk LK UAS.")
    parser.add_argument("--session", default="logs/session_log.csv", help="Path ke session_log.csv")
    parser.add_argument("--inference", default="logs/inference_log.csv", help="Path ke inference_log.csv")
    parser.add_argument("--outdir", default="docs/assets", help="Folder output PNG")
    args = parser.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    setup_style()

    # Fallback otomatis ke backup lokal laptop bila logs/inference_log.csv belum ditarik
    inf_path = args.inference
    if not os.path.exists(inf_path) and os.path.exists("docs/assets/inference_benchmark_backup.csv"):
        inf_path = "docs/assets/inference_benchmark_backup.csv"

    inf_rows = read_csv_rows(inf_path)
    ses_rows = read_csv_rows(args.session)

    if not inf_rows and not ses_rows:
        print("Tidak ada data CSV yang ditemukan. Tarik dulu dari Pi atau jalankan sesi game.")
        return

    if inf_rows:
        plot_inference_log(inf_rows, os.path.join(args.outdir, "fig1_inference_benchmark.png"))
    else:
        print(f"[INFO] {inf_path} tidak ditemukan/kosong, melewati fig1.")

    if ses_rows:
        plot_session_log(ses_rows, os.path.join(args.outdir, "fig2_session_telemetry.png"))
    else:
        print(f"[INFO] {args.session} tidak ditemukan/kosong, melewati fig2.")


if __name__ == "__main__":
    main()


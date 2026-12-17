import argparse
import csv
import os
from pathlib import Path
import re
import tempfile

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "stp-matplotlib"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "results" / "summary.csv"
OUTPUT_DIR = ROOT / "plots"
BLUE, ORANGE, GREEN, RED = "#4472C4", "#ED7D31", "#70AD47", "#C0504D"


def read_results():
    with CSV_PATH.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or "scenario" not in rows[0] or "convergence_s" not in rows[0]:
        raise ValueError(f"{CSV_PATH} is empty or missing required columns")
    return rows


def annotate(axis, bars, fmt="{:g}"):
    for bar in bars:
        value = bar.get_height()
        if np.isfinite(value):
            axis.annotate(fmt.format(value), (bar.get_x() + bar.get_width() / 2, value),
                          xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / name, dpi=220, bbox_inches="tight")
    plt.close(fig)


def final_port_states(rows):
    selected = sorted((r for r in rows if r["scenario"] in {f"K{i}" for i in range(1, 7)}),
                      key=lambda r: int(r["scenario"][1:]))
    if len(selected) != 6:
        raise ValueError("summary.csv must contain K1 through K6")
    x = np.arange(len(selected))
    fwd = [int(r["forwarding_ports"]) for r in selected]
    block = [int(r["blocking_ports"]) for r in selected]
    fig, ax = plt.subplots(figsize=(8.5, 5))
    a = ax.bar(x, fwd, label="Forwarding", color=GREEN)
    b = ax.bar(x, block, bottom=fwd, label="Blocking", color=ORANGE)
    for bar, value in zip(a, fwd):
        ax.text(bar.get_x() + bar.get_width() / 2, value / 2, str(value), ha="center", va="center", fontsize=8)
    for bar, base, value in zip(b, fwd, block):
        ax.text(bar.get_x() + bar.get_width() / 2, base + value / 2, str(value),
                ha="center", va="center", fontsize=8)
    ax.set(title="Trạng thái cổng sau hội tụ ở K1-K6", xlabel="Kịch bản", ylabel="Số đầu cổng", xticks=x,
           xticklabels=[r["scenario"] for r in selected])
    ax.legend()
    save(fig, "port_states_k1_k6.png")


def bpdu_counts(rows):
    selected = [r for r in rows if r["scenario"] in
                {"K1", "K2", "K3", "K4", "K5", "K6", "K7_STP", "K7_RSTP",
                 "K8_CONN_TRANSITION", "K8_LIGHT", "K9_MEDIUM", "K10_HIGH"}]
    order = ["K1", "K2", "K3", "K4", "K5", "K6", "K7_STP", "K7_RSTP",
             "K8_CONN_TRANSITION", "K8_LIGHT", "K9_MEDIUM", "K10_HIGH"]
    selected.sort(key=lambda r: order.index(r["scenario"]))
    labels = [r["scenario"] for r in selected]
    values = [int(r["bpdu_sent"]) for r in selected]
    fig, ax = plt.subplots(figsize=(10.5, 5.3))
    bars = ax.bar(np.arange(len(labels)), values, color=BLUE)
    annotate(ax, bars)
    ax.set(title="Số BPDU phát theo kịch bản", xlabel="Kịch bản", ylabel="BPDU (bản tin)",
           xticks=np.arange(len(labels)), xticklabels=labels)
    ax.tick_params(axis="x", rotation=35)
    save(fig, "bpdu_by_scenario.png")


def k7_convergence(rows):
    selected = {r["scenario"]: r for r in rows if r["scenario"] in {"K7_STP", "K7_RSTP"}}
    if set(selected) != {"K7_STP", "K7_RSTP"}:
        raise ValueError("summary.csv must contain K7_STP and K7_RSTP")
    names = ["K7_STP", "K7_RSTP"]
    values = [float(selected[name]["convergence_s"]) for name in names]
    fig, ax = plt.subplots(figsize=(7, 4.8))
    bars = ax.bar(names, values, color=[BLUE, ORANGE])
    annotate(ax, bars, "{:.3f}")
    ax.set(title="Tái hội tụ sau khi mở lại liên kết K7", xlabel="Mô hình", ylabel="Thời gian hội tụ (s)")
    save(fig, "k7_convergence.png")


def read_probe_events(log_path):
    sent, received = {}, set()
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = re.search(r"PROBE_(SEND|RECV)\s+(.+)$", line)
        if not match:
            continue
        event, payload = match.groups()
        fields = dict(re.findall(r"([\w]+)=([^\s]+)", payload))
        key = (fields["src"], fields["seq"])
        if event == "SEND":
            sent[key] = float(fields["t"])
        else:
            received.add(key)
    return sent, received


def connectivity_phases(run_dir):
    log = run_dir / "K8_CONN_TRANSITION" / "cmdenv.log"
    sent, received = read_probe_events(log)
    row = next(r for r in read_results() if r["scenario"] == "K8_CONN_TRANSITION")
    recovery = 10.5 + float(row["convergence_s"])
    windows = (("Trước lỗi", 0, 10.5), ("Lỗi và tái hội tụ", 10.5, recovery), ("Sau hội tụ", recovery, 24))
    values = []
    for _, start, end in windows:
        keys = {key for key, time in sent.items() if start <= time < end}
        values.append(100 * len(keys & received) / len(keys) if keys else 0)
    fig, ax = plt.subplots(figsize=(8, 4.8))
    bars = ax.bar([row[0] for row in windows], values, color=[ORANGE, RED, GREEN])
    annotate(ax, bars, "{:.1f}%")
    ax.set(title="PDR theo giai đoạn hỏng liên kết K3", xlabel="Giai đoạn", ylabel="PDR (%)", ylim=(0, 110))
    save(fig, "connectivity_phases.png")


def scalability(rows):
    fig, (time_ax, bpdu_ax) = plt.subplots(2, 1, figsize=(9, 7.6))
    width = 0.36
    x = np.arange(5)
    labels = [4, 8, 12, 16, 20]
    for offset, protocol, color in ((-width / 2, "STP", BLUE), (width / 2, "RSTP", ORANGE)):
        data = {int(r["num_switches"]): r for r in rows
                if r["scenario"].startswith(f"K9_SCALE_{protocol}_N")}
        if set(data) != set(labels):
            raise ValueError(f"Missing {protocol} scale measurements")
        times = [float(data[n]["convergence_s"]) for n in labels]
        counts = [int(data[n]["bpdu_sent"]) for n in labels]
        t = time_ax.bar(x + offset, times, width, label=protocol, color=color)
        b = bpdu_ax.bar(x + offset, counts, width, label=protocol, color=color)
        annotate(time_ax, t, "{:.2f}")
        annotate(bpdu_ax, b)
    time_ax.set(title="Hội tụ theo số switch", ylabel="Thời gian (s)", xticks=x, xticklabels=labels)
    bpdu_ax.set(title="Lượng BPDU theo số switch", xlabel="Số switch", ylabel="BPDU (bản tin)",
                xticks=x, xticklabels=labels)
    time_ax.legend()
    bpdu_ax.legend()
    save(fig, "scalability_stp_vs_rstp.png")


def traffic_load(rows):
    selected = sorted((r for r in rows if r["scenario"] in {"K8_LIGHT", "K9_MEDIUM", "K10_HIGH"}),
                      key=lambda r: int(r["load_packets_per_s"]))
    if len(selected) != 3:
        raise ValueError("summary.csv must contain K8_LIGHT, K9_MEDIUM and K10_HIGH")
    labels = [r["load_level"] for r in selected]
    x = np.arange(3)
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.5))
    offered = [float(r["offered_load_mbps"]) for r in selected]
    a = axes[0].bar(x, offered, color=[GREEN, BLUE, RED])
    annotate(axes[0], a, "{:.0f}")
    axes[0].axhline(10, color="black", linestyle="--", linewidth=1, label="Năng lực 10 Mb/s")
    axes[0].set(title="Tải đưa vào", ylabel="Tốc độ (Mb/s)", xticks=x, xticklabels=labels)
    axes[0].legend(fontsize=8)
    pdr = [float(r["pdr_percent"]) for r in selected]
    b = axes[1].bar(x, pdr, color=[GREEN, BLUE, RED])
    annotate(axes[1], b, "{:.1f}%")
    axes[1].set(title="PDR toàn lượt", ylabel="Gói đến đích (%)", ylim=(0, 110), xticks=x, xticklabels=labels)
    drops = [int(r["queue_full_drops"]) for r in selected]
    c = axes[2].bar(x, drops, color=[GREEN, BLUE, RED])
    annotate(axes[2], c)
    axes[2].set(title="Gói bị loại do đầy hàng đợi", ylabel="Số gói", xticks=x, xticklabels=labels)
    save(fig, "traffic_load.png")


def traffic_phases(rows):
    selected = sorted((r for r in rows if r["scenario"] in {"K8_LIGHT", "K9_MEDIUM", "K10_HIGH"}),
                      key=lambda r: int(r["load_packets_per_s"]))
    x = np.arange(3)
    width = 0.24
    fig, ax = plt.subplots(figsize=(9, 5))
    for i, (column, label, color) in enumerate((
        ("pdr_before_failure_percent", "Trước lỗi", GREEN),
        ("pdr_reconvergence_percent", "Đang hội tụ", ORANGE),
        ("pdr_recovered_percent", "Sau hội tụ", BLUE),
    )):
        bars = ax.bar(x + (i - 1) * width, [float(r[column]) for r in selected], width,
                      label=label, color=color)
        annotate(ax, bars, "{:.1f}%")
    ax.set(title="PDR theo mức tải và giai đoạn sự cố", xlabel="Mức tải", ylabel="PDR theo thời điểm phát (%)",
           ylim=(0, 110), xticks=x, xticklabels=[r["load_level"] for r in selected])
    ax.legend()
    save(fig, "traffic_phases.png")


def main():
    parser = argparse.ArgumentParser(description="Create figures from results/summary.csv")
    parser.add_argument("run_dir", type=Path, help="Fresh simulation suite output directory")
    args = parser.parse_args()
    rows = read_results()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    final_port_states(rows)
    bpdu_counts(rows)
    k7_convergence(rows)
    connectivity_phases(args.run_dir)
    scalability(rows)
    traffic_load(rows)
    traffic_phases(rows)
    print(f"Updated plots in {OUTPUT_DIR}")


if __name__ == "__main__":
    main()

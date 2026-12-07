import csv
import os
from pathlib import Path
import tempfile

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "stp-matplotlib"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "results" / "summary.csv"
OUTPUT_DIR = ROOT / "plots"


def read_results():
    with CSV_PATH.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    required = {"scenario", "protocol", "forwarding_ports", "blocking_ports",
                "convergence_time_s", "total_bpdu_sent"}
    if not rows or not required <= rows[0].keys():
        raise ValueError(f"{CSV_PATH} is empty or missing required columns")
    return rows


def label_bars(axis, containers, format_value="{:g}"):
    for container in containers:
        axis.bar_label(container, fmt=format_value, padding=3)


def connectivity_phases():
    log = ROOT / "out" / "scale-conn" / "K8_CONN_TRANSITION" / "cmdenv.log"
    windows = (("Trước hội tụ", 0, 2), ("Đứt link", 10.5, 12.5), ("Ổn định", 13, 24))
    sent, received = {}, set()
    with log.open("rb") as stream:
        encoding = "utf-16" if stream.read(2) in (b"\xff\xfe", b"\xfe\xff") else "utf-8"
    for line in log.open(encoding=encoding):
        if "PROBE_SEND " in line or "PROBE_RECV " in line:
            event, payload = line.split(" ", 1)
            fields = dict(item.split("=", 1) for item in payload.split() if "=" in item)
            key = (fields["src"], fields["seq"])
            if event.endswith("SEND"):
                sent[key] = float(fields["t"])
            else:
                received.add(key)
    values = [100 * sum(start <= sent[key] < end for key in received if key in sent) /
              sum(start <= time < end for time in sent.values()) for _, start, end in windows]
    fig, axis = plt.subplots(figsize=(8, 5))
    bars = axis.bar([name for name, _, _ in windows], values, label="PDR", color="#4472C4")
    axis.set(title="PDR theo giai đoạn kết nối K8", xlabel="Giai đoạn", ylabel="Tỷ lệ gói đến đích (%)", ylim=(0, 110))
    axis.legend()
    label_bars(axis, [bars], "{:.1f}%")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "connectivity_phases.png", dpi=300)
    plt.close(fig)


def scalability(rows):
    fig, (time_axis, bpdu_axis) = plt.subplots(2, 1, figsize=(9, 8))
    width = 0.36
    for offset, protocol, color in ((-width / 2, "STP", "#4472C4"),
                                    (width / 2, "RSTP", "#ED7D31")):
        data = sorted((r for r in rows if r["scenario"] == f"K9_SCALE_{protocol}"),
                      key=lambda r: int(r["num_switches"]))
        x = list(range(len(data)))
        time_bars = time_axis.bar([n + offset for n in x], [float(r["convergence_time_s"]) for r in data],
                                  width, label=protocol, color=color)
        bpdu_bars = bpdu_axis.bar([n + offset for n in x], [int(r["total_bpdu_sent"]) for r in data],
                                  width, label=protocol, color=color)
        label_bars(time_axis, [time_bars])
        label_bars(bpdu_axis, [bpdu_bars])
    ticks = list(range(5))
    labels = ["4", "8", "12", "16", "20"]
    time_axis.set(title="Thời gian hội tụ theo quy mô mạng", ylabel="Thời gian (giây)", xticks=ticks, xticklabels=labels)
    bpdu_axis.set(title="BPDU theo quy mô mạng", xlabel="Số switch (N)", ylabel="Số bản tin BPDU", xticks=ticks, xticklabels=labels)
    time_axis.legend()
    bpdu_axis.legend()
    fig.suptitle("Khả năng mở rộng STP và RSTP")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "scalability_stp_vs_rstp.png", dpi=300)
    plt.close(fig)


def main():
    rows = read_results()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    k7 = {row["scenario"]: row for row in rows if row["scenario"] in {"K7_STP", "K7_RSTP"}}
    if set(k7) != {"K7_STP", "K7_RSTP"}:
        raise ValueError("summary.csv must contain K7_STP and K7_RSTP")
    fig, axis = plt.subplots(figsize=(7, 5))
    x = [0]
    width = 0.36
    stp = axis.bar([value - width / 2 for value in x],
                   [float(k7["K7_STP"]["convergence_time_s"])], width,
                   color="#4472C4", label="K7_STP")
    rstp = axis.bar([value + width / 2 for value in x],
                    [float(k7["K7_RSTP"]["convergence_time_s"])], width,
                    color="#ED7D31", label="K7_RSTP")
    axis.set(title="So sánh thời gian hội tụ K7_STP và K7_RSTP",
             xlabel="Kịch bản", ylabel="Thời gian hội tụ (giây)", xticks=x, xticklabels=["K7"])
    axis.legend()
    label_bars(axis, [stp, rstp])
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "k7_convergence.png", dpi=300)
    plt.close(fig)

    k1_k6 = sorted((row for row in rows if row["scenario"] in {f"K{i}" for i in range(1, 7)}),
                   key=lambda row: int(row["scenario"][1:]))
    if len(k1_k6) != 6:
        raise ValueError("summary.csv must contain K1 through K6")
    scenarios = [row["scenario"] for row in k1_k6]
    forwarding = [int(row["forwarding_ports"]) for row in k1_k6]
    blocking = [int(row["blocking_ports"]) for row in k1_k6]
    fig, axis = plt.subplots(figsize=(8, 5))
    forward_bars = axis.bar(scenarios, forwarding, label="Forwarding", color="#70AD47")
    block_bars = axis.bar(scenarios, blocking, bottom=forwarding,
                          label="Blocking", color="#ED7D31")
    axis.set(title="Số cổng Forwarding và Blocking theo kịch bản K1–K6",
             xlabel="Kịch bản", ylabel="Số cổng (cổng)")
    axis.legend()
    label_bars(axis, [forward_bars, block_bars], "{:g}")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "port_states_k1_k6.png", dpi=300)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(10, 5))
    scenarios = [row["scenario"] for row in rows]
    bpdu = [int(row["total_bpdu_sent"]) for row in rows]
    bars = axis.bar(scenarios, bpdu, label="BPDU trao đổi", color="#5B9BD5")
    axis.set(title="Tổng số bản tin BPDU trao đổi theo kịch bản",
             xlabel="Kịch bản", ylabel="Số bản tin (BPDU)")
    axis.legend()
    axis.tick_params(axis="x", labelrotation=35)
    label_bars(axis, [bars])
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "bpdu_by_scenario.png", dpi=300)
    plt.close(fig)
    connectivity_phases()
    scalability(rows)


if __name__ == "__main__":
    main()

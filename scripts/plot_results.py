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


if __name__ == "__main__":
    main()

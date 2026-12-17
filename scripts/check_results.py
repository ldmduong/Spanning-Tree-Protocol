import argparse
import csv
import math
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
LOADS = {"K8_LIGHT": (250, 3750), "K9_MEDIUM": (750, 11250), "K10_HIGH": (1500, 22500)}


def event_fields(line, name):
    text = line.split(name, 1)[1]
    return dict(re.findall(r"([\w]+)=([^\s]+)", text))


def verify(run_dir):
    with (ROOT / "results" / "summary.csv").open(newline="", encoding="utf-8-sig") as stream:
        rows = {row["scenario"]: row for row in csv.DictReader(stream)}
    for scenario, (pps, expected_sent) in LOADS.items():
        row = rows[scenario]
        log = run_dir / scenario / "cmdenv.log"
        sends, receives, queue_drops = {}, set(), 0
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            if "PROBE_SEND " in line:
                item = event_fields(line, "PROBE_SEND ")
                key = item["src"], item["seq"]
                assert key not in sends, (scenario, "duplicate send", key)
                sends[key] = float(item["t"])
                assert item["src"] == "0" and item["dst"] == "1", (scenario, item)
                assert int(item["bytes"]) == 1000, (scenario, item)
            elif "PROBE_RECV " in line:
                item = event_fields(line, "PROBE_RECV ")
                receives.add((item["src"], item["seq"]))
            elif "PROBE_DROP " in line and "reason=queue-full" in line:
                queue_drops += 1

        assert len(sends) == expected_sent == int(row["probes_sent"]), (scenario, len(sends))
        assert receives <= sends.keys(), (scenario, "receive without send")
        assert len(receives) == int(row["probes_received"]), (scenario, len(receives))
        assert queue_drops == int(row["queue_full_drops"]), (scenario, queue_drops)
        assert math.isclose(pps * 1000 * 8 / 1e6, float(row["offered_load_mbps"])), scenario

        recovery = 10.5 + float(row["convergence_s"])
        windows = ((8.0, 10.5), (10.5, recovery), (recovery, 23.0))
        phase_pdr = []
        phase_sent = 0
        phase_received = 0
        for start, end in windows:
            ids = {key for key, time in sends.items() if start <= time < end}
            arrived = ids & receives
            phase_sent += len(ids)
            phase_received += len(arrived)
            phase_pdr.append(100 * len(arrived) / len(ids) if ids else 0)
        assert phase_sent == expected_sent, (scenario, phase_sent)
        assert phase_received == len(receives), (scenario, phase_received)
        assert math.isclose(100 * len(receives) / len(sends), float(row["pdr_percent"]), abs_tol=0.001), scenario
        for value, column in zip(phase_pdr, ("pdr_before_failure_percent", "pdr_reconvergence_percent",
                                             "pdr_recovered_percent")):
            assert math.isclose(value, float(row[column]), abs_tol=0.001), (scenario, column, value, row[column])
        assert int(row["hop_limit_drops"]) == 0, scenario
        print(f"{scenario}: {len(receives)}/{len(sends)} ({row['pdr_percent']}%), "
              f"queue-full={queue_drops}, phase formula OK")

    for protocol in ("STP", "RSTP"):
        for n in (4, 8, 12, 16, 20):
            row = rows[f"K9_SCALE_{protocol}_N{n}"]
            expected_ports = 2 * n if n == 4 else 4 * n
            assert int(row["forwarding_ports"]) + int(row["blocking_ports"]) + int(row["down_ports"]) == expected_ports, row
            assert int(row["probes_sent"]) == 0, row
    print("Scale rows: port totals match topology; no data probes were generated")


def main():
    parser = argparse.ArgumentParser(description="Check load formulas and final CSV against raw simulation logs")
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    verify(args.run_dir.resolve())


if __name__ == "__main__":
    main()

import csv
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "out" / "fix-k1-k7"
OUTPUT = ROOT / "results" / "summary.csv"


def extract(directory):
    sca_files = list(directory.glob("*.sca"))
    log_path = directory / "cmdenv.log"
    if len(sca_files) != 1 or not log_path.is_file():
        raise ValueError(f"Expected one .sca and cmdenv.log in {directory}")

    config = None
    bridges = set()
    rapid = None
    for line in sca_files[0].read_text(encoding="utf-8").splitlines():
        if line.startswith("attr configname "):
            config = line.split(maxsplit=2)[2]
        elif line.startswith("par ") and line.endswith(" rapid true"):
            rapid = True
        elif line.startswith("par ") and line.endswith(" rapid false"):
            rapid = False
        match = re.match(r"par\s+\S+\.(b\d+)\s+bridgeId\s+", line)
        if match:
            bridges.add(match.group(1))
    if config is None or not bridges or rapid is None:
        raise ValueError(f"Missing config, bridge IDs, or protocol setting in {sca_files[0]}")

    # Keep each bridge's most recent state; earlier STP_STATE records show transitions.
    states = {}
    last_transition = 0.0
    last_link_event = 0.0
    bpdu_received = 0
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if " on BPDU (Bpdu) " in line:
            bpdu_received += 1
        event = re.search(r"STP_LINK_(?:DOWN|UP)\s+t=([\d.eE+-]+)", line)
        if event:
            last_link_event = max(last_link_event, float(event.group(1)))
        marker = "STP_STATE "
        if marker not in line:
            continue
        fields = dict(token.split("=", 1) for token in line.split(marker, 1)[1].split())
        bridge = fields["bridge"]
        snapshot = tuple((key, value) for key, value in fields.items() if key != "t")
        time = float(fields["t"])
        ports = [token[5:] for token in line.split() if token.startswith("port=")]
        if bridge not in states or states[bridge][1] != snapshot:
            last_transition = max(last_transition, time)
        states[bridge] = (time, snapshot, fields, ports)

    if set(states) != bridges:
        raise ValueError(f"Bridge state records do not match .sca in {directory}")
    final_ports = [
        token.split(":", 3)
        for _, _, _, bridge_ports in states.values()
        for token in bridge_ports
    ]
    forwarding = sum(port[3] == "forwarding" for port in final_ports)
    blocking = sum(port[3] == "blocking" for port in final_ports)
    # Cmdenv logs BPDU arrivals, not send calls; in this lossless model each arrival
    # corresponds to one sent BPDU. This metric excludes any undelivered transmission.
    convergence = max(0.0, last_transition - last_link_event)
    return {
        "scenario": directory.name,
        "protocol": "RSTP" if rapid else "STP",
        "num_switches": len(bridges),
        "forwarding_ports": forwarding,
        "blocking_ports": blocking,
        "convergence_time_s": f"{convergence:g}",
        "total_bpdu_sent": bpdu_received,
    }


def main():
    rows = []
    for path in sorted(RESULTS.iterdir()):
        if not path.is_dir() or not (path / "cmdenv.log").is_file():
            continue
        sca_files = list(path.glob("*.sca"))
        if len(sca_files) != 1:
            continue
        config = next((line.split(maxsplit=2)[2] for line in
                       sca_files[0].read_text(encoding="utf-8").splitlines()
                       if line.startswith("attr configname ")), "")
        if config.startswith("K"):
            rows.append(extract(path))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=(
            "scenario", "protocol", "num_switches", "forwarding_ports",
            "blocking_ports", "convergence_time_s", "total_bpdu_sent",
        ))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()

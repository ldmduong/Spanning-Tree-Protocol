import argparse
import csv
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIELDS = (
    "scenario", "protocol", "num_switches", "load_level", "load_packets_per_s",
    "packet_bytes", "link_rate_mbps", "offered_load_mbps", "forwarding_ports",
    "blocking_ports", "down_ports", "convergence_s", "bpdu_sent", "probes_sent",
    "probes_received", "pdr_percent", "pdr_before_failure_percent",
    "pdr_reconvergence_percent", "pdr_recovered_percent", "queue_full_drops",
    "blocked_drops", "link_drops", "duplicate_drops", "hop_limit_drops",
)
LOADS = {
    "K8_LIGHT": ("Nhe", 250),
    "K9_MEDIUM": ("Vua", 750),
    "K10_HIGH": ("Cao", 1500),
}


def number(value):
    match = re.match(r"[-+0-9.eE]+", value)
    return float(match.group()) if match else 0.0


def read_log(path):
    with path.open("rb") as stream:
        encoding = "utf-16" if stream.read(2) in (b"\xff\xfe", b"\xfe\xff") else "utf-8"
    return path.read_text(encoding=encoding, errors="replace").splitlines()


def fields_after(line, event):
    text = line.split(event, 1)[1]
    return dict(re.findall(r"([\w]+)=([^\s]+)", text))


def extract(run_dir, scenario_dir, sca):
    config, rapid, switches, scalars = None, False, set(), {}
    num_bridges, pps, packet_bytes, link_rate = None, None, 1000, 10e6
    for line in sca.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("attr configname "):
            config = line.split(maxsplit=2)[2]
        elif line.startswith("par ") and line.endswith(" rapid true"):
            rapid = True
        elif line.startswith("par ") and re.search(r"\snumBridges\s+\d+", line):
            num_bridges = int(re.search(r"\snumBridges\s+(\d+)", line).group(1))
        elif line.startswith("par ") and re.search(r"\sloadPacketsPerSecond\s+", line):
            pps = number(line.split()[-1])
        elif line.startswith("par ") and re.search(r"\spacketBytes\s+", line):
            packet_bytes = int(number(line.split()[-1]))
        elif line.startswith("par ") and re.search(r"\sdataRate\s+", line):
            link_rate = number(line.split()[-1])
        match = re.match(r"par\s+\S+\.b(?:\[\d+\]|\d+)\s+bridgeId\s+(\d+)", line)
        if match:
            switches.add(match.group(1))
        scalar = re.match(r"scalar\s+\S+\s+(\w+)\s+([\d.eE+-]+)", line)
        if scalar:
            name, value = scalar.groups()
            scalars[name] = scalars.get(name, 0.0) + float(value)

    if config is None:
        raise ValueError(f"No config name in {sca}")
    scenario = config
    if config.startswith("K9_SCALE_") and num_bridges:
        scenario = f"{config}_N{num_bridges}"
    raw_lines = read_log(scenario_dir / "cmdenv.log")
    lines = []
    pending_state = None
    for line in raw_lines:
        if "STP_STATE " in line:
            if pending_state is not None:
                lines.append(pending_state)
            pending_state = line
        elif pending_state is not None and re.match(r"^\s+port=", line):
            pending_state += " " + line.strip()
        else:
            if pending_state is not None:
                lines.append(pending_state)
                pending_state = None
            lines.append(line)
    if pending_state is not None:
        lines.append(pending_state)
    states, last_change, perturbation = {}, 0.0, 0.0
    sends, receives, drops = {}, set(), {}
    for line in lines:
        if "STP_LINK_DOWN " in line or "STP_LINK_UP " in line:
            event = "STP_LINK_DOWN " if "STP_LINK_DOWN " in line else "STP_LINK_UP "
            event_time = number(fields_after(line, event).get("t", "0"))
            if event_time > perturbation:
                perturbation = event_time
        if "PROBE_SEND " in line:
            item = fields_after(line, "PROBE_SEND ")
            sends[(item["src"], item["seq"])] = number(item["t"])
        elif "PROBE_RECV " in line:
            item = fields_after(line, "PROBE_RECV ")
            receives.add((item["src"], item["seq"]))
        elif "PROBE_DROP " in line:
            item = fields_after(line, "PROBE_DROP ")
            reason = item.get("reason", "unknown")
            drops[reason] = drops.get(reason, 0) + 1
        if "STP_STATE " not in line:
            continue
        item = fields_after(line, "STP_STATE ")
        bridge = item.get("bridgeId", item.get("bridge"))
        port_states = tuple(re.findall(r"port=(\d+):([^:\s]+):([^:\s]+):([^\s]+)", line))
        snapshot = (tuple((key, value) for key, value in item.items() if key not in {"t", "bridge", "port"}),
                    port_states)
        time = number(item.get("t", "0"))
        if bridge not in states or states[bridge][0] != snapshot:
            last_change = max(last_change, time)
        states[bridge] = (snapshot, [port[3] for port in port_states])

    forwarding = sum(port == "forwarding" for _, ports in states.values() for port in ports)
    blocking = sum(port == "blocking" for _, ports in states.values() for port in ports)
    down = sum(port == "down" for _, ports in states.values() for port in ports)
    convergence = max(0.0, last_change - perturbation) if perturbation else last_change
    sent, received = len(sends), len(receives & sends.keys())
    rate_mbps = link_rate / 1e6
    load_level, load_pps = "", 0
    before = recovering = recovered = ""
    offered = 0.0
    if config in LOADS:
        load_level, load_pps = LOADS[config]
        offered = load_pps * packet_bytes * 8 / 1e6
        recovery_start = last_change
        phases = ((8.0, 10.5), (10.5, recovery_start), (recovery_start, 23.0))
        phase_values = []
        for start, end in phases:
            keys = {key for key, sent_at in sends.items() if start <= sent_at < end}
            phase_values.append(100 * len(keys & receives) / len(keys) if keys else 0.0)
        before, recovering, recovered = (f"{value:.6g}" for value in phase_values)

    return {
        "scenario": scenario,
        "protocol": "RSTP" if rapid else "STP",
        "num_switches": num_bridges or len(switches),
        "load_level": load_level,
        "load_packets_per_s": load_pps,
        "packet_bytes": packet_bytes,
        "link_rate_mbps": f"{rate_mbps:g}",
        "offered_load_mbps": f"{offered:g}" if offered else "",
        "forwarding_ports": forwarding,
        "blocking_ports": blocking,
        "down_ports": down,
        "convergence_s": f"{convergence:.8g}",
        "bpdu_sent": round(scalars.get("bpduSent", 0)),
        "probes_sent": sent,
        "probes_received": received,
        "pdr_percent": f"{100 * received / sent:.6g}" if sent else "",
        "pdr_before_failure_percent": before,
        "pdr_reconvergence_percent": recovering,
        "pdr_recovered_percent": recovered,
        "queue_full_drops": drops.get("queue-full", round(scalars.get("probeDropQueueFull", 0))),
        "blocked_drops": drops.get("blocked", round(scalars.get("probeDropBlocked", 0))),
        "link_drops": drops.get("link", round(scalars.get("probeDropLink", 0))),
        "duplicate_drops": drops.get("duplicate", round(scalars.get("probeDropDuplicate", 0))),
        "hop_limit_drops": drops.get("hop-limit", round(scalars.get("probeDropHopLimit", 0))),
    }


def main():
    parser = argparse.ArgumentParser(description="Extract scenario metrics from one fresh OMNeT++ suite run.")
    parser.add_argument("run_dir", type=Path, help="Directory containing one subdirectory per scenario")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "summary.csv")
    args = parser.parse_args()
    rows = []
    for scenario_dir in sorted(args.run_dir.iterdir()):
        if not scenario_dir.is_dir() or not (scenario_dir / "cmdenv.log").is_file():
            continue
        for sca in sorted(scenario_dir.glob("*.sca")):
            rows.append(extract(args.run_dir, scenario_dir, sca))
    if not rows:
        raise SystemExit(f"No .sca/log pairs found in {args.run_dir}")
    rows.sort(key=lambda row: (row["scenario"], int(row["num_switches"])))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} scenario rows to {args.output}")


if __name__ == "__main__":
    main()

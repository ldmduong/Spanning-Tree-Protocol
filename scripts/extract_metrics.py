import csv
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "results" / "summary.csv"
SOURCES = (ROOT / "out" / "fix-k1-k7", ROOT / "out" / "scale-conn")
FIELDS = ("scenario", "protocol", "num_switches", "forwarding_ports", "blocking_ports",
          "convergence_time_s", "total_bpdu_sent", "pdr_percent", "probe_drop_blocked",
          "probe_drop_duplicate")


def open_log(path):
    with path.open("rb") as stream:
        encoding = "utf-16" if stream.read(2) in (b"\xff\xfe", b"\xfe\xff") else "utf-8"
    return path.open(encoding=encoding)


def extract(directory, sca):
    config, rapid, switches, scalars = None, None, set(), {}
    network_size = None
    for line in sca.read_text(encoding="utf-8").splitlines():
        if line.startswith("attr configname "):
            config = line.split(maxsplit=2)[2]
        elif line.startswith("par ") and line.endswith(" rapid true"):
            rapid = True
        elif line.startswith("par ") and line.endswith(" rapid false"):
            rapid = False
        elif line.startswith("par ") and re.search(r"\snumBridges\s+\d+$", line):
            network_size = int(line.split()[-1])
        match = re.match(r"par\s+\S+\.(b(?:\[\d+\]|\d+))\s+bridgeId\s+", line)
        if match:
            switches.add(match.group(1))
        match = re.match(r"scalar\s+\S+\s+(\w+)\s+([\d.eE+-]+)", line)
        if match:
            name, value = match.groups()
            scalars[name] = scalars.get(name, 0.0) + float(value)
    if config is None or rapid is None:
        raise ValueError(f"Missing config or rapid parameter in {sca}")

    states, last_transition, last_link = {}, 0.0, 0.0
    bpdu_received = probe_sent = probe_received = blocked = duplicate = 0
    for line in open_log(directory / "cmdenv.log"):
        if " on BPDU (Bpdu) " in line:
            bpdu_received += 1
        if "PROBE_SEND " in line:
            probe_sent += 1
        elif "PROBE_RECV " in line:
            probe_received += 1
        elif "PROBE_DROP " in line:
            blocked += "reason=blocked" in line
            duplicate += "reason=duplicate" in line
        event = re.search(r"STP_LINK_(?:DOWN|UP)\s+t=([\d.eE+-]+)", line)
        if event:
            last_link = max(last_link, float(event.group(1)))
        if "STP_STATE " not in line:
            continue
        fields = dict(token.split("=", 1) for token in line.split("STP_STATE ", 1)[1].split()
                      if "=" in token and not token.startswith("port="))
        bridge = fields["bridge"]
        snapshot = tuple((key, value) for key, value in fields.items() if key != "t")
        time = float(fields["t"])
        ports = [token[5:].split(":", 3) for token in line.split() if token.startswith("port=")]
        if bridge not in states or states[bridge][0] != snapshot:
            last_transition = max(last_transition, time)
        states[bridge] = (snapshot, ports)

    final_ports = [port for _, ports in states.values() for port in ports]
    sent = scalars.get("probesSent", probe_sent)
    received = scalars.get("probesReceived", probe_received)
    bpdu = scalars.get("bpduSent", bpdu_received)
    return {
        "scenario": directory.name,
        "protocol": "RSTP" if rapid else "STP",
        "num_switches": network_size or len(switches),
        "forwarding_ports": sum(port[3] == "forwarding" for port in final_ports) if len(states) > 1 else "",
        "blocking_ports": sum(port[3] == "blocking" for port in final_ports) if len(states) > 1 else "",
        "convergence_time_s": f"{max(0, last_transition-last_link):g}",
        "total_bpdu_sent": round(bpdu),
        "pdr_percent": f"{100 * received / sent:g}" if sent else "0",
        "probe_drop_blocked": round(scalars.get("probeDropBlocked", blocked)),
        "probe_drop_duplicate": round(scalars.get("probeDropDuplicate", duplicate)),
    }


def main():
    rows = []
    for root in SOURCES:
        for directory in sorted(root.iterdir()):
            if directory.name == "General" or not directory.is_dir() or not (directory / "cmdenv.log").is_file():
                continue
            for sca in sorted(directory.glob("*.sca")):
                rows.append(extract(directory, sca))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()

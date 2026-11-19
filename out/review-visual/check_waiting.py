from decimal import Decimal as D
from pathlib import Path
import os, re, shlex, subprocess

work = Path.cwd() / "out/review-visual"
out = work / "qtenv-waiting"
out.mkdir(exist_ok=True)
cases = [(c,c,"6") for c in ("K1","K2","K4","K5","K6")] + [
    ("K3-before","K3","6"), ("K3-down","K3","10.6"), ("K3-after","K3","14.1"),
    ("K7-STP-before","K7_STP","6"), ("K7-STP-open","K7_STP","12"),
    ("K7-STP-usable","K7_STP","12.1"), ("K7-STP-after","K7_STP","14.1"),
    ("K7-RSTP-before","K7_RSTP","6"), ("K7-RSTP-open","K7_RSTP","12"),
    ("K7-RSTP-after","K7_RSTP","12.1"),
]

def kv(fields):
    return dict(zip(fields[::2],fields[1::2]))

for label, config, cutoff in cases:
    # State before the first event strictly after the chosen simulation time.
    states = {}
    raw = (work/"cmdenv-waiting"/config/"cmdenv.log").read_text()
    for line in raw.splitlines():
        event = re.match(r"\*\* Event #(\d+)\s+t=([0-9.]+)  ", line)
        if event and D(event[2]) > D(cutoff):
            event_number = int(event[1])
            break
        if "\tSTP_STATE " in line:
            fields = line.split("\t")[-1].split()[1:]
            t, bridge, root, _, cost, _ = (field.split("=")[1] for field in fields[:6])
            ports = {int(i):(peer, role, state) for i, peer, role, state in
                     (value[5:].split(":") for value in fields[6:])}
            states[bridge] = (int(root), int(cost), ports)
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", REVIEW_CAPTURE=str(out / label),
               LD_PRELOAD=str(work/"capture.so"), REVIEW_EXPECT_EVENT=str(event_number-1))
    proc = subprocess.run([
        "../src/stp_dbg", "-u", "Qtenv", "-n", ".:../src", "-c", config, "-r", "0",
        f"-Xev={event_number}", "--record-eventlog=true", f"--result-dir={out}",
        f"--eventlog-file={out / (label + '.elog')}",
    ], cwd=work/"simulations", env=env, text=True, capture_output=True, timeout=25)
    (out/(label+".log")).write_text(proc.stdout + proc.stderr)
    proc.check_returncode()
    assert "QTENV Other:" not in proc.stderr, (label, proc.stderr)
    assert f"QTENV Snapshot: event={event_number-1} " in proc.stderr
    modules, gates, texts, styles = {}, {}, {}, {}
    for line in (out/(label+".elog")).read_text().splitlines():
        kind, _, payload = line.partition(" ")
        if kind not in {"MC","GC","MDC","CDC"}:
            continue
        f=kv(shlex.split(payload))
        if kind == "MC" and f["c"] == "StpBridge":
            modules[f["id"]] = f["n"]
        elif kind == "GC" and f["o"] == "1":
            gates[f["m"], f["g"]] = int(f["i"])
        elif kind == "MDC":
            texts[f["id"]] = f["d"]
        elif kind == "CDC":
            styles[f["sm"], f["sg"]] = f["d"]
    expected_ends = set()
    for module, bridge in modules.items():
        root, cost, ports = states[bridge]
        expected = ("ROOT" if "b"+str(root) == bridge else f"Root b{root} | cost {cost}")
        for i, (peer, role, state) in ports.items():
            if state != "blocking":
                continue
            waiting = label in {"K7-STP-open", "K7-RSTP-open"} and {bridge, peer} == {"b0", "b4"}
            assert not waiting or role == "designated"
            status = "WAITING BPDU" if waiting else "BLOCKING"
            expected += f"\\n{status} p{i} -> {peer}"
        actual = re.search(r"(?:^|;)t=([^;]*)",texts[module])[1]
        assert actual == expected, (label, bridge, actual, expected)
        for (m,g), index in gates.items():
            if m != module:
                continue
            peer, _, state = ports[index]
            (reverse,) = [pstate for pname, _, pstate in states[peer][2].values() if pname == bridge]
            color = "#be123c,2,dashed" if "down" in (state, reverse) else (
                "#15803d,4,solid" if state == reverse == "forwarding" else "#b45309,2,dashed")
            assert styles[m,g] == "ls="+color, (label, bridge, index, styles[m,g], color)
            expected_ends.add((m,g))
    assert len(expected_ends) == sum(len(s[2]) for s in states.values())
    blocked = ", ".join(f"{b}:p{i}->{p}({r})" for b, (_,_,ports) in states.items()
                         for i,(p,r,s) in ports.items() if s=="blocking")
    down = sorted({tuple(sorted((b,p))) for b,(_,_,ports) in states.items()
                   for p,r,s in ports.values() if s=="down"})
    print(f"{label} t<={cutoff}: {len(expected_ends)} directions checked; blocking={blocked}; down={down}",flush=True)

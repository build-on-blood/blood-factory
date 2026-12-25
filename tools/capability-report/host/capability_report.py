#!/usr/bin/env python3
"""capability-report host: owns file access and pipes Blood source through the Stdio-only binary.

  capability_report.py scan <file.blood>     print the capability report
  capability_report.py verify <file.blood>   recompute it in Python; both must agree
  capability_report.py scan-dir <dir>        scan every <dir>/*/src/main.blood

Exit: verify -> 0 on agreement, 3 on disagreement.
Build the binary first: (cd .. && blood build --release --opt 3 -o capability_report)
"""
import re
import subprocess
import sys
from pathlib import Path

BIN = Path(__file__).resolve().parent.parent / "capability_report"


def py_report(src: str) -> str:
    body = src.split("\ntest ", 1)[0]
    services = sorted(s for s in set(re.findall(r"std\.sys\.([A-Za-z0-9_]+)", body)) if s != "IoError")
    csv = ",".join(services)
    h = 14695981039346656037
    for byte in csv.encode():
        h = ((h ^ byte) * 1099511628211) % (1 << 64)
    if not services:
        cls = "pure"
    elif "Net" in services:
        cls = "open"
    elif all(s in ("Stdio", "Host") for s in services):
        cls = "stdio"
    else:
        cls = "io"
    flags = []
    if "Net" in services and "Fs" in services:
        flags.append("net_with_fs")
    if "Net" in services and "Env" in services:
        flags.append("net_with_env")
    stance = "STANCE clean" if not flags else "STANCE flagged " + ",".join(flags)
    return f"CAPABILITIES services={csv or 'none'} class={cls} digest={h}\n{stance}"


def blood_report(src: str) -> str:
    proc = subprocess.run([str(BIN)], input=src.encode(), capture_output=True)
    return proc.stdout.decode().rstrip("\n")


def main() -> int:
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "scan":
        print(blood_report(Path(args[1]).read_text()))
        return 0
    if len(args) == 2 and args[0] == "verify":
        src = Path(args[1]).read_text()
        a, b = blood_report(src), py_report(src)
        print("AGREE" if a == b else f"DISAGREE\nblood: {a}\npython: {b}")
        return 0 if a == b else 3
    if len(args) == 2 and args[0] == "scan-dir":
        bad = 0
        files = sorted(Path(args[1]).glob("*/src/main.blood"))
        for f in files:
            src = f.read_text()
            card = blood_report(src)
            print(f"{f.parent.parent.name:26} {card.splitlines()[0]}")
            if py_report(src) != card:
                bad += 1
        print(f"cross-check: {'AGREE on all' if bad == 0 else f'{bad} DISAGREE'} ({len(files)} files)")
        return 0 if bad == 0 else 3
    print(__doc__)
    return 64


if __name__ == "__main__":
    sys.exit(main())

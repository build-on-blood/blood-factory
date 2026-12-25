#!/usr/bin/env python3
"""cross-check host: runs two programs on the same input and compares their output.

  compare_runs.py cross-check <ints-file>   stream-stats vs reference-stream-stats: the shared
                                            fields (count, sum, min, max, mean) must agree, and
                                            two reference runs must be identical
  compare_runs.py run <file> -- <cmd A> -- <cmd B>
                                            generic: pipe the file to both commands and compare
                                            stdout and exit codes

Agree: exit 0. Differ: exit 1, and the first differing line is named.
Build both binaries first:
  (cd ../../stream-stats && blood build --release --opt 3 -o stream_stats)
  (cd .. && blood build --release --opt 3 -o reference_stream_stats)
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / "reference_stream_stats"
PRIMARY = HERE.parent.parent / "stream-stats" / "stream_stats"


def run(cmd, data: bytes):
    p = subprocess.run(cmd, input=data, capture_output=True)
    return p.returncode, p.stdout.decode()


def first_difference(a: str, b: str) -> str:
    la, lb = a.splitlines(), b.splitlines()
    for i, (x, y) in enumerate(zip(la, lb), 1):
        if x != y:
            return f"line {i}:\n  A: {x}\n  B: {y}"
    if len(la) != len(lb):
        return f"line count: A={len(la)} B={len(lb)}"
    return ""


def fields(line: str) -> dict:
    out = {}
    for tok in line.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            out[k] = v
    return out


def cross_check(path: Path) -> int:
    data = path.read_bytes()
    _, out_a = run([str(PRIMARY)], data)
    _, out_r1 = run([str(REFERENCE)], data)
    _, out_r2 = run([str(REFERENCE)], data)
    fa, fr = fields(out_a), fields(out_r1)
    shared = ["count", "sum", "min", "max", "mean"]
    diffs = [k for k in shared if fa.get(k) != fr.get(k)]
    if out_r1 != out_r2:
        print("DIFFER reference is not deterministic:\n" + first_difference(out_r1, out_r2))
        return 1
    if diffs:
        print(f"DIFFER fields {diffs}\n  stream-stats: {out_a.strip()}\n  reference: {out_r1.strip()}")
        return 1
    print(f"AGREE stream-stats and reference agree on {shared}; reference deterministic")
    print(f"  stream-stats: {out_a.strip()}")
    print(f"  reference: {out_r1.strip()}")
    return 0


def generic(path: Path, cmd_a, cmd_b) -> int:
    data = path.read_bytes()
    rc_a, out_a = run(cmd_a, data)
    rc_b, out_b = run(cmd_b, data)
    if out_a == out_b and rc_a == rc_b:
        print(f"AGREE both commands produced the same output (rc={rc_a})")
        return 0
    print(f"DIFFER rc A={rc_a} B={rc_b}")
    diff = first_difference(out_a, out_b)
    if diff:
        print(diff)
    return 1


def main() -> int:
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "cross-check":
        return cross_check(Path(args[1]))
    if len(args) >= 5 and args[0] == "run":
        rest = args[2:]
        if rest and rest[0] == "--":
            rest = rest[1:]
        sep = rest.index("--")
        return generic(Path(args[1]), rest[:sep], rest[sep + 1:])
    print(__doc__)
    return 64


if __name__ == "__main__":
    sys.exit(main())

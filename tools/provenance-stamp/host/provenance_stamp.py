#!/usr/bin/env python3
"""provenance-stamp host: owns file access and pipes documents through the Stdio-only Blood binary.

  provenance_stamp.py stamp <handler> <in-file> <out-file>
  provenance_stamp.py check <file>     prints the Blood verdict; exit code mirrors it
  provenance_stamp.py verify <file>    independent Python FNV-1a 64 cross-check

The stamp is an FNV-1a 64 checksum, not a cryptographic signature.
Build the binary first: (cd .. && blood build --release --opt 3 -o provenance_stamp)
"""
import subprocess
import sys
from pathlib import Path

BIN = Path(__file__).resolve().parent.parent / "provenance_stamp"
STAMP_PREFIX = "<!-- provenance-stamp v1 "


def run_blood(payload: bytes) -> tuple[int, str]:
    p = subprocess.run([str(BIN)], input=payload, capture_output=True)
    return p.returncode, p.stdout.decode()


def fnv1a64(data: bytes) -> int:
    h = 14695981039346656037
    for b in data:
        h = ((h ^ b) * 1099511628211) % (1 << 64)
    return h


def canonical(text: str) -> str:
    lines = text.splitlines()
    return "\n".join(lines) + ("\n" if lines else "")


def main(argv: list[str]) -> int:
    if len(argv) == 5 and argv[1] == "stamp":
        handler, src, dst = argv[2], Path(argv[3]), Path(argv[4])
        rc, out = run_blood(f"stamp: {handler}\n{src.read_text()}".encode())
        if rc != 0:
            print(f"stamp failed rc={rc}: {out}", file=sys.stderr)
            return rc
        dst.write_text(out)
        print(f"stamped by {handler}: {src} -> {dst}")
        return 0
    if len(argv) == 3 and argv[1] == "check":
        rc, out = run_blood(f"check\n{Path(argv[2]).read_text()}".encode())
        print(out.strip())
        return rc
    if len(argv) == 3 and argv[1] == "verify":
        lines = Path(argv[2]).read_text().splitlines()
        if not lines or not lines[-1].startswith(STAMP_PREFIX):
            print("UNMARKED (python cross-check)")
            return 2
        stamp = lines[-1]
        digest = fnv1a64(canonical("\n".join(lines[:-1])).encode())
        claimed = int(stamp.split("fnv1a64=")[1].split(" ")[0])
        handler = stamp.split("handler=")[1].split(" ")[0]
        ok = digest == claimed and handler != ""
        print(f"MARKED handler={handler} digest_ok={str(ok).lower()} (python cross-check)")
        return 0 if ok else 1
    print(__doc__)
    return 64


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

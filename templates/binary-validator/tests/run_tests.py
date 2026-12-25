"""Runtime + fuzz test harness for binary-validator."""
import json
from pathlib import Path
import random
import struct
import subprocess


MASK64 = (1 << 64) - 1


def fnv1a_frame(header8: bytes, payload: bytes) -> int:
    h = 14695981039346656037
    for b in header8 + payload:
        h = ((h ^ b) * 1099511628211) & MASK64
    return h


def make_frame(payload: bytes, version: int = 1, flags: int = 0) -> bytes:
    header8 = b"BFV1" + struct.pack("<BBH", version, flags, len(payload))
    csum = fnv1a_frame(header8, payload)
    return header8 + struct.pack("<Q", csum) + payload


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    receipt = json.loads((root / "dist" / "build-receipt.json").read_text(encoding="utf-8"))
    binary = root / "dist" / receipt["artifact"]

    valid_frames = [
        make_frame(b""),
        make_frame(b"hello blood", flags=3),
        make_frame(bytes(range(256)), flags=0x0F),
    ]

    # Deterministic structured rejections
    bad_frames = [
        (b"BF", 1),                                    # too short
        (b"XXXX" + make_frame(b"a")[4:], 2),           # bad magic
        (make_frame(b"a", version=2), 3),              # bad version
        (make_frame(b"a", flags=0x10), 4),             # reserved flags
        (b"BFV1" + struct.pack("<BBH", 1, 0, 1025) + b"\x00" * 8, 5),  # payload > 1024
        (make_frame(b"abcd")[:-1], 6),                 # truncated payload
        (make_frame(b"abcd") + b"\x00", 7),            # trailing bytes
        (make_frame(b"abcd")[:-1] + b"Z", 8),          # checksum mismatch
    ]

    # Deterministic fuzz corpus (100 malformed/mutated inputs)
    rng = random.Random(42)
    fuzz_inputs = []
    for _ in range(100):
        mode = rng.randrange(4)
        if mode == 0:
            fuzz_inputs.append(rng.randbytes(rng.randrange(1, 64)).hex())
        elif mode == 1:
            mut = bytearray(make_frame(rng.randbytes(rng.randrange(1, 32))))
            pos = rng.randrange(len(mut))
            mut[pos] ^= 1 << rng.randrange(8)
            fuzz_inputs.append(bytes(mut).hex())
        elif mode == 2:
            fuzz_inputs.append("zz" + rng.randbytes(4).hex())
        else:
            fuzz_inputs.append(make_frame(b"fuzz")[:-rng.randrange(1, 16)].hex())

    all_hex = [f.hex() for f in valid_frames] + [f.hex() for f, _ in bad_frames] + fuzz_inputs
    payload = "\n".join(all_hex) + "\n"
    proc = subprocess.run([str(binary)], input=payload, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"binary crashed or failed (exit {proc.returncode}): {proc.stderr}"

    rows = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip()]
    assert len(rows) == len(all_hex), f"expected {len(all_hex)} rows, got {len(rows)}"

    for i in range(len(valid_frames)):
        assert rows[i]["status"] == "VALID", f"valid frame {i} rejected: {rows[i]}"

    offset = len(valid_frames)
    for i, (_, exp_code) in enumerate(bad_frames):
        row = rows[offset + i]
        assert row["status"] == "REJECT" and row["code"] == exp_code, f"bad frame {i}: exp code {exp_code}, got {row}"

    fuzz_offset = offset + len(bad_frames)
    fuzz_rejected = sum(1 for r in rows[fuzz_offset:] if r["status"] == "REJECT")
    assert fuzz_rejected == len(fuzz_inputs), f"expected all {len(fuzz_inputs)} fuzz inputs rejected, got {fuzz_rejected}"

    print(f"binary-validator: {len(valid_frames)} valid, {len(bad_frames)} structured rejects, {fuzz_rejected}/{len(fuzz_inputs)} fuzz rejects (0 crashes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

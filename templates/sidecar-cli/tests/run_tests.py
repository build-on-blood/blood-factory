"""Runtime test harness for sidecar-cli."""
import json
from pathlib import Path
import subprocess


MASK64 = (1 << 64) - 1


def fnv1a_str(s: str) -> int:
    h = 14695981039346656037
    for b in s.encode("utf-8"):
        h = ((h ^ b) * 1099511628211) & MASK64
    return h


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    receipt = json.loads((root / "dist" / "build-receipt.json").read_text(encoding="utf-8"))
    binary = root / "dist" / receipt["artifact"]

    tasks = [
        {"id": 1, "kind": "health", "payload": "ping"},
        {"id": 2, "kind": "hash", "payload": "blood-factory"},
        {"id": 3, "kind": "audit", "payload": "check-caps"},
        {"id": 4, "kind": "shell", "payload": "whoami"},
    ]
    payload = "\n".join(json.dumps(t) for t in tasks) + "\n{bad\n"

    proc = subprocess.run([str(binary)], input=payload, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"sidecar failed (exit {proc.returncode}): {proc.stderr}"

    rows = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip()]
    assert len(rows) == 5, f"expected 5 rows, got {len(rows)}"

    assert rows[0] == {"id": 1, "lane": "health", "status": "ALLOW", "digest": fnv1a_str("ping"), "ts": 1000}
    assert rows[1] == {"id": 2, "lane": "hash", "status": "ALLOW", "digest": fnv1a_str("blood-factory"), "ts": 1000}
    assert rows[2] == {"id": 3, "lane": "audit", "status": "ALLOW", "digest": fnv1a_str("check-caps"), "ts": 1000}
    assert rows[3]["status"] == "DENY" and rows[3]["lane"] == "unknown" and rows[3]["ts"] == 1000
    assert rows[4]["status"] == "DENY" and rows[4]["reason"] == "bad_json" and rows[4]["ts"] == 1000
    assert "sidecar_summary: processed=5" in proc.stderr

    print("sidecar-cli: 5/5 tasks passed (deterministic injected effects)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

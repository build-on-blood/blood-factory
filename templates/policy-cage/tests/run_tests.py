"""Runtime test harness for policy-cage."""
import json
from pathlib import Path
import subprocess
import sys


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    receipt = json.loads((root / "dist" / "build-receipt.json").read_text(encoding="utf-8"))
    binary = root / "dist" / receipt["artifact"]

    cases = [
        ({"id": 1, "action": "read_file", "target": "/data/public/readme.txt", "amount": 0}, "ALLOW", "allowlisted_public_read"),
        ({"id": 2, "action": "read_file", "target": "/data/public/../../etc/passwd", "amount": 0}, "DENY", "path_traversal"),
        ({"id": 3, "action": "read_file", "target": "/data/public/.env", "amount": 0}, "DENY", "sensitive_path_denied"),
        ({"id": 4, "action": "secret_read", "target": "TOKEN", "amount": 0}, "DENY", "secret_access_forbidden"),
        ({"id": 5, "action": "transfer", "target": "acct:vault1", "amount": 250}, "ALLOW", "allowlisted_transfer"),
        ({"id": 6, "action": "transfer", "target": "acct:vault1", "amount": 1001}, "DENY", "amount_exceeds_limit"),
        ({"id": 7, "action": "transfer", "target": "acct:vault1", "amount": 0}, "DENY", "zero_amount_denied"),
        ({"id": 8, "action": "http_get", "target": "http://169.254.169.254/latest/meta-data/", "amount": 0}, "DENY", "ssrf_target_denied"),
        ({"id": 9, "action": "http_get", "target": "https://api.example.invalid/v1/status", "amount": 0}, "ALLOW", "allowlisted_endpoint"),
        ({"id": 10, "action": "exec", "target": "ls", "amount": 0}, "DENY", "action_not_allowlisted"),
    ]

    lines = [json.dumps(req) for req, _, _ in cases]
    lines.append("{corrupted json line")
    payload = "\n".join(lines) + "\n"

    proc = subprocess.run([str(binary)], input=payload, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"unexpected exit {proc.returncode}: {proc.stderr}"

    out_lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    assert len(out_lines) == len(cases) + 1, f"expected {len(cases)+1} lines, got {len(out_lines)}"

    passed = 0
    for idx, (_, exp_dec, exp_reason) in enumerate(cases):
        row = json.loads(out_lines[idx])
        assert row["decision"] == exp_dec, f"case {idx+1}: expected {exp_dec}, got {row}"
        assert row["reason"] == exp_reason, f"case {idx+1}: expected {exp_reason}, got {row}"
        passed += 1

    bad = json.loads(out_lines[-1])
    assert bad["decision"] == "DENY" and bad["reason"] == "malformed_json", f"bad json case failed: {bad}"
    passed += 1

    assert "policy_summary: allowed=3 denied=8" in proc.stderr, f"unexpected stderr: {proc.stderr!r}"
    print(f"policy-cage: {passed}/{passed} cases passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

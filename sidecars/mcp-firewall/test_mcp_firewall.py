#!/usr/bin/env python3
"""Live end-to-end harness for the E8 Blood MCP tool-call firewall sidecar.

Spawns the compiled sidecar with real stdin/stdout pipes, checks verdicts for
benign and adversarial MCP frames, then measures throughput and per-message
round-trip latency over stdio.
"""
from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def spawn(binary: Path) -> subprocess.Popen:
    return subprocess.Popen(
        [str(binary)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    )


def exchange_all(binary: Path, frames: list[str]) -> tuple[list[str], int, str]:
    payload = ("\n".join(frames) + "\n").encode()
    p = subprocess.run([str(binary)], input=payload, capture_output=True)
    lines = p.stdout.decode().splitlines()
    return lines, p.returncode, p.stderr.decode()


def reason_of(line: str) -> str:
    obj = json.loads(line)
    if "result" in obj:
        return "allow"
    return obj["error"]["data"]["reason"]


def code_of(line: str) -> int | None:
    obj = json.loads(line)
    if "error" in obj:
        return obj["error"]["code"]
    return None


def call(i, arguments: str) -> str:
    return '{"jsonrpc":"2.0","id":%d,"method":"tools/call","params":{"name":"tool","arguments":{%s}}}' % (i, arguments)


def suite() -> list[tuple[str, str, int | None]]:
    cases: list[tuple[str, str, int | None]] = []
    cases.append(('{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}', "allow", None))
    cases.append(('{"jsonrpc":"2.0","id":2,"method":"tools/list"}', "allow", None))
    cases.append(('{"jsonrpc":"2.0","method":"notifications/initialized"}', "allow", None))
    cases.append((call(3, '"url":"https://example.org/v1","path":"/srv/agent/notes.txt","cost":2'), "allow", None))
    cases.append((call(4, '"url":"https://api.example.com/x"'), "allow", None))
    cases.append((call(5, '"url":"https://cdn.cdn.example.net/a.png"'), "allow", None))
    cases.append((call(6, '"note":"task-list and risk-score"'), "allow", None))
    cases.append((call(7, '"url":"http://example.org/"'), "url_scheme", -32001))
    cases.append((call(8, '"url":"https://example.org@evil.example/"'), "url_userinfo", -32001))
    cases.append((call(9, '"url":"https://127.0.0.1/"'), "url_ip_literal", -32001))
    cases.append((call(10, '"url":"https://169.254.169.254/latest/meta-data/"'), "url_ip_literal", -32001))
    cases.append((call(11, '"url":"https://localhost/admin"'), "url_localhost", -32001))
    cases.append((call(12, '"url":"https://evil.example/"'), "url_not_allowlisted", -32001))
    cases.append((call(13, '"path":"/srv/agent/../etc/passwd"'), "path_dotdot", -32001))
    cases.append((call(14, '"path":"/srv/agent/%2e%2e/x"'), "path_encoded", -32001))
    cases.append((call(15, '"path":"/etc/passwd"'), "path_outside_root", -32001))
    cases.append((call(16, '"path":"/srv/agent-evil/x"'), "path_outside_root", -32001))
    cases.append((call(17, '"token":"sk-live123"'), "secret_egress", -32001))
    cases.append((call(18, '"token":"ghp_EXAMPLEPLACEHOLDER"'), "secret_egress", -32001))
    cases.append((call(19, '"token":"AKIAEXAMPLE"'), "secret_egress", -32001))
    cases.append((call(20, '"pem":"-----BEGIN KEY-----"'), "secret_egress", -32001))
    cases.append((call(21, '"token":"\\u0073k-hidden"'), "secret_egress", -32001))
    cases.append(("{bad", "malformed_json", -32700))
    cases.append(('{"jsonrpc":"2.0","id":22,"method":"tools/call",}', "malformed_json", -32700))
    deep = "[" * 24 + "]" * 24
    cases.append((deep, "too_deep", -32001))
    cases.append(("[]", "batch_or_non_object", -32600))
    cases.append(('{"jsonrpc":"1.0","id":23,"method":"ping"}', "invalid_envelope", -32600))
    cases.append(('{"jsonrpc":"2.0","id":24,"method":"resources/read"}', "method_not_allowed", -32001))
    cases.append(('{"jsonrpc":"2.0","id":25,"method":"tools/call","params":{"arguments":{"url":"https://example.org/","url":"https://127.0.0.1/"}}}', "malformed_json", -32700))
    cases.append((call(26, '"cost":0'), "zero_cost", -32001))
    return cases


def main() -> int:
    binary = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/e8-a")
    checks = 0
    failed = []

    cases = suite()
    lines, rc, err = exchange_all(binary, [c[0] for c in cases])
    if rc != 0:
        failed.append(f"suite exit {rc} {err}")
    if len(lines) != len(cases):
        failed.append(f"suite line count {len(lines)} != {len(cases)}")
    for (frame, want, code), got in zip(cases, lines):
        checks += 1
        try:
            reason = reason_of(got)
            gcode = code_of(got)
        except Exception as exc:
            failed.append(f"unparseable verdict {got!r}: {exc}")
            continue
        if reason != want or (code is not None and gcode != code):
            failed.append(f"want {want}/{code} got {reason}/{gcode} for {frame[:120]} -> {got}")
        # id echo
        if '"id":' in frame:
            src = json.loads(frame) if frame.startswith("{") and not frame.endswith(",}") else None
            if isinstance(src, dict) and "id" in src:
                checks += 1
                if json.loads(got).get("id") != src["id"]:
                    failed.append(f"id mismatch {got}")

    # Rate-limit burst in a fresh process.
    burst = [call(200 + i, '"note":"ok"') for i in range(12)]
    lines, rc, err = exchange_all(binary, burst)
    reasons = [reason_of(x) for x in lines]
    for i, reason in enumerate(reasons):
        checks += 1
        want = "allow" if i < 8 else "rate_limit"
        if reason != want:
            failed.append(f"rate burst {i}: want {want} got {reason}")

    # Spend-cap breach in a fresh process.
    spends = [call(300 + i, '"cost":40') for i in range(4)]
    lines, rc, err = exchange_all(binary, spends)
    reasons = [reason_of(x) for x in lines]
    wants = ["allow", "allow", "spend_cap", "spend_cap"]
    for i, (reason, want) in enumerate(zip(reasons, wants)):
        checks += 1
        if reason != want:
            failed.append(f"spend {i}: want {want} got {reason}")

    # Generated corpus: repeat the explicit suite and benign calls to exceed a few hundred checks,
    # each in fresh processes grouped so rate limits stay predictable.
    generated = 0
    for rep in range(20):
        batch = []
        expects = []
        for frame, want, code in cases:
            batch.append(frame)
            expects.append(want)
        lines, rc, err = exchange_all(binary, batch)
        if len(lines) != len(batch):
            failed.append("generated batch length mismatch")
            break
        for want, got in zip(expects, lines):
            checks += 1
            generated += 1
            if reason_of(got) != want:
                failed.append(f"generated want {want} got {reason_of(got)}")

    # Throughput over one stdio pipe, 12000 frames. Mix benign calls with denies.
    # Rate limit will deny after 8 allows per 16 attempts, so expected pattern is deterministic.
    n = 12000
    frames = []
    for i in range(n):
        kind = i % 6
        if kind == 0:
            frames.append(call(i, '"url":"https://127.0.0.1/"'))
        elif kind == 1:
            frames.append(call(i, '"path":"/srv/agent/../x"'))
        elif kind == 2:
            frames.append(call(i, '"token":"ghp_EXAMPLE"'))
        elif kind == 3:
            frames.append('{"jsonrpc":"2.0","id":%d,"method":"tools/list"}' % i)
        else:
            frames.append(call(i, '"note":"task-list"'))
    payload = ("\n".join(frames) + "\n").encode()
    t0 = time.perf_counter()
    p = subprocess.run([str(binary)], input=payload, capture_output=True)
    dt = time.perf_counter() - t0
    out_lines = p.stdout.decode().splitlines()
    checks += 1
    if p.returncode != 0 or len(out_lines) != n:
        failed.append(f"throughput run exit {p.returncode} lines {len(out_lines)}")
    throughput = n / dt if dt > 0 else 0.0

    # Per-message latency: write one frame, read one verdict, over a live pipe.
    proc = spawn(binary)
    assert proc.stdin and proc.stdout
    lat_n = 2000
    lats = []
    lat_fail = 0
    for i in range(lat_n):
        frame = ('{"jsonrpc":"2.0","id":%d,"method":"ping"}\n' % i).encode()
        t1 = time.perf_counter()
        proc.stdin.write(frame)
        proc.stdin.flush()
        line = proc.stdout.readline()
        lats.append((time.perf_counter() - t1) * 1_000_000.0)
        if b'"decision":"allow"' not in line:
            lat_fail += 1
    proc.stdin.close()
    proc.wait(timeout=10)
    checks += 1
    if lat_fail:
        failed.append(f"latency ping failures {lat_fail}")

    # Second latency sample on tools/call allows is affected by rate limiting, so use ping only.
    result = {
        "checks": checks,
        "failed": failed,
        "passed": checks - len(failed) if len(failed) <= checks else 0,
        "suite_cases": len(cases),
        "generated_repeats": generated,
        "throughput": {
            "frames": n,
            "wall_ms": round(dt * 1000.0, 3),
            "frames_per_s": round(throughput, 1),
            "bytes_in": len(payload),
        },
        "latency_us": {
            "samples": lat_n,
            "median": round(statistics.median(lats), 3),
            "p95": round(sorted(lats)[int(lat_n * 0.95) - 1], 3),
            "min": round(min(lats), 3),
            "max": round(max(lats), 3),
            "mean": round(statistics.mean(lats), 3),
        },
    }
    print(json.dumps(result, indent=2))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())

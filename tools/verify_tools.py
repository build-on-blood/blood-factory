#!/usr/bin/env python3
"""Verify the plain-named Blood Grimoire ports under tools/.

For every tool (and the two pure C ABI library packages):
  1. package.blood declares caps explicitly ([.Stdio] for CLI tools, [] for the libraries).
  2. blood check, blood lint, blood test.
  3. Capability negative controls, compiled in an isolated copy of the package:
       - CLI tools: the same source with caps: [] must be rejected (service_wiring, Stdio).
       - every package: an added main that reads std.sys.Env / opens std.sys.Fs must be
         rejected (service_wiring) under the package's declared caps.
       - libraries: an added main that writes std.sys.Stdio must be rejected.
  4. Two clean --release --opt 3 builds with separate fresh --db stores must be byte-identical.
  5. Libraries: two wasm32-unknown-unknown cdylib builds, byte-identical, 0 imports,
     and a Node.js call of the exports checked against an independent JS reference.
  6. CLI integration checks and Python host checks (see cli_checks()).
  7. C caller (dlopen) against both libraries.

Writes tools/verification.json. Evidence class of every number printed: MEASURED.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BLOOD = os.environ.get("BLOOD_BIN") or shutil.which("blood") or str(Path.home() / ".blood/toolchains/v0.0.22/blood")

TOOLS = [
    "provenance-stamp", "secret-scanner", "registry-row-validator", "stream-stats",
    "paired-stream-diff", "format-converter", "surge-rate-limiter", "batch-line-transform",
    "capability-report", "reference-stream-stats", "text-cleanup", "damage-triage-repair",
    "budgeted-burst-scheduler", "degraded-mode-guard",
]
LIBS = ["stream-stats", "paired-stream-diff"]


def run(cmd, cwd=None, inp=None, timeout=300):
    return subprocess.run(cmd, cwd=cwd, input=inp, capture_output=True, timeout=timeout)


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pkg_name(d: Path) -> str:
    return re.search(r'name:\s*"([^"]+)"', (d / "package.blood").read_text()).group(1)


def declared_caps(d: Path):
    m = re.search(r"caps:\s*(\[[^\]]*\])", (d / "package.blood").read_text())
    return m.group(1).replace(" ", "") if m else None


def copy_pkg(src: Path, dst: Path):
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / "package.blood", dst / "package.blood")
    shutil.copytree(src / "src", dst / "src")


def negative_controls(pkg: Path, caps: str, is_lib: bool, work: Path) -> list[dict]:
    results = []
    name = pkg_name(pkg)
    src_file = next((pkg / "src").glob("*.blood"))
    cases = []
    if not is_lib:
        cases.append(("declared_caps_removed", "[]", None, "service_wiring"))
    cases.append(("env_read", caps, "env", "service_wiring"))
    cases.append(("fs_read", caps, "fs", "service_wiring"))
    if is_lib:
        cases.append(("stdio_write", caps, "stdio", "service_wiring"))
    for label, use_caps, inject, expect in cases:
        t = work / f"{pkg.parent.name}-{pkg.name}-{label}"
        if t.exists():
            shutil.rmtree(t)
        copy_pkg(pkg, t)
        text = (t / "package.blood").read_text()
        text = re.sub(r"caps:\s*\[[^\]]*\]", f"caps: {use_caps}", text)
        (t / "package.blood").write_text(text)
        if inject:
            body = {
                "env": 'pub fn main() -> u8 needs { std.sys.Env } {\n    let _ = std.sys.Env.var("HOME")\n    0\n}\n',
                "fs": 'pub fn main() -> u8 needs { std.sys.Fs } {\n    let _ = std.sys.Fs.exists("/etc/hostname")\n    0\n}\n',
                "stdio": 'pub fn main() -> u8 needs { std.sys.Stdio } {\n    let _ = try std.sys.Stdio.write_out("x\\n")\n    0\n}\n',
            }[inject]
            if is_lib:
                body = body  # library has no main; add one
                with (t / "src" / src_file.name).open("a") as fh:
                    fh.write("\n" + body)
                ptxt = (t / "package.blood").read_text().replace("\n}", f'\n    entry: "{name}.main"\n}}', 1)
                (t / "package.blood").write_text(ptxt)
            else:
                s = (t / "src" / src_file.name).read_text()
                start = s.index("pub fn main()")
                end = s.find("\ntest ", start)
                end = len(s) if end < 0 else end
                s = s[:start] + body + s[end:]
                (t / "src" / src_file.name).write_text(s)
        proc = run([BLOOD, "check"], t)
        out = (proc.stdout + proc.stderr).decode(errors="replace")
        diag = next((ln.strip() for ln in out.splitlines() if "service_wiring" in ln or "rejected" in ln), out.strip()[-200:])
        blocked = proc.returncode != 0 and expect in out
        results.append({"control": label, "caps_under_test": use_caps, "exit_code": proc.returncode,
                        "blocked": blocked, "diagnostic": diag[:240]})
    # positive control: unmodified package checks clean
    proc = run([BLOOD, "check"], pkg)
    results.append({"control": "positive_unmodified", "caps_under_test": caps, "exit_code": proc.returncode,
                    "blocked": False, "passes": proc.returncode == 0})
    return results


def dual_build(pkg: Path, emit: str, target: str | None, out_name: str, work: Path) -> dict:
    outs = []
    name = pkg_name(pkg)
    for n in (1, 2):
        d = work / f"build-{pkg.parent.name}-{pkg.name}-{emit}-{target or 'native'}-{n}"
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        cmd = [BLOOD, "build"]
        if emit == "cdylib":
            cmd.append(name)
        cmd += ["--db", str(d / "db"), "-o", str(d / out_name), "--release", "--opt", "3", "--emit", emit]
        if target:
            cmd += ["--target", target]
        proc = run(cmd, pkg)
        if proc.returncode != 0:
            return {"ok": False, "error": (proc.stdout + proc.stderr).decode()[-400:]}
        outs.append(d / out_name)
    h1, h2 = sha256(outs[0]), sha256(outs[1])
    return {"ok": h1 == h2, "bytes": outs[0].stat().st_size, "sha256_build_1": h1, "sha256_build_2": h2,
            "byte_identical": h1 == h2, "artifact": str(outs[0])}


WASM_JS = r'''
const fs = require("fs");
const [,, a, b] = process.argv;
const M = 1n << 64n, MASK = M - 1n;
function load(p) { const m = new WebAssembly.Module(fs.readFileSync(p)); return { imports: WebAssembly.Module.imports(m).length, ex: new WebAssembly.Instance(m, {}).exports, names: WebAssembly.Module.exports(m).map(e => e.name) }; }
const refFold = (acc, x) => ((acc ^ x) * 1099511628211n) & MASK;
const refMix = (x) => { let z = x & MASK; z = ((z ^ (z >> 30n)) * 0xbf58476d1ce4e5b9n) & MASK; z = ((z ^ (z >> 27n)) * 0x94d049bb133111ebn) & MASK; return (z ^ (z >> 31n)) & MASK; };
const u64 = (x) => BigInt.asUintN(64, x);
let s = 88172645463325252n; const rnd = () => { s ^= s << 13n; s &= MASK; s ^= s >> 7n; s ^= s << 17n; s &= MASK; return s; };
const A = load(a), B = load(b);
let checks = 0, pass = 0;
const eq = (x, y) => { checks++; if (x === y) pass++; };
eq(A.imports, 0); eq(B.imports, 0);
eq(u64(A.ex.stream_stats_fold(14695981039346656037n, 97n)), 12638187200555641996n);
eq(u64(A.ex.stream_stats_mix(1n)), 6238072747940578789n);
eq(u64(B.ex.paired_diff_score(5n, 5n)), 0n);
eq(u64(B.ex.paired_diff_score(5n, 7n)), 11822319689431554760n);
eq(u64(B.ex.paired_abs_gap(-3n, 10n)), 13n);
let f = 0, m = 0, p = 0, g = 0; const N = 5000;
for (let i = 0; i < N; i++) {
  const acc = rnd(), x = rnd();
  if (u64(A.ex.stream_stats_fold(acc, x)) === refFold(acc, x)) f++;
  if (u64(A.ex.stream_stats_mix(x)) === refMix(x)) m++;
  const q = BigInt.asIntN(64, rnd()), r = i % 10 === 0 ? q : BigInt.asIntN(64, rnd());
  if (u64(B.ex.paired_diff_score(q, r)) === (refMix(u64(q)) ^ refMix(u64(r)))) p++;
  const d = q >= r ? q - r : r - q; if (u64(B.ex.paired_abs_gap(q, r)) === BigInt.asUintN(64, d)) g++;
}
eq(f, N); eq(m, N); eq(p, N); eq(g, N);
console.log(JSON.stringify({ checks, pass, imports: [A.imports, B.imports], exports: [A.names, B.names], random: { fold: f, mix: m, score: p, gap: g, n: N } }));
'''


class Checks:
    def __init__(self):
        self.rows = []

    def ok(self, name, cond, detail=""):
        self.rows.append({"check": name, "pass": bool(cond), "detail": str(detail)[:200]})
        return bool(cond)

    def count(self):
        return sum(r["pass"] for r in self.rows), len(self.rows)


def cli(binary: Path, data: bytes):
    p = run([str(binary)], inp=data)
    return p.returncode, p.stdout.decode(errors="replace")


def py(args, cwd=None):
    p = run([sys.executable] + args, cwd=cwd)
    return p.returncode, p.stdout.decode(errors="replace")


def cli_checks(bins: dict, tmp: Path) -> Checks:
    c = Checks()
    # provenance-stamp
    b = bins["provenance-stamp"]
    rc, out = cli(b, b"stamp: alice\nhello\n")
    c.ok("provenance-stamp stamps hello", rc == 0 and out == "hello\n<!-- provenance-stamp v1 handler=alice fnv1a64=12230792304413059251 -->\n", out)
    rc2, out2 = cli(b, b"check\n" + out.encode())
    c.ok("provenance-stamp check intact", rc2 == 0 and out2.strip() == "MARKED handler=alice digest_ok=true", out2)
    rc3, out3 = cli(b, b"check\n" + out.replace("hello", "hellp").encode())
    c.ok("provenance-stamp detects edit", rc3 == 1 and "digest_ok=false" in out3, out3)
    rc4, out4 = cli(b, b"check\nhello\n")
    c.ok("provenance-stamp unmarked exit 2", rc4 == 2 and out4.strip() == "UNMARKED", out4)
    doc = tmp / "doc.txt"; doc.write_text("alpha\nbeta\n")
    stamped = tmp / "doc.stamped.txt"
    h = HERE / "provenance-stamp" / "host" / "provenance_stamp.py"
    rc, out = py([str(h), "stamp", "bob", str(doc), str(stamped)])
    c.ok("provenance-stamp host stamp", rc == 0 and stamped.exists(), out)
    rc, out = py([str(h), "check", str(stamped)])
    c.ok("provenance-stamp host check", rc == 0 and "digest_ok=true" in out, out)
    rc, out = py([str(h), "verify", str(stamped)])
    c.ok("provenance-stamp host python cross-check", rc == 0 and "digest_ok=true" in out, out)
    stamped.write_text(stamped.read_text().replace("beta", "betb"))
    rc, out = py([str(h), "verify", str(stamped)])
    c.ok("provenance-stamp host cross-check detects edit", rc == 1, out)

    # secret-scanner (fixtures assembled at runtime so no secret-shaped literal is stored)
    b = bins["secret-scanner"]
    rc, out = cli(b, b"nothing here\nplain text\n")
    c.ok("secret-scanner clean", rc == 0 and out == "CLEAN\n", out)
    fake_gh = "gh" + "p_" + "A" * 36
    fake_aws = "AK" + "IA" + "Z" * 16
    rc, out = cli(b, f"x\nkey = {fake_gh}\n{fake_aws}\n".encode())
    c.ok("secret-scanner finds two kinds", rc == 1 and "kind=github_token" in out and "kind=aws_access_key" in out and "FINDINGS 2" in out, out)
    c.ok("secret-scanner never echoes match", "A" * 36 not in out and "Z" * 16 not in out, out)
    sf = tmp / "scan.txt"; sf.write_text(f"ok\n{fake_gh}\npassword = {'x' * 12}\n")
    hs = HERE / "secret-scanner" / "host" / "secret_scanner.py"
    rc, out = py([str(hs), "scan", str(sf)])
    c.ok("secret-scanner host scan", rc == 1 and "FINDINGS 2" in out, out)
    rc, out = py([str(hs), "verify", str(sf)])
    c.ok("secret-scanner host agrees with python", rc == 0 and "AGREE findings=2" in out, out)
    cf = tmp / "clean.txt"; cf.write_text("all good\n")
    rc, out = py([str(hs), "verify", str(cf)])
    c.ok("secret-scanner host agrees on clean", rc == 0 and "AGREE findings=0" in out, out)

    # registry-row-validator
    b = bins["registry-row-validator"]
    rc, out = cli(b, b"a,https://x,verified\nb,http://x,verified\n")
    c.ok("registry-row-validator verdicts", rc == 1 and "ROW 1 OK" in out and "ROW 2 BAD scheme" in out, out)
    rf = tmp / "rows.txt"
    rf.write_text("alpha,https://example.com/a,verified\nbeta,https://example.com/b,pending\nalpha,https://example.com/c,flagged\ngamma,http://example.com,verified\n,https://example.com,verified\n")
    hr = HERE / "registry-row-validator" / "host" / "registry_rows.py"
    rc, out = py([str(hr), "check", str(rf), "--workers", "3"])
    c.ok("registry-row-validator host report", rc == 1 and "ROW 3 DUPE name=alpha first_seen=line 1" in out and "ROWS 5 OK 3 BAD 2 DUPES 1" in out, out)
    rc, out = py([str(hr), "verify", str(rf)])
    c.ok("registry-row-validator host agrees with python", rc == 0 and "AGREE rows=5" in out, out)
    rc1, out1 = py([str(hr), "check", str(rf), "--workers", "1"])
    rc9, out9 = py([str(hr), "check", str(rf), "--workers", "9"])
    c.ok("registry-row-validator worker count independent", out1 == out == out9 or (out1 == out9), out1 + out9)

    # stream-stats
    b = bins["stream-stats"]
    rc, out = cli(b, b"5\n-3\n10\n")
    c.ok("stream-stats summary", rc == 0 and out.startswith("STATS count=3 sum=12 min=-3 max=10 mean=4 checksum="), out)
    rc, out = cli(b, b"")
    c.ok("stream-stats empty", out.strip() == "STATS count=0", out)

    # paired-stream-diff
    b = bins["paired-stream-diff"]
    rc, out = cli(b, b"5,5\n-3,10\n7,2\n")
    c.ok("paired-stream-diff summary", "PAIRS pairs=3 equal=1 a_wins=1 b_wins=1 divergence=18 bad=0" in out and "diff=12431072908907739727" in out, out)
    rc, out = cli(b, b"4,4\n9,9\n")
    c.ok("paired-stream-diff equal pairs", "equal=2" in out and "divergence=0" in out, out)

    # format-converter
    b = bins["format-converter"]
    rc, out = cli(b, b"convert hex-encode\nhello\n")
    c.ok("format-converter hex-encode", rc == 0 and out.strip() == "68656c6c6f", out)
    rc, out = cli(b, b"convert b64-encode\nhello\n")
    c.ok("format-converter b64-encode", out.strip() == "aGVsbG8=", out)
    rc, out = cli(b, b"convert b64-decode\naGVsbG8=\n")
    c.ok("format-converter b64-decode", out.strip() == "hello", out)
    rc, out = cli(b, b"convert bytes-human\n1536\n")
    c.ok("format-converter bytes-human", out.strip() == "1.5 KiB", out)
    rc, out = cli(b, b"convert secs-duration\n3661\n")
    c.ok("format-converter secs-duration", out.strip() == "1h 1m 1s", out)
    rc, out = cli(b, b"convert nope\nx\n")
    c.ok("format-converter unknown exit 2", rc == 2 and out.startswith("CONVERT unknown conversion=nope"), out)

    # surge-rate-limiter
    b = bins["surge-rate-limiter"]
    rc, out = cli(b, b"limiter capacity=5 refill=0 surge_cap=4 surge_window=10\n0 req 3\n0 req 3\n")
    c.ok("surge-rate-limiter bucket then deny", "GRANT tick=0 cost=3 source=bucket tokens=2 debt=0" in out and "DENY tick=0 cost=3 tokens=2 debt=0" in out, out)
    rc, out = cli(b, b"limiter capacity=5 refill=0 surge_cap=4 surge_window=10\n0 surge\n0 req 3\n0 req 4\n0 req 3\n")
    c.ok("surge-rate-limiter surge borrows", "source=surge" in out and "TOTAL granted=2 denied=1 peak_debt=2" in out, out)

    # batch-line-transform
    b = bins["batch-line-transform"]
    rc, out = cli(b, b"transform: trim,purge\n  hello  \n\n  world\n")
    c.ok("batch-line-transform trim purge", "hello\nworld\nTRANSFORMED in=3 out=2 purged=1" in out, out)
    rc, out = cli(b, b"transform: dedupe,sort\nbeta\nalpha\nbeta\ngamma\n")
    c.ok("batch-line-transform dedupe sort", out.startswith("alpha\nbeta\ngamma\n"), out)
    rc, out = cli(b, b"transform: explode\nx\n")
    c.ok("batch-line-transform unknown op exit 2", rc == 2 and out.strip() == "TRANSFORM unknown op=explode", out)

    # capability-report
    b = bins["capability-report"]
    rc, out = cli(b, b"needs { std.sys.Net, std.sys.Fs }")
    c.ok("capability-report flags net+fs", rc == 1 and "class=open" in out and "STANCE flagged net_with_fs" in out, out)
    hc = HERE / "capability-report" / "host" / "capability_report.py"
    rc, out = py([str(hc), "scan-dir", str(HERE)])
    c.ok("capability-report host scan-dir agrees", rc == 0 and "AGREE on all (14 files)" in out, out)
    c.ok("capability-report sees stdio class on ports", out.count("class=stdio") == 14, out)

    # reference-stream-stats
    ints = tmp / "ints.txt"; ints.write_text("5\n-3\n10\n42\n")
    hx = HERE / "reference-stream-stats" / "host" / "compare_runs.py"
    rc, out = py([str(hx), "cross-check", str(ints)])
    c.ok("reference-stream-stats cross-check agrees", rc == 0 and out.startswith("AGREE"), out)
    rc, out = py([str(hx), "run", str(ints), "--", str(bins["stream-stats"]), "--", str(bins["stream-stats"])])
    c.ok("compare_runs generic identical", rc == 0 and out.startswith("AGREE"), out)
    rc, out = py([str(hx), "run", str(ints), "--", str(bins["stream-stats"]), "--", str(bins["reference-stream-stats"])])
    c.ok("compare_runs generic detects different checksum label", rc == 1 and out.startswith("DIFFER"), out)

    # text-cleanup
    b = bins["text-cleanup"]
    rc, out = cli(b, b"cleanup: all\nhello \r\nworld\r\n\r\n\r\nend")
    c.ok("text-cleanup all", "CLEANUP mends=7" in out and "\r" not in out, repr(out))
    rc, out = cli(b, b"cleanup: weld\nx\n")
    c.ok("text-cleanup unknown op exit 2", rc == 2 and out.strip() == "CLEANUP unknown op=weld", out)

    # damage-triage-repair
    b = bins["damage-triage-repair"]
    rc, out = cli(b, b"triage: threshold=50\nclean line\nwounded \n")
    c.ok("damage-triage-repair mends trailing space", "TRIAGE lines=2 clean=1 mended=1 quarantined=0 damage_total=10" in out, out)
    rc, out = cli(b, b"triage: threshold=50\nok\n\nok\n")
    c.ok("damage-triage-repair quarantines blank", "QUARANTINE line=2 damage=100" in out, out)

    # budgeted-burst-scheduler
    b = bins["budgeted-burst-scheduler"]
    rc, out = cli(b, b"burst: budget=100\nj1 10\nj2 10\nj3 10\n")
    c.ok("budgeted-burst-scheduler summary", "BURST jobs=3 ticks=19 base_ticks=30 saved=11 damage=13 breaks=0" in out, out)
    rc, out = cli(b, b"burst: budget=6\nj1 10\nj2 10\nj3 10\n")
    c.ok("budgeted-burst-scheduler budget break", "breaks=1" in out, out)

    # degraded-mode-guard
    b = bins["degraded-mode-guard"]
    rc, out = cli(b, b"guard: floor=35\nprobe api ok\nprobe db ok\n")
    c.ok("degraded-mode-guard full", rc == 0 and "GUARD health=100 mode=full" in out, out)
    rc, out = cli(b, b"guard: floor=35\nfallback db serve the cached snapshot\nprobe api ok\nprobe db fail\n")
    c.ok("degraded-mode-guard degraded fallback", "mode=degraded" in out and "FALLBACK db -> serve the cached snapshot" in out, out)
    rc, out = cli(b, b"guard: floor=35\nprobe api ok\nprobe db fail\n")
    c.ok("degraded-mode-guard breach exit 1", rc == 1 and "BREACH db no fallback declared" in out and "GUARD BROKEN" in out, out)
    return c


def main():
    version = run([BLOOD, "--version"]).stdout.decode().strip()
    work = Path(tempfile.mkdtemp(prefix="plain-tools-verify-"))
    report = {"blood_version": version, "tools": {}, "libraries": {}, "failures": []}
    total_tests_passed = total_tests = 0
    for t in TOOLS:
        d = HERE / t
        caps = declared_caps(d)
        chk = run([BLOOD, "check"], d)
        lint = run([BLOOD, "lint"], d)
        tst = run([BLOOD, "test"], d)
        tsum = (tst.stdout + tst.stderr).decode().strip().splitlines()[-1]
        m = re.search(r"picked=(\d+).*?passed=(\d+)", tsum)
        picked, passed = int(m.group(1)), int(m.group(2))
        total_tests += picked; total_tests_passed += passed
        negs = negative_controls(d, caps, False, work)
        build = dual_build(d, "exe", None, t.replace("-", "_"), work)
        entry = {"declared_caps": caps, "check": chk.returncode == 0, "lint": (lint.stdout + lint.stderr).decode().strip(),
                 "test_summary": tsum, "tests_passed": passed, "tests_picked": picked,
                 "negative_controls": negs, "build": {k: v for k, v in build.items() if k != "artifact"}}
        report["tools"][t] = entry
        if caps != "[.Stdio]": report["failures"].append(f"{t}: caps {caps}")
        if chk.returncode or tst.returncode or passed != picked: report["failures"].append(f"{t}: check/test")
        if "0 lint findings" not in entry["lint"]: report["failures"].append(f"{t}: lint {entry['lint']}")
        for n in negs:
            if n["control"] == "positive_unmodified":
                if not n.get("passes"): report["failures"].append(f"{t}: positive control failed")
            elif not n["blocked"]:
                report["failures"].append(f"{t}: negative {n['control']} not blocked")
        if not build.get("byte_identical"): report["failures"].append(f"{t}: dual build")
        if build.get("artifact"):
            shutil.copy2(build["artifact"], d / t.replace("-", "_"))
    wasm_paths = {}
    for t in LIBS:
        d = HERE / t / "lib"
        caps = declared_caps(d)
        chk = run([BLOOD, "check"], d)
        lint = run([BLOOD, "lint"], d)
        tst = run([BLOOD, "test"], d)
        tsum = (tst.stdout + tst.stderr).decode().strip().splitlines()[-1]
        m = re.search(r"picked=(\d+).*?passed=(\d+)", tsum)
        picked, passed = int(m.group(1)), int(m.group(2))
        total_tests += picked; total_tests_passed += passed
        negs = negative_controls(d, caps, True, work)
        n = t.replace("-", "_")
        build = dual_build(d, "cdylib", None, f"lib{n}.so", work)
        wasm = dual_build(d, "cdylib", "wasm32-unknown-unknown", f"{n}.wasm", work)
        if build.get("artifact"):
            shutil.copy2(build["artifact"], d / f"lib{n}.so")
        if wasm.get("artifact"):
            wasm_paths[t] = wasm["artifact"]
        report["libraries"][t] = {"declared_caps": caps, "check": chk.returncode == 0,
                                  "lint": (lint.stdout + lint.stderr).decode().strip(), "test_summary": tsum,
                                  "tests_passed": passed, "tests_picked": picked, "negative_controls": negs,
                                  "native_build": {k: v for k, v in build.items() if k != "artifact"},
                                  "wasm_build": {k: v for k, v in wasm.items() if k != "artifact"}}
        if caps != "[]": report["failures"].append(f"{t} lib: caps {caps}")
        if chk.returncode or tst.returncode or passed != picked: report["failures"].append(f"{t} lib: check/test")
        for x in negs:
            if x["control"] != "positive_unmodified" and not x["blocked"]:
                report["failures"].append(f"{t} lib: negative {x['control']} not blocked")
        if not build.get("byte_identical"): report["failures"].append(f"{t} lib: dual build")
        if not wasm.get("byte_identical"): report["failures"].append(f"{t} lib: wasm dual build")

    # Node wasm runtime
    js = work / "wasm_check.cjs"
    js.write_text(WASM_JS)
    wp = run(["node", str(js), wasm_paths["stream-stats"], wasm_paths["paired-stream-diff"]])
    try:
        wj = json.loads(wp.stdout.decode())
    except Exception:
        wj = {"error": (wp.stdout + wp.stderr).decode()[-400:]}
    report["wasm_runtime"] = wj
    if wj.get("checks") != wj.get("pass") or "error" in wj: report["failures"].append("wasm runtime")

    # C caller
    cc = work / "c_caller"
    cb = run(["clang", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror", "-o", str(cc), str(HERE / "c-caller" / "c_caller.c"), "-ldl"])
    cr = run([str(cc), str(HERE / "stream-stats/lib/libstream_stats.so"), str(HERE / "paired-stream-diff/lib/libpaired_stream_diff.so")]) if cb.returncode == 0 else cb
    report["c_caller"] = {"compile_exit": cb.returncode, "exit": cr.returncode, "output": cr.stdout.decode().strip()}
    if cr.returncode != 0: report["failures"].append("c caller")

    # Python ctypes hosts
    pyres = {}
    p = run([sys.executable, str(HERE / "stream-stats/host/stream_stats_lib.py"), "fold", "97", "98"])
    pyres["stream_stats fold 97 98"] = p.stdout.decode().strip()
    if p.stdout.decode().strip() != "620445648566982762": report["failures"].append("python stream fold")
    p = run([sys.executable, str(HERE / "stream-stats/host/stream_stats_lib.py"), "mix", "42"])
    pyres["stream_stats mix 42"] = p.stdout.decode().strip()
    if p.stdout.decode().strip() != "12058926934050108962": report["failures"].append("python stream mix")
    p = run([sys.executable, str(HERE / "paired-stream-diff/host/paired_stream_diff_lib.py"), "score", "5", "7"])
    pyres["paired score 5 7"] = p.stdout.decode().strip()
    if p.stdout.decode().strip() != "11822319689431554760": report["failures"].append("python pair score")
    p = run([sys.executable, str(HERE / "paired-stream-diff/host/paired_stream_diff_lib.py"), "gap", "-3", "10"])
    pyres["paired gap -3 10"] = p.stdout.decode().strip()
    if p.stdout.decode().strip() != "13": report["failures"].append("python pair gap")
    report["python_ctypes_hosts"] = pyres

    bins = {t: HERE / t / t.replace("-", "_") for t in TOOLS}
    cc2 = cli_checks(bins, work)
    p_, n_ = cc2.count()
    report["cli_and_host_checks"] = {"passed": p_, "total": n_, "rows": cc2.rows}
    if p_ != n_: report["failures"].append("cli/host checks")
    report["blood_tests"] = {"passed": total_tests_passed, "picked": total_tests}
    report["verdict"] = "PASS" if not report["failures"] else "FAIL"
    (HERE / "verification.json").write_text(json.dumps(report, indent=2) + "\n")

    print(f"toolchain: {version}")
    for t, e in report["tools"].items():
        nb = sum(1 for x in e["negative_controls"] if x["control"] != "positive_unmodified")
        nbl = sum(1 for x in e["negative_controls"] if x["control"] != "positive_unmodified" and x["blocked"])
        b = e["build"]
        print(f"{t:26} caps={e['declared_caps']:9} test {e['tests_passed']}/{e['tests_picked']} neg {nbl}/{nb} "
              f"exe {b.get('bytes')} bytes identical={b.get('byte_identical')} sha256={b.get('sha256_build_1')}")
    for t, e in report["libraries"].items():
        nb = sum(1 for x in e["negative_controls"] if x["control"] != "positive_unmodified")
        nbl = sum(1 for x in e["negative_controls"] if x["control"] != "positive_unmodified" and x["blocked"])
        b, w = e["native_build"], e["wasm_build"]
        print(f"{t + ' (lib)':26} caps={e['declared_caps']:9} test {e['tests_passed']}/{e['tests_picked']} neg {nbl}/{nb} "
              f"so {b.get('bytes')} bytes identical={b.get('byte_identical')} sha256={b.get('sha256_build_1')} | "
              f"wasm {w.get('bytes')} bytes identical={w.get('byte_identical')} sha256={w.get('sha256_build_1')}")
    print("blood tests total:", report["blood_tests"])
    print("wasm runtime:", json.dumps(wj))
    print("c caller:", report["c_caller"]["output"].replace("\n", " | "))
    print("python ctypes hosts:", pyres)
    print(f"cli/host checks: {p_}/{n_}")
    for r in cc2.rows:
        if not r["pass"]:
            print("  FAIL", r)
    print("failures:", report["failures"])
    print("verdict:", report["verdict"])
    shutil.rmtree(work, ignore_errors=True)
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())

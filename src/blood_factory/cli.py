"""Argument parsing and command dispatch for blood-factory."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

from . import MOTTO, __version__
from .build import BuildError, run_build
from .gate import run_gate
from .spec import SpecError
from .templates import init_project, list_templates
from .toolchain import ToolchainError, resolve_blood_bin


def _has_blood_tests(project_dir: Path) -> bool:
    src_dir = project_dir / "src"
    if not src_dir.is_dir():
        return False
    for f in src_dir.rglob("*.blood"):
        if '\ntest "' in f.read_text(encoding="utf-8") or f.read_text(encoding="utf-8").startswith('test "'):
            return True
    return False


def cmd_templates(args: argparse.Namespace) -> int:
    items = list_templates()
    if args.json:
        print(json.dumps(items, indent=2))
        return 0
    print(f"blood-factory {__version__} — {MOTTO}")
    print(f"Available templates ({len(items)}):")
    for item in items:
        caps = ", ".join(item["allowed_effects"]) if item["allowed_effects"] else "none (caps: [])"
        print(f"  - {item['template']:<18} emit={item['emit']:<6} opt={item['opt']}  caps=[{caps}]")
        if item["description"]:
            print(f"    {item['description']}")
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    out_dir = Path(args.out) if args.out else None
    dest = init_project(args.template, args.name, out_dir)
    if args.json:
        print(json.dumps({"ok": True, "template": args.template, "name": args.name, "path": str(dest)}))
        return 0
    print(f"Scaffolded '{args.name}' from template '{args.template}' -> {dest}")
    print(f"Next: blood-factory verify {dest}")
    return 0


def cmd_gate(args: argparse.Namespace) -> int:
    res = run_gate(Path(args.project_dir))
    if args.json:
        print(json.dumps(res.to_dict(), indent=2))
        return 0 if res.ok else 1

    print(f"[gate] {res.project_dir}")
    caps_label = ", ".join(res.declared_caps) if res.declared_caps else "none"
    print(f"  declared caps: [{caps_label}]")
    print(f"  blood check:   exit {res.project_check_exit}")
    for lc in res.leak_controls:
        status = "PASS (blocked)" if lc.blocked else "FAIL (NOT blocked)"
        print(f"  leak control:  {lc.file} -> {status}, exit={lc.exit_code}, {lc.diagnostic_summary}")
    if res.violations:
        print("  violations:")
        for v in res.violations:
            print(f"    - {v}")
        return 1
    print("  result: PASS")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    receipt = run_build(Path(args.project_dir))
    data = receipt.to_dict()
    if args.json:
        print(json.dumps(data, indent=2))
        return 0
    print(f"[build] {data['name']} ({data['emit']}, opt={data['opt']})")
    print(f"  artifact:     dist/{data['artifact']} ({data['size_bytes']} bytes)")
    print(f"  sha256:       {data['sha256']}")
    repro = "PASS (byte-identical)" if data["reproducible_verified"] else "SKIPPED"
    print(f"  reproducible: {repro}")
    print(f"  compile time: {data['build_1_ms']} ms" + (f" / {data['build_2_ms']} ms" if data["build_2_ms"] is not None else ""))
    print(f"  receipt:      dist/build-receipt.json")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    project_dir = Path(args.project_dir).resolve()
    print(f"=== blood-factory verify: {project_dir.name} ===")
    print(f'"{MOTTO}"')

    # Stage 1: capability gate + leak controls
    gate_res = run_gate(project_dir)
    if not gate_res.ok:
        print("[gate] FAIL")
        for v in gate_res.violations:
            print(f"  - {v}")
        return 1
    print(f"[gate] PASS (leak controls blocked: {len(gate_res.leak_controls)})")

    # Stage 2: reproducible build + receipt
    receipt = run_build(project_dir)
    data = receipt.to_dict()
    print(
        f"[build] PASS dist/{data['artifact']} ({data['size_bytes']} bytes, "
        f"sha256={data['sha256'][:16]}..., repro={'PASS' if data['reproducible_verified'] else 'SKIP'}, "
        f"{data['build_1_ms']} ms / {data['build_2_ms']} ms)"
    )

    # Stage 3: native Blood tests (if present)
    if _has_blood_tests(project_dir):
        blood_bin = resolve_blood_bin(str(data.get("blood_version", "0.0.22").split()[1] if " " in str(data.get("blood_version", "")) else "0.0.22"))
        tproc = subprocess.run(
            [str(blood_bin), "test"],
            cwd=project_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        tline = (tproc.stdout.strip().splitlines() or ["(no output)"])[-1]
        if tproc.returncode != 0:
            print(f"[blood test] FAIL (exit {tproc.returncode})")
            print(tproc.stdout)
            print(tproc.stderr)
            return 1
        print(f"[blood test] PASS ({tline})")

    # Stage 4: Python runtime harness (if present)
    test_script = project_dir / "tests" / "run_tests.py"
    if test_script.is_file():
        rproc = subprocess.run(
            [sys.executable, str(test_script)],
            cwd=project_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if rproc.returncode != 0:
            print(f"[runtime tests] FAIL (exit {rproc.returncode})")
            if rproc.stdout:
                print(rproc.stdout.strip())
            if rproc.stderr:
                print(rproc.stderr.strip())
            return 1
        summary = (rproc.stdout.strip().splitlines() or ["PASS"])[-1]
        print(f"[runtime tests] PASS ({summary})")

    print(f"[verify] ALL CHECKS PASSED — {MOTTO}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="blood-factory",
        description=f"Spec-driven, capability-gated, reproducible Blood builds. {MOTTO}",
    )
    parser.add_argument("--version", action="version", version=f"blood-factory {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_tpl = sub.add_parser("templates", help="List available templates and capability profiles.")
    p_tpl.add_argument("--json", action="store_true", help="Output JSON.")
    p_tpl.set_defaults(func=cmd_templates)

    p_init = sub.add_parser("init", help="Scaffold a new project from a template.")
    p_init.add_argument("template", help="Template name.")
    p_init.add_argument("name", help="Project name.")
    p_init.add_argument("--out", help="Output directory (defaults to ./<name>).")
    p_init.add_argument("--json", action="store_true", help="Output JSON.")
    p_init.set_defaults(func=cmd_init)

    p_gate = sub.add_parser("gate", help="Audit factory.spec.json and run leak-control proofs.")
    p_gate.add_argument("project_dir", help="Path to the Blood project.")
    p_gate.add_argument("--json", action="store_true", help="Output JSON.")
    p_gate.set_defaults(func=cmd_gate)

    p_build = sub.add_parser("build", help="Compile twice and emit MANIFEST.sha256 + build-receipt.json.")
    p_build.add_argument("project_dir", help="Path to the Blood project.")
    p_build.add_argument("--json", action="store_true", help="Output JSON.")
    p_build.set_defaults(func=cmd_build)

    p_verify = sub.add_parser("verify", help="Run gate + reproducible build + tests end-to-end.")
    p_verify.add_argument("project_dir", help="Path to the Blood project.")
    p_verify.set_defaults(func=cmd_verify)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (SpecError, ToolchainError, BuildError, ValueError) as exc:
        print(f"blood-factory error: {exc}", file=sys.stderr)
        return 1

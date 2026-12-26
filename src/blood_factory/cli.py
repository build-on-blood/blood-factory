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
from .install_blood import (
    KNOWN_CAGES,
    VALID_TEMPLATES,
    attach as ib_attach,
    detect_repo as ib_detect,
    install_skills as ib_install_skills,
    scaffold_conversion as ib_scaffold,
    scan_hot_paths as ib_scan,
    verify_lock as ib_verify_lock,
)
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
        blood_bin = resolve_blood_bin(str(data.get("blood_version", "0.0.23").split()[1] if " " in str(data.get("blood_version", "")) else "0.0.23"))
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


def cmd_detect(args: argparse.Namespace) -> int:
    res = ib_detect(Path(args.target_dir))
    if args.json:
        print(json.dumps(res, indent=2))
        return 0
    print(f"[detect] {res['target_dir']} -> runtimes={res['runtimes']} recommended_mode={res['recommended_mode']}")
    return 0


def cmd_attach(args: argparse.Namespace) -> int:
    res = ib_attach(
        Path(args.target_dir),
        mode=args.mode,
        cages=args.cages,
        prebuilt_dir=Path(args.prebuilt_dir) if args.prebuilt_dir else None,
        cages_source=Path(args.cages_source) if args.cages_source else None,
        no_build=args.no_build,
        dry_run=args.dry_run,
    )
    if args.json:
        print(json.dumps(res, indent=2))
        return 0
    print(f"[attach] {res['target_dir']} mode={res['mode']} files={res['file_count']} lock={res['lock_file']}")
    return 0


def cmd_convert(args: argparse.Namespace) -> int:
    if args.scaffold:
        if not args.template:
            raise ValueError("--template is required when using --scaffold")
        res = ib_scaffold(Path(args.target_dir), name=args.scaffold, template=args.template, lang=args.lang, dry_run=args.dry_run)
        if args.json:
            print(json.dumps(res, indent=2))
            return 0
        print(f"[convert --scaffold] {res['module_dir']} template={res['template']} diff_test={res['diff_test']}")
        return 0
    res = ib_scan(Path(args.target_dir))
    if args.json:
        print(json.dumps(res, indent=2))
        return 0
    print(f"[convert --scan-only] {res['target_dir']} files={res['files_scanned']} candidates={res['candidate_count']}")
    return 0


def cmd_install_skills(args: argparse.Namespace) -> int:
    res = ib_install_skills(
        Path(args.target_dir),
        targets=args.targets,
        skills_source=Path(args.skills_source) if args.skills_source else None,
        dry_run=args.dry_run,
    )
    if args.json:
        print(json.dumps(res, indent=2))
        return 0
    print(f"[install-skills] {res['target_dir']} targets={','.join(res['targets'])} skills={len(res['skills'])}")
    return 0


def cmd_verify_lock(args: argparse.Namespace) -> int:
    res = ib_verify_lock(Path(args.target_dir))
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"[verify-lock] {res['target_dir']} -> {'PASS' if res['ok'] else 'FAIL'} (checked={res['checked']})")
        for f in res.get("failures", []):
            print(f"  - {f}")
    return 0 if res["ok"] else 1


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

    p_det = sub.add_parser("detect", help="Auto-detect target repo runtimes and recommended Blood mode.")
    p_det.add_argument("target_dir")
    p_det.add_argument("--json", action="store_true")
    p_det.add_argument("--dry-run", action="store_true")
    p_det.set_defaults(func=cmd_detect)

    p_att = sub.add_parser("attach", help="Attach Blood cages (Wasm/native) or mcp-firewall sidecar.")
    p_att.add_argument("target_dir")
    p_att.add_argument("--mode", choices=("auto", "wasm", "native", "mcp-firewall"), default="auto")
    p_att.add_argument("--cages", default="all", help=f"all or subset of: {', '.join(KNOWN_CAGES)}")
    p_att.add_argument("--prebuilt-dir")
    p_att.add_argument("--cages-source")
    p_att.add_argument("--no-build", action="store_true")
    p_att.add_argument("--json", action="store_true")
    p_att.add_argument("--dry-run", action="store_true")
    p_att.set_defaults(func=cmd_attach)

    p_conv = sub.add_parser("convert", help="Scan for hot-path candidates or scaffold a Blood module + diff test.")
    p_conv.add_argument("target_dir")
    p_conv.add_argument("--scan-only", action="store_true")
    p_conv.add_argument("--scaffold")
    p_conv.add_argument("--template", choices=VALID_TEMPLATES)
    p_conv.add_argument("--lang", choices=("python", "node"))
    p_conv.add_argument("--json", action="store_true")
    p_conv.add_argument("--dry-run", action="store_true")
    p_conv.set_defaults(func=cmd_convert)

    p_sk = sub.add_parser("install-skills", help="Install neutral blood-skills into agent directories and AGENTS.md.")
    p_sk.add_argument("target_dir")
    p_sk.add_argument("--targets", default="cursor,claude,codex,agents-md")
    p_sk.add_argument("--skills-source")
    p_sk.add_argument("--json", action="store_true")
    p_sk.add_argument("--dry-run", action="store_true")
    p_sk.set_defaults(func=cmd_install_skills)

    p_vl = sub.add_parser("verify-lock", help="Verify blood.lock.json SHA256 hashes and 0-import Wasm attestation.")
    p_vl.add_argument("target_dir")
    p_vl.add_argument("--json", action="store_true")
    p_vl.add_argument("--dry-run", action="store_true")
    p_vl.set_defaults(func=cmd_verify_lock)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (SpecError, ToolchainError, BuildError, ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"blood-factory error: {exc}", file=sys.stderr)
        return 1

"""Capability gate: static policy audit + Blood compiler leak-control verification."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Any

from .spec import (
    CAP_TO_MODULE,
    FORBIDDEN_PATTERNS,
    load_spec,
    parse_package_caps,
)
from .toolchain import resolve_blood_bin


LEAK_CAPS_HEADER = re.compile(r"^\s*//\s*factory-caps\s*:\s*\[([^\]]*)\]", re.MULTILINE)
LEAK_EXPECT_DIAG = re.compile(r"^\s*//\s*factory-expect-diag\s*:\s*(\S+)", re.MULTILINE)


@dataclass
class LeakControlResult:
    file: str
    caps: list[str]
    expected_diag: str | None
    exit_code: int
    blocked: bool
    diagnostic_summary: str


@dataclass
class GateResult:
    project_dir: str
    ok: bool
    declared_caps: list[str] | None
    violations: list[str] = field(default_factory=list)
    project_check_exit: int = 0
    project_check_output: str = ""
    leak_controls: list[LeakControlResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_dir": self.project_dir,
            "ok": self.ok,
            "declared_caps": self.declared_caps,
            "violations": self.violations,
            "project_check_exit": self.project_check_exit,
            "leak_controls": [lc.__dict__ for lc in self.leak_controls],
        }


def _strip_comments_preserve_lines(text: str) -> str:
    """Strip // line comments while keeping string literals reasonably intact."""
    out_lines: list[str] = []
    for line in text.splitlines():
        in_str = False
        escaped = False
        cut = len(line)
        for idx, ch in enumerate(line):
            if escaped:
                escaped = False
                continue
            if ch == "\\":
                escaped = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if not in_str and ch == "/" and idx + 1 < len(line) and line[idx + 1] == "/":
                cut = idx
                break
        out_lines.append(line[:cut])
    return "\n".join(out_lines)


def _check_source_forbidden(src_dir: Path, forbidden_effects: list[str]) -> list[str]:
    violations: list[str] = []
    if not src_dir.is_dir():
        return [f"Missing src/ directory: {src_dir}"]

    for blood_file in sorted(src_dir.rglob("*.blood")):
        raw = blood_file.read_text(encoding="utf-8")
        cleaned = _strip_comments_preserve_lines(raw)
        rel = blood_file.name
        for lineno, line in enumerate(cleaned.splitlines(), start=1):
            for effect in forbidden_effects:
                # Check capability module names (e.g. .Fs -> std.sys.Fs)
                mod = CAP_TO_MODULE.get(effect, effect)
                if mod in FORBIDDEN_PATTERNS:
                    if FORBIDDEN_PATTERNS[mod].search(line):
                        violations.append(
                            f"{rel}:{lineno}: forbidden '{effect}' reference matched"
                        )
                elif re.search(rf"(?<![A-Za-z0-9_]){re.escape(mod)}(?![A-Za-z0-9_])", line):
                    violations.append(
                        f"{rel}:{lineno}: forbidden effect '{effect}' ({mod}) referenced"
                    )
    return violations


def _extract_diag_summary(raw_output: str) -> str:
    text = raw_output.strip()
    if not text:
        return "(no compiler output)"
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("{") and '"diagnostics"' in stripped:
            try:
                payload = json.loads(stripped)
                diags = payload.get("diagnostics") or []
                if diags:
                    first = str(diags[0]).splitlines()[0]
                    return first[:220]
            except json.JSONDecodeError:
                pass
    return text.splitlines()[0][:220]


def _run_leak_control(
    blood_bin: Path,
    leak_file: Path,
    default_caps: list[str],
    emit: str,
) -> LeakControlResult:
    source = leak_file.read_text(encoding="utf-8")
    caps_match = LEAK_CAPS_HEADER.search(source)
    if caps_match:
        inner = caps_match.group(1).strip()
        caps = [c.strip() for c in inner.split(",") if c.strip()] if inner else []
    else:
        caps = list(default_caps)

    expect_match = LEAK_EXPECT_DIAG.search(source)
    expected_diag = expect_match.group(1) if expect_match else None

    ns_match = re.search(r"^\s*namespace\s+([A-Za-z0-9_]+)", source, re.MULTILINE)
    pkg_name = ns_match.group(1) if ns_match else "leak_control"
    caps_str = ", ".join(caps)

    with tempfile.TemporaryDirectory(prefix="blood-factory-leak-") as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "src").mkdir(parents=True, exist_ok=True)
        has_main = bool(re.search(r"\bpub\s+fn\s+main\s*\(", source))
        if has_main:
            manifest = (
                "Package {\n"
                f'    name: "{pkg_name}"\n'
                '    version: "0.1.0"\n'
                '    src: "src"\n'
                f'    entry: "{pkg_name}.main"\n'
                f"    caps: [{caps_str}]\n"
                "}\n"
            )
            dst_name = "app.blood"
        else:
            manifest = (
                "Package {\n"
                f'    name: "{pkg_name}"\n'
                '    version: "0.1.0"\n'
                '    src: "src"\n'
                f"    caps: [{caps_str}]\n"
                "}\n"
            )
            dst_name = "lib.blood"

        (tmp_path / "package.blood").write_text(manifest, encoding="utf-8")
        (tmp_path / "src" / dst_name).write_text(source, encoding="utf-8")

        proc = subprocess.run(
            [str(blood_bin), "check", "--json"],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )
        combined = (proc.stdout + "\n" + proc.stderr).strip()
        summary = _extract_diag_summary(combined)

        # Must be a real compiler rejection (exit 1), not CLI usage/no_project (exit 2),
        # and must not be a trivial syntax_error.
        blocked = proc.returncode != 0 and "no_project" not in combined and "syntax_error" not in combined
        if blocked and expected_diag:
            blocked = expected_diag in combined

        return LeakControlResult(
            file=leak_file.name,
            caps=caps,
            expected_diag=expected_diag,
            exit_code=proc.returncode,
            blocked=blocked,
            diagnostic_summary=summary,
        )


def run_gate(project_dir: Path) -> GateResult:
    project_dir = project_dir.resolve()
    spec = load_spec(project_dir)
    blood_bin = resolve_blood_bin(str(spec["blood_version"]))

    allowed: list[str] = list(spec["allowed_effects"])
    forbidden: list[str] = list(spec["forbidden_effects"])
    violations: list[str] = []

    pkg_blood = project_dir / "package.blood"
    declared_caps = parse_package_caps(pkg_blood)
    if declared_caps is None:
        violations.append("package.blood must explicitly declare caps: [...] (fail-closed ceiling)")
        effective_caps: list[str] = []
    else:
        effective_caps = declared_caps
        for cap in declared_caps:
            if cap not in allowed:
                violations.append(f"package.blood declares cap '{cap}' not listed in allowed_effects")
            if cap in forbidden:
                violations.append(f"package.blood declares forbidden cap '{cap}'")

    violations.extend(_check_source_forbidden(project_dir / "src", forbidden))

    # Run Blood compiler check on the real project.
    proc = subprocess.run(
        [str(blood_bin), "check"],
        cwd=project_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    check_out = (proc.stdout + "\n" + proc.stderr).strip()
    if proc.returncode != 0:
        violations.append(f"blood check failed (exit {proc.returncode}): {_extract_diag_summary(check_out)}")

    # Run negative-control leak tests.
    leak_results: list[LeakControlResult] = []
    tests_dir = project_dir / "tests"
    if tests_dir.is_dir():
        for leak_file in sorted(tests_dir.glob("leak_control*.blood")):
            res = _run_leak_control(blood_bin, leak_file, effective_caps, str(spec["emit"]))
            leak_results.append(res)
            if not res.blocked:
                violations.append(
                    f"leak control {res.file} was NOT properly rejected by Blood compiler "
                    f"(exit={res.exit_code}, summary={res.diagnostic_summary})"
                )

    return GateResult(
        project_dir=str(project_dir),
        ok=len(violations) == 0,
        declared_caps=declared_caps,
        violations=violations,
        project_check_exit=proc.returncode,
        project_check_output=check_out,
        leak_controls=leak_results,
    )

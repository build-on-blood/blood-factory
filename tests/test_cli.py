"""Unit and end-to-end tests for the blood-factory CLI."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent
CLI = [sys.executable, str(REPO_ROOT / "bin" / "blood-factory")]


def run_cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [*CLI, *args],
        cwd=cwd or REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class TestBloodFactoryCLI(unittest.TestCase):
    def test_templates_json_lists_five_templates(self) -> None:
        proc = run_cli("templates", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        names = {item["template"] for item in data}
        self.assertEqual(
            names,
            {"policy-cage", "binary-validator", "cdylib-worker", "sidecar-cli", "effect-sandbox"},
        )

    def test_init_and_verify_scaffolded_project(self) -> None:
        with tempfile.TemporaryDirectory(prefix="bf-init-test-") as tmp:
            dest = Path(tmp) / "my-cage"
            init_proc = run_cli("init", "policy-cage", "my-cage", "--out", str(dest))
            self.assertEqual(init_proc.returncode, 0, init_proc.stderr)
            self.assertTrue((dest / "factory.spec.json").is_file())
            self.assertTrue((dest / "package.blood").is_file())

            spec = json.loads((dest / "factory.spec.json").read_text(encoding="utf-8"))
            self.assertEqual(spec["name"], "my-cage")
            self.assertEqual(spec["template"], "policy-cage")
            self.assertIn("namespace my_cage", (dest / "src" / "app.blood").read_text(encoding="utf-8"))

            verify_proc = run_cli("verify", str(dest))
            self.assertEqual(verify_proc.returncode, 0, verify_proc.stdout + verify_proc.stderr)
            receipt = json.loads((dest / "dist" / "build-receipt.json").read_text(encoding="utf-8"))
            self.assertTrue(receipt["reproducible_verified"])
            self.assertEqual(receipt["motto"], "Blood in, Blood out.")

    def test_gate_rejects_forbidden_effect_in_source(self) -> None:
        with tempfile.TemporaryDirectory(prefix="bf-gate-fail-") as tmp:
            dest = Path(tmp) / "bad-cage"
            init_proc = run_cli("init", "policy-cage", "bad-cage", "--out", str(dest))
            self.assertEqual(init_proc.returncode, 0, init_proc.stderr)

            app = dest / "src" / "app.blood"
            src = app.read_text(encoding="utf-8")
            src = src.replace(
                "pub fn evaluate_line(line: str) -> str {",
                'pub fn evaluate_line(line: str) -> str {\n    let _ = std.sys.Fs.read_text("/etc/hosts")',
            )
            app.write_text(src, encoding="utf-8")

            gate_proc = run_cli("gate", str(dest), "--json")
            self.assertNotEqual(gate_proc.returncode, 0, "gate should reject forbidden std.sys.Fs call")
            payload = json.loads(gate_proc.stdout)
            self.assertFalse(payload["ok"])
            self.assertTrue(any(".Fs" in v for v in payload["violations"]), payload["violations"])

    def test_gate_rejects_missing_caps_declaration(self) -> None:
        with tempfile.TemporaryDirectory(prefix="bf-nocaps-") as tmp:
            dest = Path(tmp) / "no-caps"
            init_proc = run_cli("init", "policy-cage", "no-caps", "--out", str(dest))
            self.assertEqual(init_proc.returncode, 0, init_proc.stderr)

            pkg = dest / "package.blood"
            pkg_text = "\n".join(ln for ln in pkg.read_text(encoding="utf-8").splitlines() if "caps:" not in ln) + "\n"
            pkg.write_text(pkg_text, encoding="utf-8")

            gate_proc = run_cli("gate", str(dest), "--json")
            self.assertNotEqual(gate_proc.returncode, 0)
            payload = json.loads(gate_proc.stdout)
            self.assertTrue(any("caps:" in v for v in payload["violations"]), payload["violations"])

    def test_init_and_verify_effect_sandbox_template(self) -> None:
        with tempfile.TemporaryDirectory(prefix="bf-effect-test-") as tmp:
            dest = Path(tmp) / "my-sandbox"
            init_proc = run_cli("init", "effect-sandbox", "my-sandbox", "--out", str(dest))
            self.assertEqual(init_proc.returncode, 0, init_proc.stderr)
            self.assertIn("namespace my_sandbox", (dest / "src" / "app.blood").read_text(encoding="utf-8"))
            verify_proc = run_cli("verify", str(dest))
            self.assertEqual(verify_proc.returncode, 0, verify_proc.stdout + verify_proc.stderr)
            receipt = json.loads((dest / "dist" / "build-receipt.json").read_text(encoding="utf-8"))
            self.assertTrue(receipt["reproducible_verified"])
            self.assertEqual(receipt["motto"], "Blood in, Blood out.")

    def test_init_unknown_template_fails_cleanly(self) -> None:
        proc = run_cli("init", "does-not-exist", "demo")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Unknown template", proc.stderr)


if __name__ == "__main__":
    unittest.main()

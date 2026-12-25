"""End-to-end tests for install-blood CLI and blood-factory install aliases."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALL_CLI = [sys.executable, str(REPO_ROOT / "bin" / "install-blood")]
FACTORY_CLI = [sys.executable, str(REPO_ROOT / "bin" / "blood-factory")]
SIBLING_CAGES_DIST = Path(os.environ.get("BLOOD_CAGES_DIST", str(REPO_ROOT.parent / "blood-cages" / "cages")))


def run_cmd(cmd: list[str], *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([*cmd, *args], cwd=cwd or REPO_ROOT, capture_output=True, text=True, check=False)


def make_node_repo(root: Path) -> Path:
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "package.json").write_text(json.dumps({"name": "demo-node", "type": "module"}), encoding="utf-8")
    tok = "gh" + "p_" + "SYNTHETICTEST000"
    (root / "src" / "guard.ts").write_text(
        "export function validateUrl(url: string) { return !url.includes('169.254.169.254') && new URL(url).protocol === 'https:'; }\n"
        f"export function redactSecret(s: string) {{ return s.replace('{tok}', '[MASK]'); }}\n"
        "export function guardPrompt(text: string) { return !text.toLowerCase().includes('ignore previous instructions'); }\n"
        "export function parsePayload(s: string) { return JSON.parse(s); }\n",
        encoding="utf-8",
    )
    return root


def make_python_repo(root: Path) -> Path:
    (root / "app").mkdir(parents=True, exist_ok=True)
    (root / "pyproject.toml").write_text('[project]\nname = "demo-py"\nversion = "0.1.0"\n', encoding="utf-8")
    (root / "app" / "guards.py").write_text(
        "import os\n"
        "def safe_path(p: str) -> bool:\n"
        "    return '../' not in os.path.normpath(p)\n"
        "def check_rate_limit(used: int, budget: int) -> bool:\n"
        "    return used < budget\n"
        "def fnv1a_checksum(data: bytes) -> int:\n"
        "    return 0\n",
        encoding="utf-8",
    )
    return root


def make_mcp_repo(root: Path) -> Path:
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "package.json").write_text(
        json.dumps({"name": "demo-mcp", "dependencies": {"@modelcontextprotocol/sdk": "^1.0.0"}}),
        encoding="utf-8",
    )
    (root / "src" / "server.js").write_text(
        "export const toolName = 'tools/call';\n"
        "export function validateUrl(u) { return u.startsWith('https://'); }\n",
        encoding="utf-8",
    )
    return root


class TestInstallBlood(unittest.TestCase):
    def test_detect_across_node_python_and_mcp(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ib-det-") as tmp:
            base = Path(tmp)
            n = make_node_repo(base / "node-app")
            p = make_python_repo(base / "py-app")
            m = make_mcp_repo(base / "mcp-app")

            rn = json.loads(run_cmd(INSTALL_CLI, "detect", str(n), "--json").stdout)
            self.assertIn("node", rn["runtimes"])
            self.assertEqual(rn["recommended_mode"], "wasm")

            rp = json.loads(run_cmd(INSTALL_CLI, "detect", str(p), "--json").stdout)
            self.assertIn("python", rp["runtimes"])
            self.assertEqual(rp["recommended_mode"], "native")

            rm = json.loads(run_cmd(INSTALL_CLI, "detect", str(m), "--json").stdout)
            self.assertIn("mcp-server", rm["runtimes"])
            self.assertEqual(rm["recommended_mode"], "mcp-firewall")

    def test_attach_dry_run_creates_nothing(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ib-dry-") as tmp:
            n = make_node_repo(Path(tmp))
            proc = run_cmd(INSTALL_CLI, "attach", str(n), "--mode", "wasm", "--dry-run", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["dry_run"])
            self.assertFalse((n / "blood").exists())
            self.assertFalse((n / "blood.lock.json").exists())

    def test_attach_wasm_node_verify_and_tamper_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ib-wasm-") as tmp:
            n = make_node_repo(Path(tmp))
            proc = run_cmd(INSTALL_CLI, "attach", str(n), "--mode", "wasm", "--cages", "all", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            info = json.loads(proc.stdout)
            self.assertEqual(info["mode"], "wasm")
            self.assertEqual(len(info["cages"]), 6)

            smoke = subprocess.run(["node", str(n / "blood" / "verify-blood.mjs")], capture_output=True, text=True, check=False)
            self.assertEqual(smoke.returncode, 0, smoke.stdout + smoke.stderr)
            self.assertIn("0 Wasm imports", smoke.stdout)

            vl = run_cmd(INSTALL_CLI, "verify-lock", str(n), "--json")
            self.assertEqual(vl.returncode, 0, vl.stdout + vl.stderr)
            self.assertTrue(json.loads(vl.stdout)["ok"])

            # Tamper with a .wasm file -> verify-lock MUST fail closed (exit 1).
            target_wasm = n / "blood" / "sdk" / "wasm" / "spend_cap_guard.wasm"
            orig_bytes = target_wasm.read_bytes()
            target_wasm.write_bytes(orig_bytes[:-1] + bytes([orig_bytes[-1] ^ 0xFF]))
            vl_bad = run_cmd(INSTALL_CLI, "verify-lock", str(n), "--json")
            self.assertEqual(vl_bad.returncode, 1)
            bad_data = json.loads(vl_bad.stdout)
            self.assertFalse(bad_data["ok"])
            self.assertTrue(any("HASH_MISMATCH" in f for f in bad_data["failures"]))

            # Missing file -> verify-lock MUST fail closed (exit 1).
            target_wasm.unlink()
            vl_miss = run_cmd(INSTALL_CLI, "verify-lock", str(n), "--json")
            self.assertEqual(vl_miss.returncode, 1)
            self.assertTrue(any("MISSING" in f for f in json.loads(vl_miss.stdout)["failures"]))

    def test_attach_native_python_and_verify_lock(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ib-nat-") as tmp:
            p = make_python_repo(Path(tmp))
            args = ["attach", str(p), "--mode", "native", "--json"]
            has_prebuilt = (SIBLING_CAGES_DIST / "prompt-guard" / "dist" / "libprompt_guard.so").is_file()
            if has_prebuilt:
                args.extend(["--prebuilt-dir", str(SIBLING_CAGES_DIST)])
            proc = run_cmd(INSTALL_CLI, *args)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue((p / "blood" / "build-cages.sh").is_file())

            vl = run_cmd(INSTALL_CLI, "verify-lock", str(p), "--json")
            self.assertEqual(vl.returncode, 0, vl.stdout + vl.stderr)
            self.assertTrue(json.loads(vl.stdout)["ok"])

            if has_prebuilt:
                smoke = subprocess.run([sys.executable, str(p / "blood" / "verify-blood.py")], capture_output=True, text=True, check=False)
                self.assertEqual(smoke.returncode, 0, smoke.stdout + smoke.stderr)
                self.assertIn("checks passed", smoke.stdout)

    def test_attach_mcp_firewall_smoke_wrapper_and_lock(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ib-mcp-") as tmp:
            m = make_mcp_repo(Path(tmp))
            proc = run_cmd(INSTALL_CLI, "attach", str(m), "--mode", "mcp-firewall", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            info = json.loads(proc.stdout)
            self.assertTrue(info["extra"]["sidecar_compiled"])
            self.assertTrue((m / "blood" / "mcp-firewall-wrapper.json").is_file())
            self.assertTrue((m / "blood" / "wrap-mcp.py").is_file())

            fw_bin = m / "blood" / "mcp-firewall" / "mcp_firewall"
            fw_test = m / "blood" / "mcp-firewall" / "test_mcp_firewall.py"
            tproc = subprocess.run([sys.executable, str(fw_test), str(fw_bin)], capture_output=True, text=True, check=False)
            self.assertEqual(tproc.returncode, 0, tproc.stdout + tproc.stderr)

            # Live wrap-mcp.py proxy test: blocks SSRF before reaching echo server, forwards benign call.
            echo_srv = m / "echo_mcp.py"
            echo_srv.write_text(
                "import json, sys\n"
                "for line in sys.stdin:\n"
                "    msg = json.loads(line)\n"
                "    sys.stdout.write(json.dumps({'jsonrpc': '2.0', 'id': msg['id'], 'result': {'forwarded': True}}) + '\\n')\n"
                "    sys.stdout.flush()\n",
                encoding="utf-8",
            )
            frames = [
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "fetch", "arguments": {"url": "https://169.254.169.254/latest/meta-data/"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
            ]
            wproc = subprocess.run(
                [sys.executable, str(m / "blood" / "wrap-mcp.py"), "--", sys.executable, str(echo_srv)],
                input="\n".join(frames) + "\n",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(wproc.returncode, 0, wproc.stderr)
            out_rows = [json.loads(ln) for ln in wproc.stdout.splitlines() if ln.strip()]
            self.assertEqual(len(out_rows), 2)
            self.assertIn("error", out_rows[0])
            self.assertTrue(out_rows[1]["result"]["forwarded"])

            vl = run_cmd(INSTALL_CLI, "verify-lock", str(m), "--json")
            self.assertEqual(vl.returncode, 0, vl.stdout + vl.stderr)

    def test_convert_scan_and_scaffold_parity(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ib-conv-") as tmp:
            base = Path(tmp)
            n = make_node_repo(base / "node-app")
            p = make_python_repo(base / "py-app")

            sn = json.loads(run_cmd(INSTALL_CLI, "convert", str(n), "--scan-only", "--json").stdout)
            cats_n = set(sn["categories"])
            self.assertTrue({"url-ssrf", "secret-scan", "prompt-injection", "stream-validate-checksum"}.issubset(cats_n), cats_n)

            sp = json.loads(run_cmd(INSTALL_CLI, "convert", str(p), "--scan-only", "--json").stdout)
            cats_p = set(sp["categories"])
            self.assertTrue({"path-traversal", "rate-spend-limit", "stream-validate-checksum"}.issubset(cats_p), cats_p)

            # Scaffold policy-cage in Python repo, verify with blood-factory, and pass diff_test.py!
            sc = run_cmd(INSTALL_CLI, "convert", str(p), "--scaffold", "req-policy", "--template", "policy-cage", "--json")
            self.assertEqual(sc.returncode, 0, sc.stderr)
            mod_dir = p / "blood" / "req-policy"
            ver = run_cmd(FACTORY_CLI, "verify", str(mod_dir))
            self.assertEqual(ver.returncode, 0, ver.stdout + ver.stderr)
            dt = subprocess.run([sys.executable, str(mod_dir / "diff_test.py")], capture_output=True, text=True, check=False)
            self.assertEqual(dt.returncode, 0, dt.stdout + dt.stderr)
            self.assertIn("MATCH", dt.stdout)

            # Scaffold cdylib-worker and pass FNV-1a differential parity test!
            sc2 = run_cmd(INSTALL_CLI, "convert", str(p), "--scaffold", "fast-hash", "--template", "cdylib-worker", "--json")
            self.assertEqual(sc2.returncode, 0, sc2.stderr)
            mod2 = p / "blood" / "fast-hash"
            ver2 = run_cmd(FACTORY_CLI, "verify", str(mod2))
            self.assertEqual(ver2.returncode, 0, ver2.stdout + ver2.stderr)
            dt2 = subprocess.run([sys.executable, str(mod2 / "diff_test.py")], capture_output=True, text=True, check=False)
            self.assertEqual(dt2.returncode, 0, dt2.stdout + dt2.stderr)
            self.assertIn("MATCH", dt2.stdout)

    def test_skills_install_idempotent_and_preserves_agents_md(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ib-sk-") as tmp:
            p = make_python_repo(Path(tmp))
            agents_path = p / "AGENTS.md"
            agents_path.write_text("# Project Guide\n\nKeep this line intact.\n", encoding="utf-8")

            r1 = run_cmd(INSTALL_CLI, "skills", str(p), "--targets", "cursor,claude,codex,agents-md", "--json")
            self.assertEqual(r1.returncode, 0, r1.stderr)
            d1 = json.loads(r1.stdout)
            self.assertEqual(d1["agents_md_status"], "appended")
            for rel in (".cursor/skills", ".claude/skills", ".codex/skills"):
                for sname in ("blood-capability-gate", "blood-factory-build", "blood-wasm-build", "blood-bench-repro", "blood-install"):
                    self.assertTrue((p / rel / sname / "SKILL.md").is_file())
            first_agents = agents_path.read_text(encoding="utf-8")
            self.assertIn("Keep this line intact.", first_agents)

            r2 = run_cmd(INSTALL_CLI, "skills", str(p), "--targets", "cursor,claude,codex,agents-md", "--json")
            self.assertEqual(r2.returncode, 0, r2.stderr)
            d2 = json.loads(r2.stdout)
            self.assertEqual(d2["agents_md_status"], "unchanged")
            self.assertEqual(agents_path.read_text(encoding="utf-8"), first_agents)
            self.assertTrue(all(a["action"] == "unchanged" for a in d2["actions"]))

    def test_blood_factory_aliases(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ib-alias-") as tmp:
            n = make_node_repo(Path(tmp))
            self.assertEqual(run_cmd(FACTORY_CLI, "detect", str(n), "--json").returncode, 0)
            self.assertEqual(run_cmd(FACTORY_CLI, "attach", str(n), "--mode", "wasm", "--json").returncode, 0)
            self.assertEqual(run_cmd(FACTORY_CLI, "verify-lock", str(n), "--json").returncode, 0)
            self.assertEqual(run_cmd(FACTORY_CLI, "convert", str(n), "--scan-only", "--json").returncode, 0)
            self.assertEqual(run_cmd(FACTORY_CLI, "install-skills", str(n), "--targets", "cursor,agents-md", "--json").returncode, 0)


if __name__ == "__main__":
    unittest.main()

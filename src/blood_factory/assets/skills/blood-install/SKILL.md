---
name: blood-install
description: Adopt Blood 0.0.22 into an existing Node/TS, Python, C/C++, Rust, Go, or MCP repository using the install-blood CLI. Covers zero-compiler Wasm drop-in, native ctypes and mcp-firewall sidecar attach, hot-path conversion with differential parity tests, blood.lock.json verification, and universal agent skill installation.
---

# Blood Install

Use this workflow to integrate [Blood](https://github.com/anomalyco/blood) security cages, sidecars, or converted hot-path modules into an existing application without rewriting the entire repository.

Default pinned compiler: Blood `0.0.22` (`#22a8a91f`, store vintage `#97d9c993`). All 6 bundled cages and the `mcp-firewall` sidecar also verify cleanly on Blood `0.0.23` (`#304e45c1`).

## When to Use

- Adding Blood guardrails (`json-depth-guard`, `spend-cap-guard`, `secret-token-scanner`, `rate-window-guard`, `tool-call-guard`, `prompt-guard`) to an existing app.
- Dropping a 0-import WebAssembly cage bundle into a Node.js/TypeScript/web app on a machine with **no Blood compiler**.
- Wiring the `caps: [.Stdio]` `mcp-firewall` sidecar in front of a stdio MCP server.
- Scanning an existing codebase for high-leverage Blood conversion candidates and scaffolding a template with a differential parity test harness.
- Installing the neutral `blood-skills` pack into `.cursor/skills`, `.claude/skills`, `.codex/skills`, or `AGENTS.md`.

## Step 1 — Detect the Repository Runtime

Run detection first (read-only, supports `--json`):

```sh
install-blood detect <target-dir> --json
```

It inspects manifests and source markers to detect `node`, `python`, `c-cpp`, `rust`, `go`, and `mcp-server`, and recommends the safest default mode:

- `mcp-server` -> `--mode mcp-firewall`
- `node` (or web/TS) -> `--mode wasm`
- `python`, `c-cpp`, `rust`, `go` -> `--mode native`

## Step 2 — Choose an Adoption Path

Always pass `--dry-run` first when inspecting changes on an unfamiliar repository.

### Path A: Zero-Compiler Wasm Drop-In (`--mode wasm`)

Copies the prebuilt, hash-verified **0-import** `wasm32-unknown-unknown` cages (`36,721` bytes total for all 6 cages on Blood `0.0.22`), the zero-dependency ESM wrapper (`blood/sdk/blood-cages.mjs`), a smoke test (`blood/verify-blood.mjs`), and `blood.lock.json`.

```sh
install-blood attach <target-dir> --mode wasm --cages all
node <target-dir>/blood/verify-blood.mjs
install-blood verify-lock <target-dir>
```

Target machines need only Node.js (22+); no Blood compiler is required. Each `.wasm` module is structurally inspected to confirm `wasm_imports == 0`.

### Path B: Native `ctypes` Drop-In (`--mode native`)

Installs `blood/sdk/blood_cages.py`, `blood/build-cages.sh`, `blood/verify-blood.py`, and `blood.lock.json`. Copies prebuilt `.so` libraries when `--prebuilt-dir` is supplied (or builds them if `blood` and `--cages-source` are available).

```sh
install-blood attach <target-dir> --mode native --prebuilt-dir <cages-dist-root>
python3 <target-dir>/blood/verify-blood.py
install-blood verify-lock <target-dir>
```

If no `.so` artifacts are present yet, run `blood/build-cages.sh` on a host with Blood `0.0.22` and re-run `install-blood attach` or update the lockfile.

### Path C: MCP Firewall Sidecar (`--mode mcp-firewall`)

Installs the `caps: [.Stdio]` `mcp-firewall` sidecar source, `blood/mcp-firewall-wrapper.json`, `blood/wrap-mcp.py`, and `blood.lock.json`. Compiles `blood/mcp-firewall/mcp_firewall` automatically when `blood` is available (skip with `--no-build`).

```sh
install-blood attach <target-dir> --mode mcp-firewall
python3 <target-dir>/blood/mcp-firewall/test_mcp_firewall.py <target-dir>/blood/mcp-firewall/mcp_firewall
install-blood verify-lock <target-dir>
```

Use `blood/wrap-mcp.py -- <mcp-server-cmd> [args...]` to place the firewall in front of a stdio MCP server so blocked calls never reach the downstream server.

## Step 3 — Hot-Path Conversion (`convert`)

Scan an existing repo for high-leverage Blood conversion candidates across 6 categories: URL/SSRF checks, path traversal checks, secret scanning/redaction, prompt-injection filtering, rate/spend limits, and streaming validation/checksums.

```sh
# Rank candidates without modifying files
install-blood convert <target-dir> --scan-only --json

# Scaffold a Blood module, host adapter stub, and differential parity test
install-blood convert <target-dir> --scaffold my-guard --template policy-cage
```

Available templates: `policy-cage`, `binary-validator`, `cdylib-worker`, `sidecar-cli`, `effect-sandbox`.

Run the generated differential parity test (`blood/<name>/diff_test.py` or `diff_test.mjs`) and prove the Blood implementation matches legacy host behavior on shared test vectors **before** swapping callers over.

## Step 4 — Verify Lockfile Integrity (Fail-Closed)

`install-blood verify-lock <target-dir>` re-hashes every file recorded in `blood.lock.json` and verifies `wasm_imports == 0` on every `.wasm` entry. It exits non-zero on any missing file, hash mismatch, or unexpected Wasm import.

Treat any non-zero exit as a hard stop—do not bypass or silently regenerate the lockfile without auditing what changed.

## Step 5 — Install Universal Agent Skills

Install this skill pack into any combination of coding-agent skill directories (idempotent; preserves unrelated content):

```sh
install-blood skills <target-dir> --targets cursor,claude,codex,agents-md
```

The `AGENTS.md` update is fenced between `<!-- BEGIN BUILD-ON-BLOOD -->` and `<!-- END BUILD-ON-BLOOD -->` markers so repeated runs produce zero diff.

## Capability-Gate & Reproducibility Rules

1. **Start at `caps: []`.** Pure evaluators, scanners, and validators should declare no ambient capabilities. Grant `.Stdio` only to stdio sidecars such as `mcp-firewall`.
2. **Keep negative leak controls.** Every Blood module must keep at least one `leak_control*.blood` test that attempts an undeclared effect and fails `blood check` with `service_wiring` (exit 1).
3. **Require byte-identical dual builds.** Compile twice with separate `--db` stores before shipping native or Wasm artifacts and record SHA256 digests in `blood.lock.json` / `MANIFEST.sha256`.
4. **Separate `MEASURED` from `REPORTED`.** Record compiler version, command, artifact size, SHA256, and test pass counts from actual local runs.

## Related Skills & Tools

- [blood-capability-gate](../blood-capability-gate/SKILL.md) — capability ceilings and compile-time leak controls.
- [blood-factory-build](../blood-factory-build/SKILL.md) — dual-build reproducibility and receipts.
- [blood-wasm-build](../blood-wasm-build/SKILL.md) — 0-import Wasm builds and Node.js checks.
- [blood-bench-repro](../blood-bench-repro/SKILL.md) — cross-runtime benchmark verification.
- CLI aliases inside `blood-factory`: `blood-factory detect`, `blood-factory attach`, `blood-factory convert`, `blood-factory install-skills`, `blood-factory verify-lock`.

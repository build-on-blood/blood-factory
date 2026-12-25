# Installing Blood into Existing Apps (`install-blood`)

> **Blood in, Blood out.** Drop Blood security cages, the `mcp-firewall` sidecar, hot-path conversion harnesses, and agent skills into any existing repository in one command.

`bin/install-blood` is a zero-dependency Python 3.10+ CLI (also available via `blood-factory detect|attach|convert|install-skills|verify-lock`). Every command supports `--json` and `--dry-run`.

Default target compiler: **Blood `0.0.22`** (`#22a8a91f`, store vintage `#97d9c993`). All bundled cages and `mcp-firewall` also verify cleanly on Blood `0.0.23` (`#304e45c1`).

## Quickstart: Node.js / TypeScript (Zero Blood Compiler Required)

Drops in all 6 prebuilt, hash-verified **0-import** `wasm32-unknown-unknown` cages (`36,721` bytes total), the zero-dependency ESM wrapper (`blood/sdk/blood-cages.mjs`), a smoke test (`blood/verify-blood.mjs`), and `blood.lock.json`:

```sh
bin/install-blood detect ./my-node-app --json
bin/install-blood attach ./my-node-app --mode wasm --cages all
node ./my-node-app/blood/verify-blood.mjs
bin/install-blood verify-lock ./my-node-app
```

Included cages:

| Cage | What it guards | Capabilities |
| --- | --- | --- |
| `json-depth-guard` | JSON nesting depth bombs and malformed frames | `caps: []` |
| `spend-cap-guard` | Per-call and batch spend limits with overflow checks | `caps: []` |
| `secret-token-scanner` | Secret prefix detection (`ghp_`, `github_pat_`, `sk-`, `AKIA`, PEM) | `caps: []` |
| `rate-window-guard` | Fixed-window and token-bucket rate limits | `caps: []` |
| `tool-call-guard` | HTTPS URL allowlist/SSRF, `/srv/agent` path jail, tool-arg checks | `caps: []` |
| `prompt-guard` | Prompt-injection, fence-breakout, and bidi control scanning | `caps: []` |

## Quickstart: Python (Native `ctypes`)

Installs `blood/sdk/blood_cages.py`, `blood/build-cages.sh`, `blood/verify-blood.py`, and `blood.lock.json`:

```sh
bin/install-blood attach ./my-py-app --mode native --prebuilt-dir /path/to/blood-cages/cages
python3 ./my-py-app/blood/verify-blood.py
bin/install-blood verify-lock ./my-py-app
```

If you do not have prebuilt `.so` files, run `./my-py-app/blood/build-cages.sh /path/to/blood-cages` on a host with Blood `0.0.22`.

## Quickstart: MCP Servers (`mcp-firewall` Sidecar)

Installs the `caps: [.Stdio]` `mcp-firewall` sidecar (and compiles `blood/mcp-firewall/mcp_firewall` automatically if `blood` is installed), plus `blood/mcp-firewall-wrapper.json` and `blood/wrap-mcp.py`:

```sh
bin/install-blood attach ./my-mcp-server --mode mcp-firewall
python3 ./my-mcp-server/blood/mcp-firewall/test_mcp_firewall.py ./my-mcp-server/blood/mcp-firewall/mcp_firewall
bin/install-blood verify-lock ./my-mcp-server
```

Route an MCP server through the firewall:

```sh
python3 ./my-mcp-server/blood/wrap-mcp.py -- <your-mcp-server-command> [args...]
```

## Hot-Path Conversion (`convert`)

Scan any repository across 6 high-leverage Blood categories (URL/SSRF, path traversal, secret scanning, prompt injection, rate/spend limits, streaming validation/checksums):

```sh
bin/install-blood convert ./my-app --scan-only --json
```

Scaffold a template module under `blood/<name>/` with a host adapter stub and differential parity test harness:

```sh
bin/install-blood convert ./my-app --scaffold req-policy --template policy-cage
bin/blood-factory verify ./my-app/blood/req-policy
python3 ./my-app/blood/req-policy/diff_test.py
```

Available templates: `policy-cage`, `binary-validator`, `cdylib-worker`, `sidecar-cli`, `effect-sandbox`.

## Fail-Closed Lockfile Verification (`verify-lock`)

Re-hashes every file in `blood.lock.json` and structurally verifies `wasm_imports == 0` for every `.wasm` module. Exits `0` only on a 100% match; exits `1` on any missing file, hash mismatch, size mismatch, or non-zero Wasm import count.

## Universal Agent Skill Installer (`skills`)

Install all 5 neutral MIT `blood-skills` (`blood-capability-gate`, `blood-factory-build`, `blood-wasm-build`, `blood-bench-repro`, `blood-install`) idempotently into coding-agent directories and `AGENTS.md`:

```sh
bin/install-blood skills ./my-app --targets cursor,claude,codex,agents-md
```

The `AGENTS.md` block is fenced between `<!-- BEGIN BUILD-ON-BLOOD -->` and `<!-- END BUILD-ON-BLOOD -->` markers so unrelated instructions are preserved and repeated runs produce zero diff.

## License

MIT. Bundled `blood-cages` Wasm/SDK provenance is documented in `src/blood_factory/assets/cages/NOTICE.md`.

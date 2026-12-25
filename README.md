# Blood Factory

> **Blood in, Blood out.**

A neutral, open-source starter factory for turning declarative capability specs into compile-gated, byte-reproducible, tested [Blood](https://github.com/anomalyco/blood) artifacts.

Part of **BoB (Build on Blood)** — an independent, Blood-focused open-source organization.

## Pipeline

```text
factory.spec.json + package.blood + src/*.blood
                    |
                    v
         [1] Capability Gate
             - caps: [...] matches allowed_effects
             - static scan blocks forbidden effects & escape hatches
             - blood check exits 0
             - tests/leak_control*.blood MUST fail check (exit 1, service_wiring)
                    |
                    v
         [2] Reproducible Dual Build (--release --opt s)
             - Build 1 into clean temp dir + fresh --db store
             - Build 2 into clean temp dir + fresh --db store
             - Assert SHA256(build 1) == SHA256(build 2)
             - Emit dist/MANIFEST.sha256 + dist/build-receipt.json
                    |
                    v
         [3] Native & Runtime Verification
             - blood test (deterministic provide fake-effect tests)
             - tests/run_tests.py (JSONL, fuzz corpus, or ctypes trap firewall)
                    |
                    v
         Verified Artifact + Receipt ("Blood in, Blood out.")
```

## 2-Minute Quickstart

Requires Blood `0.0.22`, Clang 16+, and Python 3.10+ (zero external Python packages). See [TOOLCHAIN.md](TOOLCHAIN.md).

```sh
# List starter templates and capability envelopes
python3 bin/blood-factory templates

# Scaffold a new project
python3 bin/blood-factory init policy-cage my-cage --out /tmp/my-cage

# Gate, dual-build reproducibly, and run all tests
python3 bin/blood-factory verify /tmp/my-cage

# Verify the entire repository
make verify
```

## Drop-In Installer (`install-blood`)

Attach verified 0-import Wasm cages, native `ctypes` libraries, or the `caps: [.Stdio]` `mcp-firewall` sidecar to any existing repo — plus hot-path scanning, template scaffolding with differential parity tests, and universal coding-agent skill installation. See [docs/INSTALL-BLOOD.md](docs/INSTALL-BLOOD.md).

```sh
bin/install-blood detect ./my-app --json
bin/install-blood attach ./my-app --mode wasm
bin/install-blood verify-lock ./my-app
bin/install-blood skills ./my-app --targets cursor,claude,codex,agents-md
```

## Starter Templates

| Template | Purpose | `emit` | `opt` | Declared `caps` |
| --- | --- | --- | --- | --- |
| `policy-cage` | Pure zero-IO policy evaluator with Stdio JSONL harness | `exe` | `s` | `[.Stdio]` |
| `binary-validator` | Bounds-checked `BFV1` binary frame validator + fuzz corpus | `exe` | `s` | `[.Stdio]` |
| `cdylib-worker` | Zero-capability C-ABI shared library + Python `ctypes` trap tests | `cdylib` | `s` | `[]` |
| `effect-sandbox` | Zero-capability (`caps: []`) algebraic effect-handler (`provide { ... }`) deterministic sandbox with replay and fault-injection tests | `[]` | `exe` |
| `sidecar-cli` | Low-RAM CLI worker with explicit `needs` / `provide` fake-effect tests | `exe` | `s` | `[.Stdio]` |

## `MEASURED` Verification Results

Captured locally with `blood 0.0.22 (#22a8a91f, store vintage #97d9c993)`, Debian Clang `19.1.7`, Python `3.13.5`, running the exact `Makefile` recipe commands from a clean state:

| Template | Artifact | Size (bytes) | Build 1 / Build 2 (ms) | Repro (SHA256) | Leak Controls | `blood test` | Runtime Tests |
| --- | --- | ---: | ---: | --- | --- | --- | --- |
| `policy-cage` | `policy_cage` | 147,824 | 580.30 / 581.48 | PASS (`3bcea9f8fc645c71...`) | 2/2 blocked (exit 1) | 4/4 PASS | 11/11 PASS |
| `binary-validator` | `binary_validator` | 110,448 | 439.93 / 529.22 | PASS (`fd302010d20a5986...`) | 1/1 blocked (exit 1) | 4/4 PASS | 3 valid, 8 rejects, 100/100 fuzz (0 crashes) |
| `cdylib-worker` | `libcdylib_worker.so` | 46,992 | 468.84 / 485.43 | PASS (`1b3c1d2a870f6753...`) | 1/1 blocked (exit 1) | 2/2 PASS | 15/15 `ctypes` PASS (`div_trap=2`, `null_trap=9`, recovery OK) |
| `sidecar-cli` | `sidecar_cli` | 140,528 | 597.77 / 691.39 | PASS (`a9df4c67f086e07a...`) | 1/1 blocked (exit 1) | 2/2 PASS | 5/5 PASS (deterministic injected effects) |

CLI unit tests (`python3 -m unittest discover -s tests -v`): **5/5 PASS** (`4.180s`), covering `templates --json`, end-to-end `init` + `verify`, forbidden-effect gate rejection, missing-`caps` gate rejection, and unknown-template handling.

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — pipeline design, package layout, `factory.spec.json` schema
- [TOOLCHAIN.md](TOOLCHAIN.md) — pinned Blood `0.0.22`, compiler resolution, build notes
- [SECURITY.md](SECURITY.md) — threat model and honest boundaries
- [CONTRIBUTING.md](CONTRIBUTING.md) — local setup, template checklist, PR guide
- [docs/GOOD-FIRST-ISSUES.md](docs/GOOD-FIRST-ISSUES.md) — six starter contributor tasks
- [ROADMAP.md](ROADMAP.md) & [CHANGELOG.md](CHANGELOG.md)
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) — Contributor Covenant v2.1

## Links & License

- Upstream language & compiler: [anomalyco/blood](https://github.com/anomalyco/blood)
- Repository: `https://github.com/build-on-blood/blood-factory`
- License: [MIT](LICENSE) — Copyright (c) 2026 Build on Blood (BoB) Contributors

## Plain-named tools

[tools/](tools/) holds fourteen small Blood command-line tools ported from the Blood Grimoire organization and renamed with plain names, plus two pure `caps: []` C ABI library packages. See [tools/README.md](tools/README.md) for the name mapping and [tools/RECEIPTS.md](tools/RECEIPTS.md) for measured results. Verify them with `python3 tools/verify_tools.py`.

## Sidecars

- [`sidecars/mcp-firewall/`](sidecars/mcp-firewall/): capability-gated (`caps: [.Stdio]`) MCP JSON-RPC 2.0 tool-call firewall sidecar (SSRF, path traversal, secret egress, JSON depth bomb, spend cap, and attempt-window rate limit). Measured `673/673` live stdio checks, `12,000` frames in `14.795 ms` (~`811,111` frames/s), `53.238 µs` median ping round trip.

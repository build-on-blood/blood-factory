# Architecture

Blood Factory turns a declarative capability specification (`factory.spec.json`) into a gated, reproducibly built, tested Blood artifact with cryptographic receipts.

## Design Principles

1. **Fail-closed capabilities** — Every project must declare an explicit `caps: [...]` ceiling in `package.blood`. Omitting `caps` fails the factory gate.
2. **Prove negative controls at compile time** — Static string checks are never trusted alone. Every `tests/leak_control*.blood` file is compiled in an isolated temporary Blood package with the project's capability ceiling (or a stricter `// factory-caps: [...]` header). The gate passes only if the Blood compiler rejects the leak with a real diagnostic (never `no_project` or `syntax_error`).
3. **Reproducible by construction** — Every build executes twice into clean temporary directories with independent `--db` stores. Both outputs must produce identical SHA256 digests before artifacts are promoted to `dist/`.
4. **Zero external Python dependencies** — The CLI uses only the Python 3 standard library so CI, air-gapped runners, and contributors can run `make verify` immediately.
5. **Neutral ecosystem foundation** — Templates are self-contained, MIT-licensed starting points aligned with upstream Blood `0.0.22`.

## Package Layout

```text
bin/blood-factory          Executable CLI wrapper
src/blood_factory/
  __init__.py              Version and motto constants
  cli.py                   Subcommands: templates, init, gate, build, verify
  spec.py                  factory.spec.json and package.blood parser/validator
  gate.py                  Static audit, blood check, and leak-control compiler proof
  build.py                 Dual clean-store build, SHA256 manifest, build receipt
  templates.py             Template discovery and project scaffolding
  toolchain.py             Compiler resolution (BLOOD_BIN -> PATH -> ~/.blood)
templates/
  policy-cage/             Pure policy evaluator + Stdio JSONL harness
  binary-validator/        Bounds-checked BFV1 binary frame validator + fuzz corpus
  cdylib-worker/           Zero-capability (caps: []) C-ABI shared library + ctypes tests
  sidecar-cli/             Low-RAM --opt s worker with needs/provide fake-effect tests
tests/
  test_cli.py              CLI unit and end-to-end init/gate/verify tests
```

## `factory.spec.json` Schema

| Field | Type | Meaning |
| --- | --- | --- |
| `name` | string | Human-readable project name |
| `template` | string | Source template identifier |
| `blood_version` | string | Pinned Blood compiler version (e.g. `"0.0.22"`) |
| `allowed_effects` | string[] | Permitted Blood capability atoms (e.g. `[".Stdio"]` or `[]`) |
| `forbidden_effects` | string[] | Disallowed capability atoms and escape hatches (`std.Unsafe`, `std.os.Libc`, `extern service`) |
| `emit` | string | One of `exe`, `cdylib`, `dylib`, `staticlib`, `ir` |
| `opt` | string | Blood optimization level: `0`, `1`, `2`, `3`, `s`, `z` |
| `reproducible` | boolean | Require byte-identical SHA256 across two clean builds |

## Build Receipt (`dist/build-receipt.json`)

Every successful `blood-factory build` emits `dist/MANIFEST.sha256` and `dist/build-receipt.json` recording the tool version, motto, Blood version string, capability envelope, artifact filename, byte size, SHA256 hashes from both builds, reproducibility verdict, compile durations (ms), and UTC build timestamp.

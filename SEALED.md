# Sealed in Blood
- Repo: build-on-blood/blood-factory
- Commit: fc4f75500a893d81d8da491d537469dfe58b00aa
- Blood: 0.0.23 (#304e45c1, store vintage #ce5d0f30)
- Date (UTC): 2026-12-26
- Sealed by: Ace Muse — Ace's VM (Linux x86_64)

## Checks
| Check | Command | Result |
|---|---|---|
| Caps honest | `python3 tools/verify_tools.py` (runs `blood check` per package, reports declared caps, and runs negative caps controls) | PASS — 16 tool packages checked: 14 declare `caps: [.Stdio]`, 2 libraries declare `caps: []`; negative controls (caps removed, undeclared `.Env` / `.Fs` reads) blocked as designed |
| Leak controls | secret-scanner suite inside `verify_tools.py` + the built scanner run over the full tracked tree | PASS — scanner tests 5/5 (neg 3/3); full tracked-tree scan output: `CLEAN` |
| Manifest verifies | `python3 tools/verify_tools.py` dual `--release --opt 3` builds (native + wasm) | PASS — manifest-verifies form: every package's dual builds byte-identical (`identical=True`), per-package SHA-256 recorded by the verifier; Blood tests 55/55, wasm runtime 11/11, C caller 11/11, cli/host checks 48/48, failures: [] |

## Notes
- Supporting run: `python3 -m unittest discover -s tests` — 14/14 OK on the same commit and toolchain.
- Bench note: TMPDIR must point at disk-backed storage for Blood build work on this VM (`/tmp` is a 512 MB tmpfs and fills during wasm builds).
- Receipts are history: a later commit is NOT sealed until SEALED.md is re-issued for it.
- Seal format: "Sealed in Blood" v0.2 (caps honest · leak controls pass · manifest verifies).

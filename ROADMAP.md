# Roadmap

## v0.1.0 (Current)

- Zero-dependency Python 3 `blood-factory` CLI (`templates`, `init`, `gate`, `build`, `verify`).
- Four live-verified Blood `0.0.22` templates (`policy-cage`, `binary-validator`, `cdylib-worker`, `sidecar-cli`).
- Compile-time negative-control leak proofs and dual clean-store SHA256 reproducibility receipts.
- Open-source governance, CI workflow, and starter contributor issues.

## v0.2.0 (Planned)

- `blood-factory diff-receipt` command to verify two receipts or artifacts independently across machines.
- `blood-factory check-env` diagnostic command checking Blood version, Clang version, and host target triple.
- Additional ecosystem templates: `wasm-filter`, `jsonl-normalizer`, `config-validator`, `staticlib-embed`.
- Signed attestations (SLSA-style provenance envelope derived from `build-receipt.json`).

## v0.3.0 (Exploratory)

- Cross-compilation matrix verification (Linux x86_64, Linux arm64, macOS arm64, WebAssembly).
- Dependency `Grant` and `Dep.caps` audit rules for multi-package Blood workspaces.
- Optional fuzz-duration harness integrating `blood test --fuzz`.

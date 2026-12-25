# Changelog

All notable changes to this project will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-25

### Added

- Zero-dependency Python 3 CLI (`bin/blood-factory`) with `templates`, `init`, `gate`, `build`, and `verify`.
- Declarative `factory.spec.json` validation paired with explicit `package.blood` `caps: [...]` enforcement.
- Automated compile-time negative-control verification (`tests/leak_control*.blood`).
- Dual clean-store reproducible build verification emitting `dist/MANIFEST.sha256` and `dist/build-receipt.json` with the motto `"Blood in, Blood out."`.
- Four live-compiled, live-tested Blood `0.0.22` templates: `policy-cage`, `binary-validator`, `cdylib-worker`, and `sidecar-cli`.
- CLI unit and end-to-end tests in `tests/test_cli.py`.
- Open-source repository scaffolding: `ARCHITECTURE.md`, `TOOLCHAIN.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `ROADMAP.md`, `docs/GOOD-FIRST-ISSUES.md`, and GitHub templates/workflow.

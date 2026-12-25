# Good First Issues

Six concrete, self-contained tasks sized for a first pull request to Blood Factory.

---

## 1. Add `blood-factory check-env` command

- **Goal**: Add a subcommand that prints resolved `BLOOD_BIN`, exact `blood --version`, `clang --version`, Python version, and exit status `0` when ready (non-zero if missing).
- **Files**: `src/blood_factory/cli.py`, `src/blood_factory/toolchain.py`, `tests/test_cli.py`.
- **Done when**: `python3 bin/blood-factory check-env --json` outputs structured tool versions and unit tests cover missing `BLOOD_BIN`.

## 2. Add `templates/config-validator/` starter template

- **Goal**: Build a `caps: [.Stdio]` Blood template that validates a small strict JSON config (port range, non-empty host allowlist, max timeout, no unknown keys) with native `blood test` coverage and a `leak_control.blood`.
- **Files**: `templates/config-validator/`, `Makefile`.
- **Done when**: `python3 bin/blood-factory verify templates/config-validator` passes with reproducible SHA256.

## 3. Add `templates/jsonl-normalizer/` starter template

- **Goal**: Build a fast streaming JSONL normalizer/redactor that drops control characters, enforces max line length, strips disallowed keys, and runs with zero FS/Net/Env capabilities.
- **Files**: `templates/jsonl-normalizer/`, `Makefile`.
- **Done when**: `verify` passes including malformed UTF-8 and oversized-line test cases.

## 4. Add `blood-factory verify-receipt <dist_dir>`

- **Goal**: Independently re-hash every file listed in `dist/MANIFEST.sha256`, confirm it matches `dist/build-receipt.json`, and return exit code `0` only if all digests match and no extra unexpected artifact is present.
- **Files**: `src/blood_factory/build.py`, `src/blood_factory/cli.py`, `tests/test_cli.py`.
- **Done when**: Corrupted artifacts and tampered receipts both exit non-zero in unit tests.

## 5. Expand `binary-validator` with truncated header property checks

- **Goal**: Extend `templates/binary-validator/tests/run_tests.py` to systematically test every prefix length `1..15` of a valid `BFV1` frame and verify exact error code `1` with zero crashes.
- **Files**: `templates/binary-validator/tests/run_tests.py`.
- **Done when**: Prefix sweep assertions pass and `verify` stays green.

## 6. Add `--no-build` or `--keep-temp` debug flag to `blood-factory gate`

- **Goal**: Allow template authors debugging a failing `leak_control*.blood` file to print the full raw compiler diagnostic list and optionally retain the temporary package directory for inspection.
- **Files**: `src/blood_factory/gate.py`, `src/blood_factory/cli.py`, `tests/test_cli.py`.
- **Done when**: `--verbose` shows full JSON diagnostic lines and unit tests verify the flag.

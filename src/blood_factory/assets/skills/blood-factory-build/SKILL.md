---
name: blood-factory-build
description: Build, verify byte-identical reproducibility, test, and package Blood 0.0.22 executables and cdylib shared libraries with SHA256 manifests and receipts. Use when compiling Blood artifacts for release, CI, or ecosystem templates.
---

# Blood Factory Build

Use this workflow to turn a capability-gated Blood `0.0.22` project into a reproducibly verified artifact with `dist/MANIFEST.sha256` and `dist/build-receipt.json`.

## When to Use

- Building a Blood `exe` or `cdylib` artifact for release or benchmark reporting.
- Verifying deterministic reproducibility across two clean compiler stores.
- Scaffolding a new Blood project from a template and running end-to-end verification.
- Debugging `blood build --emit cdylib` or C-ABI `ctypes` trap-firewall tests.

## Toolchain Resolution

Resolve the Blood compiler in this order (never hardcode user-specific home paths):

1. `BLOOD_BIN` environment variable
2. `blood` on `PATH`
3. `~/.blood/toolchains/v0.0.22/blood`
4. `~/.blood/bin/blood`

Verify the pinned version before reporting results:

```sh
blood --version
# blood 0.0.22 (#22a8a91f, store vintage #97d9c993)
```

## Reproducible Build Procedure

1. **Gate first.** Run `blood check` inside the project directory and confirm all `tests/leak_control*.blood` negative controls fail check with `service_wiring`.
2. **Build twice into isolated temp directories with separate `--db` stores.**
   - For executables with `entry:` in `package.blood`:
     ```sh
     blood build --db "$TMP1/db" -o "$TMP1/$NAME" --release --opt s
     blood build --db "$TMP2/db" -o "$TMP2/$NAME" --release --opt s
     ```
   - For libraries (`--emit cdylib`, `dylib`, `staticlib`) without `entry:` in `package.blood`, pass the **package name** as the positional argument:
     ```sh
     blood build "$PKG_NAME" --db "$TMP1/db" -o "$TMP1/lib$PKG_NAME.so" \
       --release --opt s --emit cdylib --emit-header "$TMP1/lib$PKG_NAME.h"
     ```
3. **Assert byte-identical SHA256.** Compute SHA256 on both outputs. Promote to `dist/` only when both digests match exactly.
4. **Emit receipts.** Write `dist/MANIFEST.sha256` and `dist/build-receipt.json` with artifact filename, byte size, SHA256 digests, reproducibility verdict, compile times (ms), Blood version string, and declared capability envelope.
5. **Run native and runtime tests.**
   - Run `blood test` inside the project directory for unit tests and deterministic `provide` fake-effect tests.
   - Run `tests/run_tests.py` against the exact artifact in `dist/` (never an older build).

## Verified Blood `0.0.22` Gotchas

- **Library builds without `entry:` require the package name.** Running `blood build --emit cdylib` with no positional arg fails with exit 2 (`package.blood has no entry: field`). Passing `src/lib.blood` fails with `not found: definition src/lib.blood`. Pass the `name` from `package.blood`.
- **Fresh `--db` proves true determinism.** Reusing the default `.blood/` store can serve cached artifacts and mask nondeterminism. Always test two separate `--db` directories.
- **`ctypes` C-ABI lifecycle and trap firewall.** On every foreign thread calling into a Blood `cdylib`, call `blood_thread_enter()` before invoking exported functions and `blood_thread_leave()` on exit. Test both a valid call, a trap case (such as divide-by-zero or NULL slice with non-zero length) checking `blood_last_trap_code() != 0`, and a healthy follow-up call confirming `blood_last_trap_code() == 0`.
- **Skip empty stdin lines cleanly or avoid empty fuzz inputs.** Line-oriented harnesses that ignore blank lines should test empty-byte slices in native `blood test` blocks rather than relying on empty lines over stdin.
- **Separate `opt` levels by goal.** Use `--release --opt s` for compact sidecars, cages, and shared libraries; verify binary size and compile time directly from `build-receipt.json`.

---
name: blood-wasm-build
description: Build, reproduce, and runtime-test Blood 0.0.22 WebAssembly modules with --target wasm32-wasip1 or wasm32-unknown-unknown, including 0-import caps [] cdylibs, Node.js WASI checks, and byte-identical dual builds. Use when compiling Blood to Wasm or reviewing Wasm build claims.
---

# Blood Wasm Build

Use this workflow to compile a Blood `0.0.22` package to WebAssembly, prove the module is reproducible, and run it in a real Wasm host. Every command below was run against `blood 0.0.22 (#22a8a91f, store vintage #97d9c993)` (compiler SHA256 `00ef5d447d5caaf6ee633e00cf645aeb4904c7fd9f0e381145721d99067bfc88`) with `wasm-ld` from Debian LLD 19.1.7 and Node.js v24.24.0 on Linux x86_64.

## When to Use

- Building a Blood program or library for a WASI runtime, a browser host, or an edge runtime.
- Producing a pure `caps: []` Wasm library with C ABI exports and no host imports.
- Checking a claim that Blood "does" or "does not" support WebAssembly.
- Adding a Wasm artifact to a release that must carry `MANIFEST.sha256`.

## Key Fact: Wasm Is Selected With `--target`, Not `--emit`

- `blood build --help` lists `--emit exe|dylib|cdylib|staticlib|ir` and `--target TRIPLE`. There is no `wasm` emit kind.
- `blood build --emit wasm` exits **2** with: `build wants exe, dylib, cdylib, staticlib or ir, not 'wasm'`.
- An unknown target such as `wasm64-unknown-unknown` exits **1** with `error: unrecognized target` and lists the supported targets, which include `wasm32-unknown` and `wasm32-wasi`.
- Measured working triples: `wasm32-wasip1` (WASI preview1) and `wasm32-unknown-unknown` (freestanding).

## Procedure

1. **Confirm the toolchain.**
   ```sh
   blood --version
   # blood 0.0.22 (#22a8a91f, store vintage #97d9c993)
   wasm-ld --version
   ```
   Resolve `blood` from `BLOOD_BIN`, then `PATH`, then `~/.blood/toolchains/v0.0.22/blood`, then `~/.blood/bin/blood`.

2. **Gate the package first.** Run `blood check` and `blood test` inside the package directory. Keep the declared `caps: [...]` ceiling explicit in `package.blood`.

3. **Build a WASI program** (package has `entry:`, for example `caps: [.Stdio]`):
   ```sh
   cd templates/hello-wasi
   blood build --target wasm32-wasip1 --release --opt 2 --db "$TMP1/db" -o "$TMP1/hello_wasi.wasm"
   ```
   Measured: exit 0, 4660 bytes, SHA256 `6680e9c2458e9b754a26a07babeef5d08e6e905a5f854764a3ce8fe3e7cc2fdc`.

4. **Build a freestanding program** when no WASI host is needed:
   ```sh
   blood build --target wasm32-unknown-unknown --release --opt 2 --db "$TMP1/db" -o "$TMP1/hello_freestanding.wasm"
   ```
   Measured: exit 0, 3670 bytes, SHA256 `541ae0725914e95e9bda1bfe338e9de650c8e7dfdd0c85c7dc490e715cef57e5`. This module exports `main` and was not executed in the probe.

5. **Build a pure `caps: []` Wasm library** (`cdylib`). A library package without `entry:` must name the package on the command line:
   ```sh
   cd templates/pure-export
   blood build pure_export --target wasm32-unknown-unknown --release --opt 2 --emit cdylib --db "$TMP1/db" -o "$TMP1/pure_export.wasm"
   ```
   Measured: exit 0, 2799 bytes, SHA256 `39e87b884c88ef633747506ac14bdb17cc029b5b3654ca1865fe325a0146c82b`, **0 imports**. Exports: `__blood_last_trap_ptr`, `__wasm_call_ctors`, `blood_alloc`, `blood_free`, `bob_add`, `bob_fnv1a64`, `memory`.

6. **Prove reproducibility with two fresh stores.** Repeat each build with a second, separate `--db` directory and compare `sha256sum` of both outputs. Promote to `dist/` and write `dist/MANIFEST.sha256` only when the digests match. All three measured builds above were byte-identical across dual builds.

7. **Confirm the output is a Wasm module.** `file out.wasm` should report `WebAssembly (wasm) binary module version 0x1`.

8. **Run the WASI module in Node.js** (built-in `node:wasi`, preview1):
   ```sh
   node --no-warnings scripts/run_wasi.mjs hello_wasi.wasm
   # hello from blood wasm
   ```
   The runner creates `new WASI({ version: "preview1", args, env: {} })`, instantiates with `wasi.getImportObject()`, and exits with `wasi.start(instance)`.

9. **Call the pure cdylib from Node.js** with an empty import object:
   ```sh
   node scripts/call_pure_export.mjs pure_export.wasm
   ```
   - Assert `WebAssembly.Module.imports(module).length === 0`.
   - Call `__wasm_call_ctors` if it is exported.
   - `u64` values cross the boundary as `BigInt`; normalize with `BigInt.asUintN(64, value)`.
   - Slice arguments use `blood_alloc(size, align)` to get a pointer, copy bytes into `new Uint8Array(exports.memory.buffer, ptr, len)`, then `blood_free(ptr, size, align)`.
   - Measured: 4/4 checks passed (`bob_add(2, 3) = 5`, saturating add, `bob_fnv1a64("foobar") = 0x85944171f73967e8`).

10. **Record evidence.** Label results `MEASURED` with the Blood version, compiler SHA256, `wasm-ld` version, runtime version, host OS and architecture, exact commands, sizes, SHA256 digests, and the dual-build verdict. Never record hostnames or absolute machine paths.

## Verified Blood `0.0.22` Gotchas

- **`--emit wasm` is not valid** (exit 2). Use `--target wasm32-wasip1` or `--target wasm32-unknown-unknown`.
- **Library builds need the package name.** `blood build --emit cdylib` without it fails because the package has no `entry:` field.
- **Run `blood` inside the package directory.** Running it elsewhere fails with `no_project` (exit 2).
- **Fresh `--db` stores** are required to prove determinism; the default `.blood/` store can serve cached artifacts.
- **Scope of the evidence.** The measured results cover one toolchain build on one Linux x86_64 host with Node.js. Browser hosts, other WASI runtimes, and Wasm-versus-native size comparisons were not measured; do not claim them.
- **Capability ceilings still apply** to Wasm builds, but they constrain safe Blood code only and do not replace host-level sandboxing.

## Reference

The probe, templates, runners, and receipt live in [build-on-blood/blood-wasm](https://github.com/build-on-blood/blood-wasm) (`WASM-PROBE.md`, `scripts/probe_wasm.py`, `results/wasm-probe-20261225.json`).

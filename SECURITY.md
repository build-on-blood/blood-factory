# Security Policy

## Reporting a Vulnerability

Please report security issues privately using GitHub Security Advisories:

- `https://github.com/build-on-blood/blood-factory/security/advisories/new`

Do not open public issues for unpatched vulnerabilities, capability-gate bypasses, or reproducible-build tampering findings. Include:

- Affected commit or version
- Blood compiler version (`blood --version`)
- Minimal reproduction project or `leak_control.blood` case
- Expected vs. observed compiler or CLI behavior

## Threat Model & Honest Boundaries

### What Blood Factory Verifies

- **Declared capability ceilings**: Checks that `package.blood` declares an explicit `caps: [...]` list matching `factory.spec.json` `allowed_effects` and excluding `forbidden_effects`.
- **Static escape-hatch scan**: Flags forbidden capability modules and `std.Unsafe`, `std.os.Libc`, and `extern service` references in `src/**/*.blood`.
- **Compile-time leak-control proofs**: Compiles `tests/leak_control*.blood` in isolated temp packages and requires non-zero compiler rejection with a genuine diagnostic (not `no_project` or `syntax_error`).
- **Dual clean-store reproducibility**: Builds twice with separate `--db` directories and rejects artifacts whose SHA256 digests differ.
- **Native trap-firewall verification**: For `cdylib` workers, verifies trap behavior and post-trap recovery across the C ABI boundary.

### What Blood Factory Does NOT Guarantee

- **OS-level sandboxing**: Blood's capability system prevents unauthorized stdlib/effect calls in safe Blood code; it is not a replacement for seccomp, namespaces, or container isolation if running untrusted host code or arbitrary FFI libraries.
- **External dependency auditing**: v0.1 ships zero third-party Blood dependencies. Projects adding external dependencies must audit their `Dep.caps` and `Grant` entries separately.
- **Compiler/toolchain trust**: Reproducible builds prove two clean runs with the same Blood compiler produce identical bytes; they do not independently prove the compiler binary itself is uncompromised.
- **Side-channel resistance**: Templates are not hardened against timing, power, or microarchitectural side channels.

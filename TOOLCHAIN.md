# Toolchain Requirements

Blood Factory v0.1 targets **Blood `0.0.23`** (commit `#304e45c1`, store vintage `#ce5d0f30`).

## Required Tools

- **Blood**: `0.0.23` (upstream: [anomalyco/blood](https://github.com/anomalyco/blood))
- **C compiler / linker**: Clang 16+ (verified locally with Debian Clang `19.1.7`)
- **Python**: Python 3.10+ (verified locally with Python `3.13.5`; standard library only)
- **Make**: GNU Make (optional; every recipe command can also be invoked directly with `python3 bin/blood-factory ...`)

## Resolution Order

`blood-factory` locates the Blood compiler in this order:

1. `BLOOD_BIN` environment variable (if set, must be executable)
2. `blood` on `PATH`
3. `~/.blood/toolchains/v<blood_version>/blood` (reads `blood_version` from `factory.spec.json`)
4. `~/.blood/bin/blood`

## Installing Blood `0.0.23`

Follow the official release installation instructions at [anomalyco/blood](https://github.com/anomalyco/blood). Once installed, confirm the exact version:

```sh
blood --version
# Expected: blood 0.0.23 (#304e45c1, store vintage #ce5d0f30)

clang --version
python3 --version
```

To pin a non-default binary path in CI or locally:

```sh
export BLOOD_BIN="/path/to/blood"
python3 bin/blood-factory verify templates/policy-cage
```

## Blood `0.0.23` Build Notes

- Always run `blood check`, `blood test`, and `blood build` with the working directory inside the package containing `package.blood`.
- For library builds (`--emit cdylib`, `dylib`, `staticlib`) whose `package.blood` omits `entry:`, pass the package name as the positional argument: `blood build <pkg_name> --emit cdylib --emit-header <path>`. `blood-factory build` handles this automatically.
- Passing `--db <temp_dir>` isolates the compiler store so reproducibility checks never share cached artifacts between build 1 and build 2.

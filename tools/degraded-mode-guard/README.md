# degraded-mode-guard

Chooses full, degraded, or last-stand mode from probes and fallbacks.

Plain-name port of the Blood Grimoire spell "Will of the Necropolis" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o degraded_mode_guard
```

Input on stdin:

```text
guard: floor=<pct>
fallback <name> <order...>
probe <name> ok|fail
```

Measured on Blood 0.0.22: blood test 4/4, release binary 153712 bytes, dual `--release --opt 3` builds byte-identical, sha256 `121c726847049f0886dfb8018e914316607e0ce3c88f3a45b6ef37031701387d`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

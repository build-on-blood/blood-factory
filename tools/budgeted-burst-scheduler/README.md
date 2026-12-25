# budgeted-burst-scheduler

Simulates burst mode under a fixed budget.

Plain-name port of the Blood Grimoire spell "Hysteria" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o budgeted_burst_scheduler
```

Input on stdin:

```text
burst: budget=<n>
<name> <cycles>
```

Measured on Blood 0.0.22: blood test 3/3, release binary 149552 bytes, dual `--release --opt 3` builds byte-identical, sha256 `5cf2945b8e2ea003076c32d34870a0f3c97cefaa2dbdfe67ddc9b6ca996e4131`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

# capability-report

Reports the std.sys services a Blood source names, its class, a digest, and risk flags.

Plain-name port of the Blood Grimoire spell "Blood Presence" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o capability_report
```

Input on stdin:

```text
<Blood source>
```

Host: `python3 host/capability_report.py scan|verify <file> | scan-dir <dir>`

Measured on Blood 0.0.22: blood test 4/4, release binary 143408 bytes, dual `--release --opt 3` builds byte-identical, sha256 `2469fc4468d3cd91d8f9c46372e5230b69b7ec229937dfbecb7819ce964dbba4`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

# reference-stream-stats

Independent second implementation of stream-stats for cross-checking.

Plain-name port of the Blood Grimoire spell "Dancing Rune Weapon" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o reference_stream_stats
```

Input on stdin:

```text
<integer per line>
```

Host: `python3 host/compare_runs.py cross-check <file> | run <file> -- <cmd A> -- <cmd B>`

Measured on Blood 0.0.22: blood test 2/2, release binary 154928 bytes, dual `--release --opt 3` builds byte-identical, sha256 `12c5d5502f2ebbbfdf89c97449ea058a72ee025804f15c730f35d07fb2feb019`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

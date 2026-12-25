# secret-scanner

Reports secret-shaped strings by line, kind, and column, never the matched text.

Plain-name port of the Blood Grimoire spell "Scent of Blood" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o secret_scanner
```

Input on stdin:

```text
<text>
```

Host: `python3 host/secret_scanner.py scan|verify <file>`

Measured on Blood 0.0.22: blood test 5/5, release binary 147056 bytes, dual `--release --opt 3` builds byte-identical, sha256 `fd0b7d8b89a7dfdc9df3fc8e7a563ee32488a6cb28f92442ee24f468a69ced06`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

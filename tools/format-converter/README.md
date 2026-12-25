# format-converter

Converts hex, base64, decimal, byte sizes, and durations.

Plain-name port of the Blood Grimoire spell "Blood Tap" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o format_converter
```

Input on stdin:

```text
convert <conversion>
<payload>
```

Measured on Blood 0.0.22: blood test 4/4, release binary 161392 bytes, dual `--release --opt 3` builds byte-identical, sha256 `9b51c853c654e6f20615e985f03405afae4618973cca44d70a3e71cd38500739`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

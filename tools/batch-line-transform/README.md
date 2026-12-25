# batch-line-transform

Applies ordered line operations: trim, squeeze, lower, upper, purge, dedupe, sort.

Plain-name port of the Blood Grimoire spell "Blood Boil" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o batch_line_transform
```

Input on stdin:

```text
transform: <op,op,...>
<lines>
```

Measured on Blood 0.0.22: blood test 4/4, release binary 161776 bytes, dual `--release --opt 3` builds byte-identical, sha256 `3c904b2cad3b589eaa960ebbb265bd18427c129a50d0701736b829e28cc4f99c`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

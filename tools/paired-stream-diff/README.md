# paired-stream-diff

One-pass comparison of two paired integer columns.

Plain-name port of the Blood Grimoire spell "Heart Strike" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o paired_stream_diff
```

Input on stdin:

```text
<a>,<b> per line
```

Host: `python3 host/paired_stream_diff_lib.py score|gap (loads lib/)`

Library package `lib/`: declared caps `[]`, blood test 3/3, native `.so` 66576 bytes, sha256 `0caaa87e19bd2af41eb308d89d3a0c3dd546ac9901b408cc13cce3b48aa5a0b2`, Wasm 2540 bytes, sha256 `ec350e7567c4028272809c948673e8a1a47d27d53e9ee1b74f4d7cc549f2e83a`, both dual builds byte-identical.

Measured on Blood 0.0.22: blood test 3/3, release binary 143856 bytes, dual `--release --opt 3` builds byte-identical, sha256 `f6321ff7157e2894b50122ff60ed1a28026bf2fcc5f9abef2d0597028955244b`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

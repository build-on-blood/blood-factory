# stream-stats

One-pass summary of an integer stream.

Plain-name port of the Blood Grimoire spell "Blood Strike" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o stream_stats
```

Input on stdin:

```text
<integer per line>
```

Host: `python3 host/stream_stats_lib.py fold|mix (loads lib/)`

Library package `lib/`: declared caps `[]`, blood test 3/3, native `.so` 66704 bytes, sha256 `84e0851a088903d5539056b5241848212417ed0369f7b280b3cd5a638ab7a31f`, Wasm 3473 bytes, sha256 `c6a996c27ac65a0a8cfbebcb395599d640a3348b66b7870d1387444a4cc5910c`, both dual builds byte-identical.

Measured on Blood 0.0.22: blood test 3/3, release binary 154864 bytes, dual `--release --opt 3` builds byte-identical, sha256 `20d581b4f23da0fdee4f855ecb3d11156ae0d960b9bc20db8d89dcaf4debe281`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

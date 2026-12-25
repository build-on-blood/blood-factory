# text-cleanup

Light cleanups: bom, crlf, trailing_ws, blank_runs, final_newline, or all.

Plain-name port of the Blood Grimoire spell "Rune Tap" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o text_cleanup
```

Input on stdin:

```text
cleanup: <op,op,...>
<text>
```

Measured on Blood 0.0.22: blood test 4/4, release binary 155696 bytes, dual `--release --opt 3` builds byte-identical, sha256 `8c7056a7550b02dc11ac557106dc37b717fa724ed9417414d722f8530fea1715`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

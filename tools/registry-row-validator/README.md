# registry-row-validator

Validates name,url,status rows; the host shards rows across processes and finds duplicate names.

Plain-name port of the Blood Grimoire spell "Bloodworms" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o registry_row_validator
```

Input on stdin:

```text
[<line>\t]<name>,<url>,<status>
```

Host: `python3 host/registry_rows.py check|verify <file> [--workers N]`

Measured on Blood 0.0.22: blood test 3/3, release binary 148144 bytes, dual `--release --opt 3` builds byte-identical, sha256 `b83df3ea017622c52c951909fd186548a9b6a4c39ac60dde8894d86377e09fd8`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

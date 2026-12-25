# damage-triage-repair

Scores line damage; keeps, repairs, or quarantines each line.

Plain-name port of the Blood Grimoire spell "Death Strike" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o damage_triage_repair
```

Input on stdin:

```text
triage: threshold=<n>
<lines>
```

Measured on Blood 0.0.22: blood test 3/3, release binary 149168 bytes, dual `--release --opt 3` builds byte-identical, sha256 `9a9f2368027fdec7000bc22953fdacbb8e1f4a1730f9a576ea694b78833ad4b8`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

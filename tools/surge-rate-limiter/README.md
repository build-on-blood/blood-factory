# surge-rate-limiter

Simulates a token-bucket limiter with a time-boxed surge and debt.

Plain-name port of the Blood Grimoire spell "Vampiric Blood" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o surge_rate_limiter
```

Input on stdin:

```text
limiter capacity=<n> refill=<n> surge_cap=<n> surge_window=<n>
<tick> req <cost> | <tick> surge
```

Measured on Blood 0.0.22: blood test 4/4, release binary 155120 bytes, dual `--release --opt 3` builds byte-identical, sha256 `90a96b1fc9d4629c257e364262c3dbc9fc155a079e61d66f3523965e3ce04dc3`. Full results: [../RECEIPTS.md](../RECEIPTS.md).

# Receipts: plain-named Blood Grimoire tools

Evidence class: **MEASURED**. Toolchain: `blood 0.0.22 (#22a8a91f, store vintage #97d9c993)`. Host: Linux x86_64.
Reproduce with `python3 tools/verify_tools.py` from the repository root.

## Command-line tools

| Tool | Original | caps | blood check | blood test | Negative controls blocked | Dual build byte-identical | Binary bytes | SHA256 |
| --- | --- | --- | --- | --- | --- | --- | ---: | --- |
| provenance-stamp | Mark of Blood | `[.Stdio]` | ok | 3/3 | 3/3 | yes | 158128 | `fb2e55a43ae4cfaf0961ceb7fe2b59f362bfa02f613b34bf98c57fd40d434688` |
| secret-scanner | Scent of Blood | `[.Stdio]` | ok | 5/5 | 3/3 | yes | 147056 | `fd0b7d8b89a7dfdc9df3fc8e7a563ee32488a6cb28f92442ee24f468a69ced06` |
| registry-row-validator | Bloodworms | `[.Stdio]` | ok | 3/3 | 3/3 | yes | 148144 | `b83df3ea017622c52c951909fd186548a9b6a4c39ac60dde8894d86377e09fd8` |
| stream-stats | Blood Strike | `[.Stdio]` | ok | 3/3 | 3/3 | yes | 154864 | `20d581b4f23da0fdee4f855ecb3d11156ae0d960b9bc20db8d89dcaf4debe281` |
| paired-stream-diff | Heart Strike | `[.Stdio]` | ok | 3/3 | 3/3 | yes | 143856 | `f6321ff7157e2894b50122ff60ed1a28026bf2fcc5f9abef2d0597028955244b` |
| format-converter | Blood Tap | `[.Stdio]` | ok | 4/4 | 3/3 | yes | 161392 | `9b51c853c654e6f20615e985f03405afae4618973cca44d70a3e71cd38500739` |
| surge-rate-limiter | Vampiric Blood | `[.Stdio]` | ok | 4/4 | 3/3 | yes | 155120 | `90a96b1fc9d4629c257e364262c3dbc9fc155a079e61d66f3523965e3ce04dc3` |
| batch-line-transform | Blood Boil | `[.Stdio]` | ok | 4/4 | 3/3 | yes | 161776 | `3c904b2cad3b589eaa960ebbb265bd18427c129a50d0701736b829e28cc4f99c` |
| capability-report | Blood Presence | `[.Stdio]` | ok | 4/4 | 3/3 | yes | 143408 | `2469fc4468d3cd91d8f9c46372e5230b69b7ec229937dfbecb7819ce964dbba4` |
| reference-stream-stats | Dancing Rune Weapon | `[.Stdio]` | ok | 2/2 | 3/3 | yes | 154928 | `12c5d5502f2ebbbfdf89c97449ea058a72ee025804f15c730f35d07fb2feb019` |
| text-cleanup | Rune Tap | `[.Stdio]` | ok | 4/4 | 3/3 | yes | 155696 | `8c7056a7550b02dc11ac557106dc37b717fa724ed9417414d722f8530fea1715` |
| damage-triage-repair | Death Strike | `[.Stdio]` | ok | 3/3 | 3/3 | yes | 149168 | `9a9f2368027fdec7000bc22953fdacbb8e1f4a1730f9a576ea694b78833ad4b8` |
| budgeted-burst-scheduler | Hysteria | `[.Stdio]` | ok | 3/3 | 3/3 | yes | 149552 | `5cf2945b8e2ea003076c32d34870a0f3c97cefaa2dbdfe67ddc9b6ca996e4131` |
| degraded-mode-guard | Will of the Necropolis | `[.Stdio]` | ok | 4/4 | 3/3 | yes | 153712 | `121c726847049f0886dfb8018e914316607e0ce3c88f3a45b6ef37031701387d` |

## C ABI library packages

| Library | caps | blood test | Negative controls blocked | Native .so bytes | Native SHA256 | Wasm bytes | Wasm SHA256 | Dual builds byte-identical |
| --- | --- | --- | --- | ---: | --- | ---: | --- | --- |
| stream-stats/lib | `[]` | 3/3 | 3/3 | 66704 | `84e0851a088903d5539056b5241848212417ed0369f7b280b3cd5a638ab7a31f` | 3473 | `c6a996c27ac65a0a8cfbebcb395599d640a3348b66b7870d1387444a4cc5910c` | yes |
| paired-stream-diff/lib | `[]` | 3/3 | 3/3 | 66576 | `0caaa87e19bd2af41eb308d89d3a0c3dd546ac9901b408cc13cce3b48aa5a0b2` | 2540 | `ec350e7567c4028272809c948673e8a1a47d27d53e9ee1b74f4d7cc549f2e83a` | yes |

## Other checks

- blood test total across 14 tools and 2 libraries: 55/55 passed.
- CLI and Python host integration checks: 48/48 passed.
- C caller (clang -O2, dlopen) against both libraries: c-caller: 11/11 checks passed; random fold 20000/20000, mix 20000/20000, pair score 20000/20000, pair gap 20000/20000, extremes 25/25.
- Node.js Wasm runtime: 11/11 checks passed; imports [0, 0]; random comparisons fold 5000/5000, mix 5000/5000, pair score 5000/5000, pair gap 5000/5000.
- Python ctypes hosts returned the known vectors: stream_stats fold 97 98 = 620445648566982762, stream_stats mix 42 = 12058926934050108962, paired score 5 7 = 11822319689431554760, paired gap -3 10 = 13.
- Differential check against the upstream binaries (exit code and stdout, after translating only renamed keywords and labels): 790/790 inputs identical across the 14 tools.

## Capability negative controls

Each CLI tool was re-checked with `caps: []` and had to be rejected, and every package had an added `main` that reads `std.sys.Env` or `std.sys.Fs` (libraries also `std.sys.Stdio`) and had to be rejected. Every rejection was a `service_wiring` diagnostic with exit code 1. Example:

```text
[access] rejected service_wiring: cannot provide `std.sys.SystemStdio`: package does not declare capability `.Stdio` (provenance_stamp:provenance_stamp.main) at src/main.blood:43:5 (expr 0)
[check] rejected service_wiring: cannot provide `std.sys.Env`: package does not declare capability `.Env` (provenance_stamp.main) at src/main.blood:43:5 (expr 0)
```

Verdict: **PASS**.

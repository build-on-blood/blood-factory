# Plain-named Blood Grimoire tools

Fourteen small Blood command-line tools, ported from the public [Blood Grimoire](https://github.com/blood-grimoire) organization and renamed with plain, descriptive names. Each tool reads its input on stdin and writes its result on stdout. Thirteen are declared `caps: [.Stdio]`; the two C ABI library packages are declared `caps: []`. The Blood compiler enforces those declarations.

Adapted with permission from Blood Grimoire. See [NOTICE](NOTICE) for the upstream repositories, commits, and license status.

Toolchain: `blood 0.0.22 (#22a8a91f, store vintage #97d9c993)`. The upstream spells list Blood 0.0.23 as their tested version; all 14 upstream spells also pass `blood check` and `blood test` on 0.0.22 (MEASURED).

## Name mapping

| Plain name | Original Grimoire name | What it does | Declared caps |
| --- | --- | --- | --- |
| [provenance-stamp](provenance-stamp/) | Mark of Blood | Appends a stamp (handler label + FNV-1a 64 checksum) to a document and checks later whether the document still matches. The checksum is not a cryptographic signature. | `[.Stdio]` |
| [secret-scanner](secret-scanner/) | Scent of Blood | Finds 7 kinds of secret-shaped strings and reports only line, kind, and column, never the matched text. | `[.Stdio]` |
| [registry-row-validator](registry-row-validator/) | Bloodworms | Validates `name,url,status` rows; the Python host shards rows across several checker processes and reports duplicate names. | `[.Stdio]` |
| [stream-stats](stream-stats/) | Blood Strike | One-pass summary of an integer stream (count, sum, min, max, mean, fold checksum). `lib/` is the pure C ABI library (`stream_stats_fold`, `stream_stats_mix`). | CLI `[.Stdio]`, lib `[]` |
| [paired-stream-diff](paired-stream-diff/) | Heart Strike | One-pass comparison of two paired integer columns: equal/greater counts, total divergence, per-column checksums, difference checksum. `lib/` exports `paired_diff_score`, `paired_abs_gap`. | CLI `[.Stdio]`, lib `[]` |
| [format-converter](format-converter/) | Blood Tap | Converts between hex, base64, decimal, human byte sizes, and durations. | `[.Stdio]` |
| [surge-rate-limiter](surge-rate-limiter/) | Vampiric Blood | Simulates a token-bucket limiter with a time-boxed surge; borrowed capacity becomes debt repaid by later refills. | `[.Stdio]` |
| [batch-line-transform](batch-line-transform/) | Blood Boil | Applies an ordered list of line operations (trim, squeeze, lower, upper, purge, dedupe, sort). | `[.Stdio]` |
| [capability-report](capability-report/) | Blood Presence | Scans Blood source and reports the `std.sys` services it names, a class (pure, stdio, io, open), a digest, and flags for network combined with filesystem or environment. A source scan, not a replacement for the compiler's own check. | `[.Stdio]` |
| [reference-stream-stats](reference-stream-stats/) | Dancing Rune Weapon | Independent second implementation of the stream-stats summary; the host cross-checks it against stream-stats. | `[.Stdio]` |
| [text-cleanup](text-cleanup/) | Rune Tap | Light text cleanups: strip BOM, strip CR, strip trailing whitespace, collapse blank runs, ensure a final newline. | `[.Stdio]` |
| [damage-triage-repair](damage-triage-repair/) | Death Strike | Scores line damage, keeps clean lines, repairs lightly damaged lines, and quarantines heavily damaged lines by number. | `[.Stdio]` |
| [budgeted-burst-scheduler](budgeted-burst-scheduler/) | Hysteria | Simulates burst mode that speeds up jobs while spending a fixed budget, then falls back to base speed. | `[.Stdio]` |
| [degraded-mode-guard](degraded-mode-guard/) | Will of the Necropolis | From health probes and declared fallbacks, picks full, degraded, or last-stand mode and prints fallback, hold, or breach orders. | `[.Stdio]` |

## What changed in the port

- Package, namespace, directory, binary, exported C symbols, and Python host names use the plain names above.
- Protocol keywords and output labels that used the original theme were renamed, for example `SCENT` to `FINDING`, `STRIKE` to `STATS`, `HEART` to `PAIRS`, `boil:` to `transform:`, `tap:` to `cleanup:`, `hysteria:` to `burst:`, `will:` to `guard:`. Where a keyword got longer, the fixed header offset that skips it was updated to match.
- Each `package.blood` now declares its capabilities explicitly.
- The two C ABI kernels are split into a CLI package (`[.Stdio]`) and a library package (`[]`) that holds the same source without `main`, so the library builds as a pure `caps: []` native library and as a 0-import Wasm module.
- The capability-report host's `court` subcommand, which read sibling repositories from fixed local paths, became `scan-dir <dir>`.
- One test fixture handler label was changed to a neutral name.
- Logic is otherwise unchanged. A differential check ran 790 inputs through each upstream binary and its port and compared exit codes and output after translating only those keywords and labels: 790/790 identical (MEASURED).

## Overlap with blood-cages

`secret-scanner` overlaps in purpose with the `secret-token-scanner` cage in [blood-cages](https://github.com/build-on-blood/blood-cages). They differ: the cage is a `caps: []` C ABI library that counts prefix hits in a byte slice and names the first kind; `secret-scanner` is a `[.Stdio]` line filter that reports every finding with line and column across 7 detectors, including JWTs, Slack tokens, private key headers, and credential assignments. `surge-rate-limiter` likewise differs from the `rate-window-guard` cage: it is a stdin simulation of a surge window with debt, not a callable allow/deny library. Both are kept here as part of the plain-named toolset.

## Not ported

- 28 proposed spells in the organization contain only a README and metadata, no Blood source.
- The [Bloodhook Defense](https://github.com/blood-grimoire/bloodhook-defense) game and the Hookcraft cookbook in the [grimoire](https://github.com/blood-grimoire/grimoire) index repository are separate projects, not spells. The cookbook chapters already use plain names.

## Build and verify

```sh
# one tool
cd tools/secret-scanner
blood check && blood test
blood build --release --opt 3 -o secret_scanner
printf 'hello\n' | ./secret_scanner

# a C ABI library
cd tools/stream-stats/lib
blood build stream_stats --release --opt 3 --emit cdylib -o libstream_stats.so --emit-header libstream_stats.h

# everything: checks, tests, lint, capability negative controls, dual builds,
# Wasm builds, C caller, Node Wasm calls, CLI and Python host checks
python3 tools/verify_tools.py
```

Python hosts live in `<tool>/host/` and expect the tool binary built in the tool directory.

## Measured results

See [RECEIPTS.md](RECEIPTS.md).

## License

Upstream: MIT as declared in each spell's `blood-resource.json`; only mark-of-blood ships a LICENSE file. This repository is MIT; see [NOTICE](NOTICE).

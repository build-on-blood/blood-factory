---
name: blood-bench-repro
description: Design and report cross-language Blood benchmarks with a deterministic workload, cross-verified output digests, warmups, median/min/max timings, hardware-tagged JSON receipts, MEASURED vs REPORTED labels, and fair baseline disclosure. Use before publishing or reviewing any Blood performance number.
---

# Blood Benchmark Reproducibility

Use this workflow to produce benchmark results that another person can rerun and check. Correctness comes first: no timing is reported until every implementation produces the same output on the same input.

## When to Use

- Adding a workload or a language implementation to a benchmark harness.
- Publishing Blood performance, throughput, or size numbers in a README, pull request, or release.
- Reviewing a benchmark claim for missing evidence, unfair baselines, or unreproducible results.

## Procedure

1. **Define a deterministic workload.**
   - Generate the input from a fixed seed (for example a 64-bit LCG) so every implementation and every rerun sees identical bytes.
   - Pass all parameters on the command line (`bytes`, `rounds`, and so on) and print them back in the output line.
   - Compute an output digest (for example FNV-1a 64) plus a `sink` value that defeats dead-code elimination, and print one canonical line, for example:
     ```text
     tokens=115043 digest=15217536190285936553 bytes=1048576 rounds=16 sink=519813594913604352
     ```

2. **Port the workload faithfully to each language.** Keep the algorithm, data types, and iteration counts the same. Record the SHA256 of every source file in the receipt (`sources_sha256`).

3. **Build from source into a temporary directory.**
   - Blood: `blood build --db <fresh-temp-db> -o <tmp>/<name>_blood --release --opt 2`
   - C: `clang -O2 -std=c11 -Wall -Wextra -o <tmp>/<name>_c <source>.c`
   - Interpreted runtimes (Node.js, Python) run their source directly.
   - Record exact versions: `blood --version`, `clang --version`, `node --version`, `python3 --version`.

4. **Cross-verify correctness before timing.** Run every implementation once with the same arguments and require byte-identical stdout. Set `correctness.all_outputs_byte_identical` to true only if all match. If any output differs, stop and fix the port; do not report timings.

5. **Time fairly.**
   - Run warmups first (for example `warmup=2`) and discard them.
   - Measure repeated runs (for example `runs=9`) and interleave implementations so drift affects all of them equally.
   - Use a monotonic wall clock per process and state what the timing includes (for example process startup).
   - Report **median**, **min**, and **max** for each implementation, plus throughput (MiB/s) and the median ratio against the C baseline.

6. **Write a hardware-tagged JSON receipt** at `results/<workload>-<arch>-<YYYYMMDD>.json` with at least:
   - `schema_version`, `evidence` (`MEASURED` or `REPORTED`), `workload`, `parameters` (`bytes`, `rounds`, `runs`, `warmup`)
   - `correctness` (`all_outputs_byte_identical`, shared digest values, per-implementation output lines, number of implementations compared)
   - `timing_method`
   - `results.<impl>` (`runs_ms`, `median_ms`, `min_ms`, `max_ms`, `mib_per_s_median`, `median_ratio_vs_c`)
   - `toolchains` (versions, build commands with placeholder paths, artifact SHA256 digests)
   - `hardware` (`cpu_model`, `logical_cpus`, `memory_mib`, `os`, `arch`; never a hostname)
   - `sources_sha256`, `measured_at_utc`, `repro_command`

7. **Label the evidence class.**
   - **`MEASURED`**: produced by running the stated command in the described environment, with hardware, toolchains, repro command, and raw receipt.
   - **`REPORTED`**: taken from an external source; must carry `source_url` and `read_at`, and must never be mixed into a `MEASURED` comparison.

8. **Disclose baseline fairness.** Say whether a baseline was tuned. If a baseline is a straightforward port, say so, and describe the result as applying to those source files on that machine, not as a general language ranking.

9. **Reproduce from a clean checkout** before publishing, and include the receipt and repro command in the pull request description.

## Measured Reference Results

Host: Intel(R) Xeon(R) Processor, 8 logical CPUs, 16002 MiB memory, Linux 6.12.115+ x86_64. Toolchains: `blood 0.0.22 (#22a8a91f, store vintage #97d9c993)`, Debian clang 19.1.7, Node.js v24.24.0, Python 3.13.5. Parameters: `bytes=1048576 rounds=16 runs=9 warmup=2`.

| Workload | Implementation | Median (ms) | Min (ms) | Max (ms) | Median ratio vs C |
| --- | --- | ---: | ---: | ---: | ---: |
| checksum_bench | Blood 0.0.22 (`--release --opt 2`) | 23.715 | 23.521 | 24.029 | 1.012 |
| checksum_bench | C (Clang `-O2`) | 23.428 | 23.258 | 23.575 | 1.000 |
| checksum_bench | Python 3.13.5 | 1501.574 | 1486.364 | 1600.766 | 64.093 |
| token_scan_bench | Blood 0.0.22 (`--release --opt 2`) | 33.059 | 32.667 | 35.208 | 0.645 |
| token_scan_bench | C (Clang `-O2`, plain untuned port) | 51.220 | 50.048 | 53.075 | 1.000 |
| token_scan_bench | Node.js v24.24.0 | 1124.425 | 1084.572 | 1143.290 | 21.953 |
| token_scan_bench | Python 3.13.5 | 2161.533 | 2126.908 | 2212.692 | 42.201 |

All implementations of each workload printed byte-identical output. On `token_scan_bench` Blood's median was lower than the untuned Clang `-O2` C port; that is a result for these two source files on this machine, not a claim that Blood is faster than C in general.

Reproduction:

```sh
python3 run_bench.py --bytes 1048576 --rounds 16 --runs 9 --warmup 2
python3 run_token_scan_bench.py --bytes 1048576 --rounds 16 --runs 9 --warmup 2
```

## Gotchas

- **Timing noise.** Shared or virtualized hosts vary between runs; report min and max and rerun if the spread is large.
- **Startup included.** Wall-clock per process includes startup, which matters more for short workloads and interpreted runtimes. Say so in the table notes.
- **Receipt hygiene.** Receipts must not contain hostnames, usernames, or absolute machine paths; use `<tmp>` and `<fresh-temp-db>` placeholders in recorded commands.
- **Stale build caches.** Build Blood with a fresh `--db` so a cached artifact cannot hide a source change.
- **One machine is one data point.** Results from other hardware or toolchains are new measurements, not confirmations.

## Reference

Harness, workloads, schema, and receipts: [build-on-blood/blood-bench](https://github.com/build-on-blood/blood-bench) (`SCHEMA.md`, `results/`). Evidence rules: [ORG-RULES.md](https://github.com/build-on-blood/.github).

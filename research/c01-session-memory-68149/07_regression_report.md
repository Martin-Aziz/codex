# Local regression qualification

The experimental source adds tests for preserving large UTF-8 arguments during
compaction and for label equality and release of the referenced cell. The
full TUI library suite was run with an isolated HOME and CODEX_HOME.
The benchmark runs used release builds; the test suite uses the workspace's
`dev-small` profile to keep local compilation practical.

## Benchmark comparison

Median of three second heap samples, in MiB:

| Commands | Padding | Parsed | Native baseline | Experiment |
|---:|---:|---|---:|---:|
| 40 | 10 | same | 19.629 | 19.429 |
| 20 | 90,000 | same | 31.693 | 29.205 |
| 40 | 90,000 | same | 41.724 | 36.697 |
| 80 | 90,000 | same | 61.758 | 51.775 |
| 40 | 90,000 | short | 34.223 | 29.239 |

The 20 to 80 slope fell 24.93%, from 513.11 to 385.20 KiB per command.
All 15 runs in each matrix loaded successfully and both heap samples
completed. Individual samples, size classes, peak footprint, peak RSS and
latency are in the CSV and evidence directories.

Physical footprint did not consistently improve. At 40 long commands,
median second-sample footprint was 63.3 MiB baseline and 69.2 MiB experimental;
at 80 it was 82.9 and 88.2 MiB. The ranges overlap and the sample count is
small. Peak RSS medians at those cases were 166.6 versus 173.2 MiB and
186.3 versus 192.2 MiB. The allocated-heap result does not imply a
physical-memory reduction.

Median readiness latency at 40 long commands was 0.418 s versus 0.425 s;
at 80 it was 0.457 s versus 0.449 s. This measures the synthetic resume
marker, not interactive rendering latency.

## Local tests

The experimental checkout was copied into the isolated build checkout. The
TUI library suite ran with `cargo test --locked --profile dev-small -p
codex-tui --lib -- --test-threads=2`, with `INSTA_UPDATE=no` and
`RUST_MIN_STACK=33554432`. The latter was necessary after an initial run
aborted with a stack overflow in an analytics test.

The shared-process run reported **7060 passed, 8 failed, 6 ignored** (7074
total). All eight failures reported Insta's inline snapshot duplicate
assertion guard. Each of the eight tests was then rerun by exact name in a
fresh process and isolated home with snapshot updates disabled: **8 passed,
0 failed**. This supports a shared-process snapshot collision explanation;
it is not a clean single invocation of the complete suite. No snapshot
updates were accepted. The initial aborted run is not included in the counts.

The TUI suite includes simulated restoration and command events, transcript
navigation and rendering, and session lifecycle tests. It does not replace
an end-to-end live shell execution or a dedicated teardown leak measurement.
The benchmark exercises historical restoration only. The new unit tests
cover large UTF-8 argument preservation and lazy label equality and lifetime.

## Variability

Ranges of the three independent second heap samples (MiB), and readiness latency ranges (seconds). These are observed ranges, not confidence intervals.

| Commands / padding / parsed | Release heap | Native heap | Experiment heap | Native latency | Experiment latency |
|---|---:|---:|---:|---:|---:|
| 40 / 10 / both | 19.335–19.842 | 19.407–19.661 | 19.425–19.709 | 0.374–0.451 | 0.372–0.438 |
| 20 / 90,000 / both | 32.068–32.708 | 31.691–31.697 | 29.179–29.252 | 0.391–0.402 | 0.397–0.404 |
| 40 / 90,000 / both | 42.895–43.173 | 41.696–41.799 | 36.693–36.714 | 0.413–0.426 | 0.408–0.426 |
| 80 / 90,000 / both | 61.656–62.750 | 61.663–61.807 | 51.756–51.784 | 0.437–0.463 | 0.442–0.468 |
| 40 / 90,000 / short | 34.698–34.847 | 34.222–34.230 | 29.233–29.245 | 0.377–0.407 | 0.394–0.406 |

## Protocol and secrets

With the same isolated home and `dev-small` profile, `cargo test --locked
--profile dev-small -p codex-app-server-protocol -p codex-secrets --lib --
--test-threads=2` completed successfully:

- Protocol: 377 passed, 0 failed, 1 ignored.
- Secrets: 12 passed, 0 failed, 0 ignored.

The protocol and secret suites use existing fixtures and mock keyring stores.
The experiment does not modify the protocol schema or redaction code.

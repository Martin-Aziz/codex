# C01 executive summary

## Result

The reported resume amplification reproduces on macOS arm64 with the official
0.177.4 CLI and the pinned native source. The evidence supports several retained
copies and excess capacity. It does not establish a memory leak.

The experimental commit stores a reference to an immutable exec cell for
single label summaries and compacts large split arguments. The wire format,
redaction path and command bytes remain unchanged. The two changes were
measured together; their separate contributions are unquantified.

## Measurements

Median second heap sample in MiB, three fresh processes per cell:

| Commands | Padding | Parsed | Release 0.177.4 | Native baseline | Experiment |
|---:|---:|---|---:|---:|---:|
| 40 | 10 | both | 19.590 | 19.629 | 19.429 |
| 20 | 90,000 | both | 32.081 | 31.693 | 29.205 |
| 40 | 90,000 | both | 42.943 | 41.724 | 36.697 |
| 80 | 90,000 | both | 62.352 | 61.758 | 51.775 |
| 40 | 90,000 | short | 34.744 | 34.223 | 29.239 |

The native 20 to 80 command slope fell from 513.11 to 385.20 KiB per command
(24.93%). All 45 runs loaded and produced both samples. Physical footprint
and peak RSS did not consistently improve; at 80 commands their medians
were 82.9 versus 88.2 MiB and 186.3 versus 192.2 MiB, respectively.
The sample is small and the ranges overlap. The benchmark measures synthetic
historical resume, not live shell performance or repeated teardown.

## Evidence and limits

Intrusive allocation stacks support the label and split buffer changes.
Stack logging covered only part of process lifetime. The owner of a Serde
clone group remains unresolved. Arc clones share their underlying allocation.
The native builds used the same release profile overrides and a local export
of the pinned V8 crate; see [environment](01_environment.md).

The TUI suite reported 7060 passed, 8 failed and 6 ignored. All eight failures
were inline snapshot duplicate assertions and all eight passed in separate
processes. See [regression report](07_regression_report.md) for qualification
limits and other test results. Protocol: 377 passed, 1 ignored; secrets: 12 passed.

The evidence is strong enough to share the reproduction, measured heap
reduction and limitations with OpenAI. The optimization is an experiment:
physical memory, rendering cost, cell lifetime and teardown warrant further
qualification. The [issue comment draft](08_upstream_issue_comment.md) is
ready for review and has not been posted.

The work is on `experiment/c01-memory-68149`. No upstream PR or comment was
created and no branch was merged. The experimental source commit is
`f010a2e9dd5cef3311e1568d26d86f544bafe31c`.

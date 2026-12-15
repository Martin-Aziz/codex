# Draft comment for issue 68149

I reproduced the resume amplification on macOS 27.2.1 arm64 with the official
CLI 0.177.4 binary (SHA-256
`6d04966587a2a8e4673cb93d1e2ea42c750b272b30abfa03c69e70a32012dd53`).
Using three fresh processes per case, the median second `heap` sample was:

| Commands | Padding | Parsed | Live heap MiB |
|---:|---:|---|---:|
| 40 | 10 | same | 19.590 |
| 20 | 90,000 | same | 32.081 |
| 40 | 90,000 | same | 42.943 |
| 80 | 90,000 | same | 62.352 |
| 40 | 90,000 | short | 34.744 |

The 40 to 80 slope is about 497 KiB per command. The long and short
parsed controls differ by about 8.2 MiB at 40 commands. Each run used a
fresh temporary home and a 120×40 PTY; the transcript commands were never
executed. The issue's reproducer can reproduce the cases. Heap values cover
the whole embedded process.

In a separate intrusive malloc stack run on an ad hoc signed copy of the
release, live stack groups included 40 × 131,072 bytes from
`split_command_string`, 40 allocations totaling 3,601,640 bytes from
`ExecCell::tool_call_labels`, and 40 totaling 3,601,480 bytes from
Serde's `content_clone`. The latter group's final owner is unresolved.
Stack logging covered only part of the process lifetime, so this is not a
complete ownership census. The summary index retains formatted labels while
the exec cell retains command data. The split buffers may have spare capacity.

These observations support amplification during resume. They do not establish
an unreachable allocation leak. The short parsed control changes input data,
so its delta is not a measured saving from a production fix.

To repeat with the synthetic harness in my fork, from its repository root:

```sh
python3 research/c01-session-memory-68149/run_matrix.py --binary /absolute/native/codex --output /tmp/c01-matrix
python3 research/c01-session-memory-68149/summarize.py /tmp/c01-matrix /tmp/c01.csv
```

The harness uses isolated temporary homes and starts the binary directly in
a PTY. It records both heap samples, footprint and size classes.

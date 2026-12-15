# C01 — Session resume memory amplification

Research for [issue 68149](https://github.com/openai/codex/issues/68149).
The experiment is maintained on a fork branch. No upstream comment or pull
request is submitted by this work.

Start with [09_executive_summary.md](09_executive_summary.md), then read
[01_environment.md](01_environment.md) for reproduction and
[03_allocation_ownership.md](03_allocation_ownership.md) for attribution.
The CSV files contain individual samples; `evidence/` contains the sanitized
heap diagnostics. Compressed text files are lossless gzip files.

Run the harness with a native macOS executable:

```sh
python3 research/c01-session-memory-68149/run_matrix.py --binary /absolute/codex --output /tmp/c01-matrix
python3 research/c01-session-memory-68149/summarize.py /tmp/c01-matrix /tmp/c01.csv
```

The harness creates and deletes isolated synthetic homes and directly starts
the native executable in a PTY. It never executes transcript commands. Use
`--profile-stacks --case 2 --repeats 1` for a separate intrusive allocation
profile. The macOS tools must have permission to inspect the child process.

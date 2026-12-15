# C01 — Session resume memory amplification

Status: static analysis only; runtime reproduction pending. This is fork-local research, not an upstream pull request or a proposed production patch.

Upstream report: https://github.com/openai/codex/issues/68149
Baseline: `74d685f14c11ba00b6e2b53e727348cf23be168d` (fork main at investigation start).
Reported release: CLI 0.177.4, macOS ARM64, embedded app-server (--no-daemon). Do not assume the release and baseline are identical.

## Reported evidence (not independently reproduced)

| Count | Padding bytes | Parsed mode | Heap MiB |
|---:|---:|---|---:|
|40|10|both|19.2|
|20|90000|both|32.1|
|40|90000|both|42.3|
|80|90000|both|62.1|
|40|90000|short|34.4|

The 40–80 slope is 19.8 MiB / 40 = 506.88 KiB per command (~5.77 times 90,000 bytes). The 40-command parsed-short control saves 7.9 MiB (~202 KiB per command), but the fixture itself changes, so this is not a measured savings from a production fix. The original issue reports allocator size classes, not individual allocation backtraces. Distinguish retained heap, RSS/physical footprint, peak allocation and unreachable leaks.

## Source findings (baseline)

All paths below are under codex-rs. Links are pinned to the baseline.

- [app-server-protocol item_builders.rs:47–63,148–](https://github.com/Martin-Aziz/codex/blob/74d685f14c11ba00b6e2b53e727348cf23be168d/codex-rs/app-server-protocol/src/protocol/item_builders.rs#L47-L63): presentation owns a String plus a vector of actions; separate projection and secret redaction must be preserved. The action conversion starts with a cloned iterator; this alone does not establish retained duplication.
- [tui command_lifecycle.rs:301–371](https://github.com/Martin-Aziz/codex/blob/74d685f14c11ba00b6e2b53e727348cf23be168d/codex-rs/tui/src/chatwidget/command_lifecycle.rs#L301-L371): live start clones command and parsed vectors into RunningCommand and potentially an active cell. Live and historical paths must be separated in attribution.
- [tui command_lifecycle.rs:397–447](https://github.com/Martin-Aziz/codex/blob/74d685f14c11ba00b6e2b53e727348cf23be168d/codex-rs/tui/src/chatwidget/command_lifecycle.rs#L397-L447): completion constructs event args/actions before checking running state; may clone vectors during grouping. Temporary work is not proof of persistent retention.
- [tui thread_transcript/tools.rs:131–199](https://github.com/Martin-Aziz/codex/blob/74d685f14c11ba00b6e2b53e727348cf23be168d/codex-rs/tui/src/thread_transcript/tools.rs#L131-L199): additional historical projection path: shlex split and round-trip validation, action conversion, move of both owned vectors into ExecCell. Instrument this as a separate path because the issue fixture specifies paginated history.
- [tui thread_transcript.rs:225–236](https://github.com/Martin-Aziz/codex/blob/74d685f14c11ba00b6e2b53e727348cf23be168d/codex-rs/tui/src/thread_transcript.rs#L225-L236): historical items enter the CommandHistory path.
- [tui exec_cell/model.rs:86–135](https://github.com/Martin-Aziz/codex/blob/74d685f14c11ba00b6e2b53e727348cf23be168d/codex-rs/tui/src/exec_cell/model.rs#L86-L135): ExecCall holds Vec<String> and Vec<ParsedCommand>; grouping distinguishes read/list/search from unknown commands.
- [tui app/history_ui.rs:78–94](https://github.com/Martin-Aziz/codex/blob/74d685f14c11ba00b6e2b53e727348cf23be168d/codex-rs/tui/src/app/history_ui.rs#L78-L94): Arc clones share HistoryCell; do not count these as deep copies.
- [tui exec_cell/render.rs:437–458](https://github.com/Martin-Aziz/codex/blob/74d685f14c11ba00b6e2b53e727348cf23be168d/codex-rs/tui/src/exec_cell/render.rs#L437-L458): rendering has a consumer of Unknown.cmd. Do not remove or blank it without proving equivalent display behavior. Other rendering paths derive display from argv, so exact string equivalence must be checked.

## Reproduction gate

Review and save the upstream author's synthetic reproducer as repro.py outside the repository. Never run real transcript contents or use production CODEX_HOME. Use the actual native executable, not an npm wrapper. First reproduce with the reported release, then repeat against a native build from the pinned baseline, checking each binary version and SHA-256. Do not enable paid CI for this experiment.

```sh
python3 research/c01-session-memory-68149/run_matrix.py --repro /absolute/path/repro.py --output /absolute/path/c01-release --binary /absolute/path/codex
```

The runner repeats the reporter's cases, keeps raw stdout/stderr and metadata and flags invalid samples. It does not interpret allocator output as a proof of ownership. Record median, range and individual second-sample allocated heap values separately; inspect both samples and verify load state. Use fresh processes and identical terminal dimensions; increase fixture drain if the transcript is not loaded. Compare full and short parsed controls at equal N and output size. Avoid uploading real logs, credentials or command history.

## Attribution and experiments

1. Obtain actual allocation stacks or instrument capacity/counts in the embedded server (rollout decode, history page/cache, notifications) and TUI (historical projection, running commands, cells, render/native history caches). Count bytes by owner and lifetime, not just allocations. Measure after resume, overlay open/close, thread switch and teardown; compare idle retention with peak.
2. First isolate historical vs live replay. Use exact equality controls and compare with short parsed strings without treating synthetic truncation as a fix.
3. Only after attribution, consider per-call sharing or a lossless reference to identical argv text; avoid process-global unbounded interning, wire/schema changes or changing persisted data without evidence. If strings differ because of quoting, redaction or parsing, retain distinct data. Investigate repeated transient rendering independently.
4. Proposed acceptance: clear decrease in incremental allocated-heap slope (initial target 20% if attributable, not a guarantee); no loss of full transcript or command action information; unchanged rendering of unknown, compound, quoted, multiline, read/list/search, failed and user-shell cases; live/orphan/background completion and pagination tests; secret redaction parity. No new retained allocation after teardown attributable to a global cache. Report peak and idle heap, resume latency and repeat variability.

## Execution status

No Codex binary, Rust toolchain or macOS heap tool is available in the investigation environment; direct checkout was unavailable. Source inspection used GitHub. No native build, heap sample, Rust test or patch has been executed. The benchmark runner is an unqualified helper until exercised on macOS. No source changes and no upstream comment or PR. Upstream policy: https://github.com/openai/codex/blob/main/docs/contributing.md — contribute actionable findings via the existing issue rather than submitting an external code PR.

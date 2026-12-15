# Environment and qualification

- macOS 27.2.1 (26B131), arm64, Mac16,8, 24 GiB RAM, 14 logical CPUs.
- Installed native app CLI: `codex-cli 0.178.0-alpha.5` at
  `/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex`.
  Version was queried with isolated HOME and CODEX_HOME. It was not used for measurement.
- Reported release: official `rust-v0.177.4` arm64 tarball, native executable
  SHA-256 `6d04966587a2a8e4673cb93d1e2ea42c750b272b30abfa03c69e70a32012dd53`.
- Baseline: `74d685f14c11ba00b6e2b53e727348cf23be168d`. Its source tree
  matches the research branch except for the two research files.
- The pinned Rust toolchain is 1.99.1 with clippy, rustfmt and rust-src.
  Xcode command line tools are available (Apple clang 21). The system provides
  `heap`, `malloc_history`, `vmmap`, `leaks`, `sample` and `xctrace`.
- The workspace builds from `codex-rs` using Cargo and the lockfile. See
  `docs/install.md`. A release build needs a C/C++ toolchain and native dependency
  artifacts. The normal Cargo git checkout of rusty_v8 recursively fetched
  Chromium submodules. For the local build, the v8 Rust crate was exported
  from the exact pinned revision `90a65f887a0c0f048f3784afbcb320b373c8a2e0`
  and temporarily supplied as a path dependency. Only the v8 source entry
  changed in the temporary lockfile. Neither change is part of the patch.
  Build profile overrides: release LTO off, 16 codegen units, four jobs.
- The native baseline reports `codex-cli 0.0.0`; SHA-256
  `2ceb3d2a693585c282a8594f11ce021444ef5e2cf7e9c4b72d6c4c339f34fa99`.
  The binary was built at the pinned source commit with the temporary
  dependency substitution above. The experimental build uses the same
  checkout path, dependency substitution and profile settings.
- Experimental binary: `codex-cli 0.0.0`, SHA-256
  `73bd5fb11d5439af50fc1be9fc1f168006152713b4ea3c981550ad6b78d4a9f7`.
- The release tag resolves to `50c90d2e9294930c2a5ee77eb106498f1e2a096e`.
  The trees differ widely. Among the seven requested files, command lifecycle,
  transcript tools, exec model and render are unchanged; item builders add
  executor identity and a sandbox retry guard, history UI changes image linking
  and insertion hooks, and thread transcript changes user mention decoding.
  The turn detail summary and command splitting files are also unchanged.

## Method

The harness writes the issue's synthetic JSONL into a new temporary directory,
uses an isolated HOME, CODEX_HOME, TMPDIR and 120×40 PTY, and directly execs
the native binary. Transcript command strings are data and are never executed.
The dummy provider points at loopback port 1; no prompt is sent. Each case
gets a fresh process. The ready marker is the rendered `Ran N commands`;
latency starts immediately before PTY creation and ends at that marker.
The harness waits two seconds after readiness, takes two `heap --noContent
--showSizes` samples two seconds apart, then terminates and reaps its child.
The second sample is used for comparisons. Heap bytes are process wide live
malloc blocks; physical footprint and its peak come from heap's task info.
Darwin wait4 maximum RSS is a separate high water measure.

The Python block in the issue was retrieved on 2026-12-15 and reviewed as
data. Its SHA-256 (without the code fences or trailing newline) was
`33ff0621e9387c10a9e31879f432ef267b93368cdf3c88b569a4f1a95b81c50f`.
The harness recreates its fixture and command text. It replaces PATH lookup
and the detached wrapper process with direct exec and explicit child cleanup.
It also waits for a visible readiness marker rather than assuming a fixed
startup time. No transcript command is passed to a shell.

Stack logging is a separate intrusive run on an ad hoc signed copy of the
release executable. The code is the same; the signature and SHA differ.
The OS reported stack logging enabled for only part of the process lifetime.
Do not combine those samples with the ordinary matrix or treat them as a
complete allocation census.

Run from the repository root:

```sh
python3 research/c01-session-memory-68149/run_matrix.py --binary /absolute/codex --output /tmp/c01-matrix
python3 research/c01-session-memory-68149/summarize.py /tmp/c01-matrix /tmp/c01.csv
```

For separate stack diagnostics add `--profile-stacks --case 2 --repeats 1`.
macOS task inspection permissions and an executable that permits stack logging
are required. Profiling changes timing and memory usage.

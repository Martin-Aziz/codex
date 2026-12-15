# Allocation ownership

## Measured release stacks

The separate `evidence/release-profile/largest.txt.gz` sample uses an ad hoc signed copy of
0.177.4 (SHA-256 `557dbb4a3142384f13afa7ca0baf2c6a99882d9c55afae565c78203665094dd5`).
The original executable was used for the ordinary matrix. Stack logging was
enabled for only part of the lifetime, so the stack groups below are a
lower bound on attributable live allocations, not a census.

| Live stack group | Calls | Bytes | Attribution |
|---|---:|---:|---|
| `ExecCell::tool_call_labels` → formatting | 40 | 3,601,640 | Label strings created for tool summaries |
| `serde::private::de::content_clone` | 40 | 3,601,480 | Live Serde copies; owning container not resolved |
| `replay_backend_thread_turns` → `split_command_string` → shlex | 42 | 5,242,912 | Live split argument buffers; includes other calls |
| Unresolved malloc stack | 40 | 3,602,080 | No reliable owner from available symbols |

In the subsequent qualified profile, `live-stacks.txt.gz` and
`peak-stacks.txt.gz` each show 40 calls and 5,242,880 bytes under
`split_command_string`, 40 and 3,601,640 under `tool_call_labels`,
and 40 and 3,601,480 under `content_clone`. The peak here is the
malloc history high water mark, which differs from physical footprint.
The profile is intrusive and uses the ad hoc signed executable.

These are live stack groups from `malloc_history -allBySize`, not sums of
every allocation ever made. The split stack has 42 calls and mixed sizes;
do not equate its total to exactly 40 payloads. Allocator size classes in
`heap` are rounded and cannot alone identify the owning Rust value.

## Source ownership map

| Stage | Ownership and lifetime |
|---|---|
| Rollout decoding | JSONL deserializes a command vector and parsed actions into a turn item. Serde can allocate intermediate content; the observed clone group is live at sampling, but its final owner is unresolved. |
| App server projection | `CommandExecutionPresentation::from_raw` joins argv and redacts it; `command_actions_for_path_uri` clones parsed actions and redacts their command strings. These are separate owned protocol fields. Redaction prevents assuming equality. |
| Historical reconstruction | `CommandHistory::from_item` splits a canonical command string and moves actions through `into_core`; `into_cell` moves both vectors into the exec cell. A noncanonical command follows the fallback path. The sampled replay stack also includes `split_command_string` elsewhere. |
| Live start | `running_commands` owns cloned argv and parsed vectors while the active cell owns another copy. Completion removes the running entry; if it is absent, the event supplies the values. |
| Completed cell | `ExecCall` owns argv, parsed actions and output. `Arc` clones of history cells share the allocation; they do not copy the command strings. |
| Summary index | `TurnDetails` requests `tool_call_labels` and `ToolGroup` retains the resulting strings. The measured label stack supports this source path. Expanded summaries materialize labels for display. |
| Rendering and caches | Rendering can format, wrap, highlight and clone text. Native history and overlay caches have separate lifetimes; their individual byte contributions remain unmeasured. |
| Switching and teardown | Views and cells are dropped or replaced through the thread view lifecycle. The matrix observes idle retention only; it does not establish unreachable allocations or a leak. |

The protocol retains independent values where required by the wire format.
The experimental change keeps an Arc to an existing immutable exec cell for
single label summaries, and compacts oversized split argument buffers.
It does not change protocol fields or redact differently.

## Native baseline stacks

The same intrusive profile on the native baseline is in
`evidence/native-profile/`. Its live and malloc high water groups show:

| Stack | Calls | Bytes |
|---|---:|---:|
| `split_command_string` via shlex | 43 | 5,243,056 |
| `ThreadItem::clone` during primary session attachment | 40 | 3,602,080 |
| `ExecCell::tool_call_labels` | 40 | 3,601,640 |
| `ThreadItem::clone` in a cloned vector | 40 | 3,601,480 |
| `serde::private::de::content_clone` during typed response decoding | 40 | 3,601,480 |

The last two rows are distinct stacks of the same size, not evidence that
one is the owner of the other. The session attachment code clones `turns`
for `set_session` while retaining the original for replay. The response
decoding stack goes through `decode_typed_response` and Serde's tagged
item visitor; its final container has not been traced. Stack logging was
intrusive and active for only part of process lifetime.

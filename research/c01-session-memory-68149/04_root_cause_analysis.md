# Root cause analysis

The independent release matrix reproduces process wide amplification on
resume. At 90,000 padding bytes, median live heap grows from 32.081 MiB
at 20 commands to 62.352 MiB at 80 commands. The slope is approximately
0.505 MiB (517 KiB) per command. The 40-command short parsed control uses
34.744 MiB versus 42.943 MiB for both long fields. The control changes
fixture contents and does not measure a fix.

The separate live allocation stacks in [03_allocation_ownership.md](03_allocation_ownership.md)
show a retained label allocation per command, a Serde content clone per
command, and large buffers from command splitting. Source inspection connects
the label stack to the summary index: the exec cell already owns the command
and the index stores a formatted copy. The split path can retain lexer
capacity beyond the string length.

The evidence supports multiple contributing owners. It does not resolve every
allocation to its final container, establish that every clone is retained, or
prove that all versions follow the same path. The short parsed control also
changes the input to deserialization and projection, so its difference cannot
be assigned solely to `ExecCall.parsed`.

The app server projects redacted command text and redacted actions separately.
Historical replay and live start have different ownership paths. Rendering
and overlay work can allocate transient strings; Arc clones share their
underlying cell. The observed idle heap and peak footprint do not establish an
unreachable allocation leak. A leak claim would require reachability and
repeated teardown evidence.

# Experimental design

The measured summary label stack is a good candidate because the index keeps
a formatted command that the exec cell already owns. The experiment stores an
Arc to the immutable cell for a historical exec cell with exactly one label.
It produces the label through the existing trait when the summary needs it.
Other cells and multiple labels keep their existing representation. Live
summaries continue to use owned labels.

The replay lexer can grow a large argument buffer beyond its length.
After a successful split, the experiment compacts arguments of at least
64 KiB when they have spare capacity. The original bytes and the existing
round trip validation are preserved. No global cache or wire change is used.

Tradeoffs: generating a label on demand may increase rendering work for an
expanded summary. The extra Arc can extend the cell lifetime until the
summary index is invalidated. Shrinking can require a reallocation and copy
at construction. Both changes need comparison against the native baseline.
The Serde clone group remains unresolved and is outside this experiment.

## Result

The native baseline and experimental matrices each used three fresh processes
per case. Using medians of the second heap sample, the 20 to 80 command slope
fell from 513.11 to 385.20 KiB per command (24.93%). The 40 to 80 slope fell
from 512.86 to 386.00 KiB (24.74%). This combines both changes; their
individual effects were not measured in separate builds.

In the intrusive 40-command profile, the split stack changed from 43 calls
totaling 5,243,056 bytes to 40 calls totaling 3,601,480 bytes. The live
`tool_call_labels` group of 3,601,640 bytes was absent from the experimental
profile. The `ThreadItem::clone` and Serde groups remained. Stack logging
covered only part of process lifetime, so absence alone does not prove that
the label function never allocates.

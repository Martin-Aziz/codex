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

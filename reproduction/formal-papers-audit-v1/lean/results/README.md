# Replayed probe outputs

These are the 32 finished probe pairs from the pinned replay record. Each `.lean`
file is the probe source and each `.out` file is its recorded Lean output. The
bytes are copied from the handoff replay evidence; no theorem or receipt bytes
were changed.

The source evidence contained no absolute machine paths in these files, so no
path replacement was needed. If a future replay includes a local path, it must
be written here as `<checkout>/...` before it is committed.

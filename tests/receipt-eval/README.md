# Receipt scoring with Promptfoo

This is an offline evaluation of the scoring setup. Both output producers use
the same pinned arithmetic queries. One reads saved browser receipts and
one generates receipts with the local checker. The scoring function replays
each receipt for the exact input and includes a deliberate digest change.
These fixtures measure whether the scoring setup works.

Run from this directory with Python available on PATH and Node meeting the
specified Promptfoo version's requirements:

```text
npx --yes promptfoo@0.126.0 eval --config promptfooconfig.yaml --no-cache
```

A live comparison can give approved providers the same fixed input list and
retain this scorer. Use separate held-out problems for that comparison.

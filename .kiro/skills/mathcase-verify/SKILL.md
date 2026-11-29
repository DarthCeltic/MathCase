---
name: mathcase-verify
description: Replay a MathCase prime-envelope receipt through the pinned exact-arithmetic checker or run the valid and damaged receipt controls from the repository root.
---

# Verify a MathCase receipt

Replay an existing prime-envelope receipt by running this command from the repository root:

```text
python -B research/number-theory/egyptian-fractions/prime-envelope-v1/check_input.py --verify PATH_TO_RECEIPT.json
```

For a pinned example, use `research/number-theory/egyptian-fractions/prime-envelope-v1/fixtures/browser-v1-883-s3.json`. Expect exit 0 and `REPLAY_MATCH`.

To exercise the valid and damaged controls together, run:

```text
python -B -m unittest discover -s research/number-theory/egyptian-fractions/prime-envelope-v1 -p test_check_input.py -v
```

The CLI control edits a copy in a temporary directory and checks rejection under normal and optimized Python. Report the input, exit status, checker verdict, and what the particular receipt covers. A matching replay verifies the recorded finite arithmetic result for the supplied prime and offset. Other receipt schemas have their own checkers in the public case catalog.

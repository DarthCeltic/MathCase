# Optional verification checks

To compare the live Weak Schur radius search with an exhaustive reference on
small generated inputs, install the pinned test dependency and run:

```text
python -m pip install -r tests/optional/requirements.txt
python -B tests/optional/weak_schur_radius_properties.py -v
```

The generated cases test the implementation. Explicit examples cover a
one-edit repair, the same input at radius zero, and the distinct-addend rule
that allows 1 and 2 to share a color. A verdict from this test covers the
small instances exercised here. The public 208 search has its own receipts.

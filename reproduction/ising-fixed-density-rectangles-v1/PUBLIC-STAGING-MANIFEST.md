# Public staging allowlist

The intended public payload is:

```text
README.md
INDEPENDENT_REVIEW.md
low_boundary_transfer_rect.cpp
verify_rect_transfer.py
rect6x8.json
rect6x10.json
rect8x6.json
rect8x10.json
rect10x8.json
rect6x8-damaged.json
verify-normal.json
verify-optimized.json
verify-damaged.json
independent_transfer.py
independent-receipt.json
rect6x8-python.json
rect6x10-python.json
rect8x6-python.json
rect8x6-python-optimized.json
PUBLIC-STAGING-MANIFEST.md
SHA256SUMS
```

The verifier receipts are included as replay evidence. Normal and optimized
verification must pass; the damaged control must fail.

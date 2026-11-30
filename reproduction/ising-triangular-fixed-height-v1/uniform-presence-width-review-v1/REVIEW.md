# Independent review record

## Result

No counterexample was found in the stated candidate scope.  Direct
enumeration and an independent column DP agree on all six first/preceding
rows.  At the proposed first widths (3,6), (4,8), and (5,8), every target
bin board contains both a zero and a full column.  At the preceding widths
the missing-uniform boards are present, so the sharpness distinction is
not cosmetic.

The status remains **proof candidate pending human proof and priority
review**.  The scripts are falsification controls; they do not replace a
formal proof.

## Exact independent outputs

`redteam_h3.py` exhausts all h=3,C=4 and h=3,C=6 half-filled labeled
boards.  Normal and `-O` output are byte-identical, SHA-256
`7a38039c502b81d2bb7c101a0aa9cc3934f00e8d722a1be857b39052b06a40d6`
for the normalized Git capture (the local Windows CRLF capture is
`80ff1ecfcb352206059cd7beba79c5f4dc92864d1474330711c87e25bcc31cb5`).
The h=3,C=6 enumeration covers 48,620 boards and returns target bins
(144,72,738), all with both uniform types.

`redteam_transfer.py` independently returns:

```
(3,4) (108,264,264)    (3,6) (144,72,738)
(4,6) (384,672,3064)   (4,8) (512,896,4384)
(5,6) (870,3300,21180) (5,8) (1120,3520,19040)
```

Normal and `python -I -B -O` outputs are byte-identical, SHA-256
`8f50099f46254a1d65f37e3351cc4897bc3f9131bbc04ade481d9c3a589550bf`
for the normalized Git captures (the local Windows CRLF capture is
`a1a8c61494bd9a8fc76dfcaf2dbea4e1c229d26f9b1064653c17e9580cf4dd79`).
The physical receipt is independently pinned at SHA-256
`55050e9c6634483f391089a666b5ffc89165a182a1497882dd4e87b0c90af1c9`.

## What to challenge

1. Verify the unwrapped diagonal path argument and the separate endpoint
   count at the seam.
2. Re-derive the `C/z` labeling factor for a two-run and a three-run
   skeleton; a duplicate rotation would change the coefficients.
3. Check that the cost-6 equal-gap plus excess-2 opposite-gap list is
   complete at the upper target bin.
4. Recheck the h=3,C=6 template-length argument and the h=4..11 finite
   boundary bounds.
5. Compare the graph convention (right, down, down-right) before using
   any historical Ising count as a priority comparison.

The preceding-width physical rows are intentionally retained as
counter-controls.  No global impossibility statement, outside adoption,
or priority claim follows from this packet.

The repository root supplies Apache-2.0 licensing and `CITATION.cff`.

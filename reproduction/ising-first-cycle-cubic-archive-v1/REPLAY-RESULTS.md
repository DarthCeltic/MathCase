# Added replay results

These are the bounded checks added in this release, run from the exact package
directory with Python 3.10+.

| Check | Normal | Optimized (-O) | Deliberate rejection |
|---|---|---|---|
| k=24 half-transfer | PASS_K24_EXACT_LOW_CUT | PASS_K24_EXACT_LOW_CUT; same JSON | `--tamper` exits 1 (130 changed to 131) |
| general d formulas and q=60 witness | PASS_GENERAL_DEGREE_FORMULAS | same JSON | `--tamper` exits 1 (q=60 changed to 61) |
| all fixed-size rows | PASS_ALL_SLICES | PASS_ALL_SLICES; same histogram | changed saved receipt with `--expect` exits 1 |
| independent all-slices edge frontier | PASS_INDEPENDENT_ALL_SLICES | also checked in the source packet | n/a |

The k=24 low bins are 1, 2, 130, 1595 at cuts 2, 4, 6, 8.  The all-slices
histogram SHA is
`3ffc489ad5e047ee8e982de6f235c4de61f96b4be5af658b154e8de4e49144b0`.
The d=4 boundary construction has q=60 and margin -496.  The package
SHA256SUMS manifest is checked against staged Git bytes before each release.


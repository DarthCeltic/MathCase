# Intake records: Leaps in Bounds

Lower and upper bounds on mathematical constants, with the source and date of each, copied from the Leaps in Bounds registry. MathCase has not checked any of them: every row is **as recorded**, and carries what the registry says about it, as "recorded by the registry as ...; not checked by MathCase". A certificate the registry calls verified is the registry's check, not MathCase's.

**"Verified certificate" means the registry records a certificate that it verified. It does not mean MathCase verified anything.** "Attested certificate" is likewise the registry's record.

## Source, licence and attribution

- Source: [daniel-munro/leaps-in-bounds](https://github.com/daniel-munro/leaps-in-bounds) at `22e9f80d262db710717d876bfe548e08340c7a94`.
- Licence: MIT License, "Copyright (c) 2025 Daniel Munro". The licence text is kept in [`UPSTREAM-LICENSE`](UPSTREAM-LICENSE).
- Attribution: Leaps in Bounds, Daniel Munro and contributors.
- Changes: MathCase selected and reformatted the data. No certificate evidence, checker code, proof, image, note or submitter's name or affiliation is copied. A certificate row gives the certificate's id and a link to its page in the registry, where the credit is shown. Cited publications keep their own author lines.
- Read: 2026-12-23.

## What a row is

- Every line of `literature/bounds/*.csv`, in file order, with its value exactly as written. The files can be rebuilt byte for byte from the records, and `records.json` holds each file's SHA-256.
- One row for each verified or attested certificate that has no line there and improves on every earlier record for its constant and side, by the registry's convention of about seven figures (integers exactly).
- `certificates.json` lists every verified or attested certificate (path, constant, side, value, status, date), so that the tier and date of each row can be checked. "Verified" means the certificate is listed in the registry's `certificates/verified.yml`; MathCase did not re-hash or run it.

`records.json` holds the counts, including what was left out and why, per constant. A reply for a constant says how many of its certificates are not carried and why (out of range, duplicate, non-improving), beside the number of rows it holds.

## Three rules

- **Evidence class.** The label is the registry's own, worked out by the registry's convention: a certificate of the same constant and side that is at least as strong when values are compared to seven figures, and otherwise "original source" or "survey or database only" from what the row cites. Where that certificate does not reach the row's value compared exactly, MathCase adds its own note, `certificate_matches_to_seven_figures_only`.
- **Date.** `date` is only a date the registry records for that row's own value, the source's own or that of the certificate it counts as the discovery (named in `date_from`), and is otherwise empty and noted `no_date`. `certificate_recorded` is when a certificate of exactly that value was recorded, which is not when the bound was found, so it neither dates an undated row nor orders the history.
- **Best recorded.** The best recorded bound of a side is the strongest of all its carried rows, compared exactly. Where a side has a value that is not compared (a tower of exponents, say), one that is not earlier than the strongest compared value is shown instead, chosen by date and said to be.

A value with a root, pi or a sine is worked out to sixty figures for these comparisons.

## Marks on rows

No row is dropped or repaired. A `series_note` says what does not fit: `no_date` (listed outside the dated series), `no_source`, `certificate_matches_to_seven_figures_only`, `weaker_than_earlier`, `crosses_other_side`, `value_not_compared`, and `outside_registry_range` (a constant the registry's published tables do not list: 693 rows, 353 of them labelled with a certificate; their labels come from the registry's repository at the pinned revision). The two marks that compare values allow for rounding: integers are compared exactly, other values agree when they agree to about seven figures.

## Reading it

`mathcase_find_case` finds a constant; `mathcase_get_evidence` with `intake:leaps-in-bounds:<constant>` gives the best recorded bounds and the dated series, and with `intake:leaps-in-bounds:<row>` gives one row and its citation. A long series omits its earliest rows from one reply and says how many. Every reply that shows a bound names the registry, its address, the pinned revision, the date read, the MIT credit line, and says the statuses are the registry's and were not checked by MathCase.

No receipt stands behind a reported bound, so the reader loads `records.json` only when it matches the hash in `mathcase-package.json`.

## Commands

From the repository root:

```sh
python -I -B reproduction/intake-leaps-in-bounds-v1/build_checks.py --check
python -I -B -m unittest discover -s tests -t . -p test_intake_bounds.py
python -I -B reproduction/intake-leaps-in-bounds-v1/extract_records.py <checkout> --check
```

The last command needs a checkout of the source at the pinned revision and PyYAML. It reads the data files and runs nothing from them.

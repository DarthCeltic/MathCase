# Intake records: Fungrim

Exact values, table rows and identities copied from Fungrim and checked, where an existing checker fits, by MathCase's own exact arithmetic.

A record says what the source says. MathCase derives its label when it is asked: **checked here** (a stored receipt replays and matches the record's own statement; the method and conditions are named), **not confirmed**, or **as recorded** by the source at the pinned revision. No label is stored in `records.json`.

## Source, licence and attribution

- Source: [fredrik-johansson/fungrim](https://github.com/fredrik-johansson/fungrim) at `b7c3ca6e565e1058638cab6ba2bc811090296767`.
- Licence: MIT License, Copyright (c) 2019 Fredrik Johansson. The licence text is kept in [`UPSTREAM-LICENSE`](UPSTREAM-LICENSE).
- Attribution: Fungrim, Fredrik Johansson.
- Changes: MathCase selected, translated and reformatted the entries. The source has no `NOTICE` file.

## Contents and limits

326 records from 3130 entries: factorials, binomial rows 8, 10, 12 and 15, gcd and lcm rows 0 and 12, prime counts, primes, totients to 40, Chebyshev recurrence steps and a few exact trigonometric, complex and power values. 267 are checked here. The other 59 stay as recorded because the checker refused them: a prime count above the exact sieve limit of 10^7, the count below 2, gcd(0,0) and lcm(0,0), or a binomial with k > n. A Chebyshev record checks only that three table rows satisfy the recurrence, not that they are the Chebyshev polynomials. The source's `Assumptions` are carried as the record's condition text. `records.json` counts every entry or row left out, by reason. Entries needing special functions are not taken.

## Commands

From the repository root:

```sh
python -I -B reproduction/intake-fungrim-v1/build_checks.py --check
python -I -B -m unittest discover -s tests -t . -p test_intake_records.py
```

`build_checks.py` without `--check` rewrites `checks.json` by running the existing MathCase checkers on `records.json`. `python -I -B reproduction/intake-fungrim-v1/extract_records.py <checkout>` rewrites `records.json` from a checkout of the source at the pinned revision; it reads the files as text and runs none of them.

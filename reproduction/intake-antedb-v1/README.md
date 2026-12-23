# Intake records: ANTEDB exponent pairs

Exponent pairs and their literature reference keys copied from the Analytic Number Theory Exponent Database. That a pair is an exponent pair is recorded only; a few exact arithmetic side facts are checked.

A record says what the source says. MathCase derives its label when it is asked: **checked here** (a stored receipt replays and matches the record's own statement; the method and conditions are named), **not confirmed**, or **as recorded** by the source at the pinned revision. No label is stored in `records.json`.

## Source, licence and attribution

- Source: [teorth/expdb](https://github.com/teorth/expdb) at `7bad7b1392103c2fc4491b753332444167682fd2`.
- Licence: Apache License 2.0. The licence text is kept in [`UPSTREAM-LICENSE`](UPSTREAM-LICENSE).
- Attribution: Analytic Number Theory Exponent Database, Terence Tao, Timothy Trudgian, Andrew Yang and contributors.
- Changes: MathCase selected, translated and reformatted the entries. The source has no `NOTICE` file.

## Contents and limits

30 records. Each is partly checked: the claim that (k, l) is an exponent pair is as recorded, with the source's reference key, and MathCase does not check the cited literature. Checked here are only that 0 <= k <= 1/2 <= l <= 1 and k + l <= 1, and, where it applies, l = k + 1/2, l = 1 - m k for a whole m, or the arithmetic of a stated van der Corput A/B derivation (which assumes the two processes and the starting pair). No "best known" claim is recorded or checked.

## Commands

From the repository root:

```sh
python -I -B reproduction/intake-antedb-v1/build_checks.py --check
python -I -B -m unittest discover -s tests -t . -p test_intake_records.py
```

`build_checks.py` without `--check` rewrites `checks.json` by running the existing MathCase checkers on `records.json`. `python -I -B reproduction/intake-antedb-v1/extract_records.py <checkout>` rewrites `records.json` from a checkout of the source at the pinned revision; it reads the files as text and runs none of them.

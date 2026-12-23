# Intake records: Equational Theories Project

Magma laws, implications and non-implications copied from the Equational Theories Project. A non-implication is checked by enumerating the stored finite magma; implications and laws are recorded only.

A record says what the source says. MathCase derives its label when it is asked: **checked here** (a stored receipt replays and matches the record's own statement; the method and conditions are named), **not confirmed**, or **as recorded** by the source at the pinned revision. No label is stored in `records.json`.

## Source, licence and attribution

- Source: [teorth/equational_theories](https://github.com/teorth/equational_theories) at `c680a76783d26778c910823416cc40a48df7518d`.
- Licence: Apache License 2.0. The licence text is kept in [`UPSTREAM-LICENSE`](UPSTREAM-LICENSE).
- Attribution: Equational Theories Project, Terence Tao and contributors.
- Changes: MathCase selected, translated and reformatted the entries. The source has no `NOTICE` file.

## Contents and limits

677 records: 220 non-implications, 97 implications and the 360 laws they name. Each non-implication is checked here by trying every assignment in a stored magma of order at most 4; the check re-verifies the table and does not rely on the source's assertion. Law numbers and law text are the source's; MathCase does not check that they match any other numbering. The 97 implications are Lean theorems in the source's `Subgraph.lean`; MathCase has not built or replayed them and has no prover here, so they are as recorded. Eight further theorem headers name laws outside the numbered list and are left out. Tables of order above 4 are not taken.

## Commands

From the repository root:

```sh
python -I -B reproduction/intake-equational-theories-v1/build_checks.py --check
python -I -B -m unittest discover -s tests -t . -p test_intake_records.py
```

`build_checks.py` without `--check` rewrites `checks.json` by running the existing MathCase checkers on `records.json`. `python -I -B reproduction/intake-equational-theories-v1/extract_records.py <checkout>` rewrites `records.json` from a checkout of the source at the pinned revision; it reads the files as text and runs none of them.

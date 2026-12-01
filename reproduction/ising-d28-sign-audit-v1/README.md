# CAP30 D28 algebra-only sign audit

This small package independently expands the three CAP30 formulas and checks
their sign transition. It does not enumerate boards and does not import the
CAP30 producer, so it is an algebraic consequence check rather than a second
proof of the combinatorial formulas.

From this directory, run:

```text
python -I -B check_sign.py
python -I -B -O check_sign.py
python -I -B check_sign.py --damage
```

The first two commands exit 0 and print byte-identical receipts. The damaged
command exits 1. To save a new receipt, pass a fresh path such as
`--output NEW.json`; an existing `--output` path is refused rather than
replaced.
`SHA256SUMS` covers the source, receipts, and the captured negative controls;
`existing-path.txt` records the overwrite refusal without embedding a local
checkout path.

The exact identity checked is

```text
D28(C) = -16 C^2 q(C)
q(C) = C^4 - 32 C^3 - 2044 C^2 - 3200 C + 157284.
```

All even `C=10..64` values are checked directly. For `C>=66`, the audit checks
`q(66)>0`, `q'(66)>0`, and `q''(66)>0`; `q''` is increasing on that range, so
the polynomial tail is positive and `D28` is negative. The CAP30 proof
candidate's template/composition assumptions remain outside this audit, and no
priority or all-height claim follows.

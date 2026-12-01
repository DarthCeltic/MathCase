# 5D antipodal kissing certificate replay

This public packet replays the exact rational antipodal linear-programming
certificate used in the published 5D kissing-number literature.  For an
antipodal kissing configuration in `R^5`, the polynomial

```text
1 + (28/3) Phi_2(t) + (32/3) Phi_4(t) = 28 t^2 (t^2 - 1/4)
```

is nonpositive for `0 <= t <= 1/2`.  The antipodal LP bound is therefore
`2 + 2(28/3 + 32/3) = 42`.  At equality, the positive certificate
coefficients force the degree-2 Gegenbauer kernel sum to vanish.  Its PSD
property gives per-point squared-inner-product sum `42/5`; after the self and
antipodal points, the number of `|inner product|=1/2` neighbors would be
`4(42/5-2)=128/5`, impossible.  The replay also solves the traditional
distance-distribution equations, obtaining `alpha(0)=72/5` and
`alpha(1/2)=64/5`, as a secondary cross-check.  Thus the packet supports the
restricted statement `M <= 40` for antipodal 5D kissing configurations, not
the global conjecture `tau_5=40`.

## Replay

```text
python -I -B check_antipodal.py
python -I -B check_antipodal.py --output fresh-receipt.json
python -I -B verify.py antipodal-lp-receipt.json
python -I -B make_damage.py antipodal-lp-receipt.json fresh-damaged.json
python -I -B verify.py fresh-damaged.json     # must exit 1
python -I -B -O verify.py antipodal-lp-receipt.json
python -I -B -O verify.py fresh-damaged.json  # must exit 1
```

Both producer commands are read-only unless a new `--output` path is passed.
Fresh receipt and damage outputs use exclusive creation; existing files are
never overwritten. The committed `antipodal-lp-receipt.json` and `damaged.json`
remain stable replay inputs.

All arithmetic is exact `Fraction` arithmetic and has no third-party
dependency.  The existing D5 root local-maximality packet is the separate
constructive check; this packet is a literature-certificate replay.

## Sources and scope

Boyvalenkov, *Nonexistence of certain symmetric spherical codes*, Designs,
Codes and Cryptography 3 (1993), 69--74, DOI
<https://doi.org/10.1007/BF01389356>.

Anstreicher, *Improved Linear Programming Bounds for Antipodal Spherical
Codes*, Discrete & Computational Geometry 28 (2002), 107--114, DOI
<https://doi.org/10.1007/s00454-001-0080-5>.

The equality step uses the standard positive-semidefinite Gegenbauer kernel
fact from the Delsarte method; it is stated explicitly so the packet does not
silently rely on the separate distance-invariance theorem.  No claim is made
here about a 41-vector configuration, the global upper bound `tau_5 <= 40`,
or priority.  Human proof review remains open.

# Five-dimensional kissing: exact D5 local-maximality audit

This public packet verifies the standard 40-point (D_5) kissing
configuration and proves, with exact inequalities, that no single additional
unit vector can be appended to that particular configuration.

## What is checked

The vectors are the 40 integer numerators (+/- e_i +/- e_j), divided by
sqrt(2).  The producer checks all 40 norms and all 780 unordered pairs
using integer dot products.  Since a normalized dot product is the integer dot
product divided by 2, the kissing bound is `integer_dot <= 1`.

The local obstruction is independent of a numerical optimizer.  If a new unit
vector has coordinates x_i, the presence of both r and -r for each D5 root
forces |x_i|+|x_j| <= 1/sqrt(2).  With absolute coordinates sorted as
a >= b >= c >= d >= e >= 0 and S=1,

```
S <= a^2 + 4 b^2
5(a+b)^2 - 4(a^2+4b^2) = (a-b)(a+11b) >= 0,
```

so (a+b)^2 >= 4/5, contradicting (a+b)^2 <= 1/2.  This is a
local maximality result for D5, not a global upper bound for all
five-dimensional configurations.

## Replay

From this directory:

```text
python -I -B check_d5.py
python -I -B verify.py
python -I -B -O verify.py
python -I -B audit_independent.py result.json
python -I -B -O audit_independent.py result.json
```

`check_d5.py` is read-only by default. To emit a fresh receipt, pass a new
path such as `--output fresh-receipt.json`; output creation is exclusive and
an existing file is never overwritten. The committed `result.json` remains
the stable replay input.

Expected verifier output is `VERIFIED_D5_40_LOCAL_MAX 40 780`.
The independent audit reports `AUDIT_PASS_D5_RECONSTRUCTION 40 780 1`;
its damaged control exits 1 in both modes.

The unrestricted problem remains open. The D5 construction supplies the
40-point lower bound; a recent exact-certificate preprint reports an upper
bound of 43, while the published general upper bound is 44. This packet does
not claim 41 vectors, a 42 bound, or `tau(5)=40`. Human proof and priority
review remain open.

For the restricted antipodal class, see the separate
[antipodal LP certificate](../kissing-5d-antipodal-lp-v1/README.md). That
classical result is not a proof for unrestricted configurations.

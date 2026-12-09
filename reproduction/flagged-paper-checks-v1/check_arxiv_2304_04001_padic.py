"""arXiv:2304.04001v1 (Aliev, Rozikov), Theorem 10(b): a p-adic iteration, checked independently.

Paper: arXiv:2304.04001, version 1 (the version read).
Statement checked: with f(x) = (x+a)/(bx+c) over C_p, b != 0 and c != ab (4.1), alpha = beta =
(1+c)/2 when (c-1)^2+4ab = 0, and K_q = sum alpha^(q-j-1) beta^j (the theorem needs K_q != 0 for
all q >= 2), claim (b) says that if (c-1)^2+4ab = 0 then f^n(x) -> x1 = (1-c)/(2b) p-adically for
every x outside Fix(f) and the pole orbit P_p. The test uses a=-1, b=1, c=3, x=0, which are rational,
so the same numbers serve every prime p; all arithmetic is exact. It shows f^n(0) = -n/(n+2), that
the orbit never reaches the pole or the fixed point, that the p-adic distance to x1 = -1 does not
shrink, and that along n = p^m the orbit returns p-adically to the start point 0.
Provenance: found by DeepMind's Formal Papers corpus; confirmed here by an independent check.

Replay: python -I -B reproduction/flagged-paper-checks-v1/check_arxiv_2304_04001_padic.py
Exit status: 0 when the check reproduces the finding, 1 on any mismatch. Standard library only.
This is a check of one stated instance in one arXiv version; it says nothing about later versions.
"""
from fractions import Fraction as F
import sys

a, b, c = F(-1), F(1), F(3)
assert b != 0 and c != a * b and (c - 1) ** 2 + 4 * a * b == 0
alpha = (1 + c) / 2
assert all(q * alpha ** (q - 1) != 0 for q in range(2, 200))      # K_q = q*alpha^(q-1) when alpha = beta
x1 = (1 - c) / (2 * b)
pole = -c / b
f = lambda x: (x + a) / (b * x + c)
assert f(x1) == x1
def vp(q, p):     # p-adic valuation of a nonzero rational
    n, d, v = q.numerator, q.denominator, 0
    while n % p == 0:
        n //= p
        v += 1
    while d % p == 0:
        d //= p
        v -= 1
    return v
x = F(0)
N = 20000
ok_closed = True
hit_pole = False
maxval = {p: None for p in (2, 3, 5, 7, 11, 13)}
for n in range(1, N + 1):
    if x == pole:
        hit_pole = True
        break
    x = f(x)
    ok_closed &= (x == F(-n, n + 2))
    d = x - x1
    assert d != 0
    for p in maxval:
        v = vp(d, p)
        maxval[p] = v if maxval[p] is None else max(maxval[p], v)
print("x1 =", x1, " pole =", pole, " orbit of 0 hits pole or fixed point within", N, "steps:", hit_pole)
print("closed form f^n(0) = -n/(n+2) holds for n = 1 ..", N, ":", ok_closed)
print("largest p-adic valuation of f^n(0) - x1 over those n (convergence to x1 would need this to grow without bound):", maxval)
# along n = p^m the orbit returns p-adically to the START point 0, not to x1:
returns = {}
for p in (3, 5):
    returns[p] = [vp(F(-(p ** m), p ** m + 2), p) for m in range(1, 7)]
    print("p =", p, ": valuation of f^(p^m)(0) - 0 for m=1..6:", returns[p])

reproduced = (ok_closed and not hit_pole and x1 == -1 and max(maxval.values()) <= 1
              and returns == {3: [1, 2, 3, 4, 5, 6], 5: [1, 2, 3, 4, 5, 6]})
print("REPRODUCED: f^n(0) does not converge p-adically to x1; it returns to 0 along n = p^m" if reproduced else "MISMATCH: the check did not reproduce the finding")
sys.exit(0 if reproduced else 1)

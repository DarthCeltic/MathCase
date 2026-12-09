"""arXiv:2212.08288v1, Proposition 3.1: a 3x3 example, checked independently.

Paper: arXiv:2212.08288, version 1 (the version read).
Statement checked: on T = [[0,0,64],[1,0,0],[0,4,0]] with alpha = 1/16 and beta = 64, and the
paper's definition (p. 3) 0 <= alpha <= 1 <= beta and alpha^2 |T|^2 <= |T*|^2 <= beta^2 |T|^2, the
claim of Proposition 3.1 is (|T|+|T*|)/2 <= min{alpha^(-1/2), beta^(1/2)} (|T| # |T*|). All the
matrices here come out diagonal, so the geometric mean # is the entrywise square root of the product
and every step is exact rational arithmetic. The check confirms the hypotheses hold, then compares
the two sides entry by entry.
Provenance: found by DeepMind's Formal Papers corpus; confirmed here by an independent check.

Replay: python -I -B reproduction/flagged-paper-checks-v1/check_arxiv_2212_08288_ppt.py
Exit status: 0 when the check reproduces the finding, 1 on any mismatch. Standard library only.
This is a check of one stated instance in one arXiv version; it says nothing about later versions.
"""
from fractions import Fraction as F
import math
import sys

T = [[0, 0, 64], [1, 0, 0], [0, 4, 0]]
def mm(A, B): return [[sum(F(A[i][k]) * F(B[k][j]) for k in range(3)) for j in range(3)] for i in range(3)]
Tt = [[T[j][i] for j in range(3)] for i in range(3)]
TsT = mm(Tt, T)
TTs = mm(T, Tt)
diag = lambda M: all(M[i][j] == 0 for i in range(3) for j in range(3) if i != j)
print("T*T =", [int(TsT[i][i]) for i in range(3)], "diagonal:", diag(TsT), " TT* =", [int(TTs[i][i]) for i in range(3)], "diagonal:", diag(TTs))
absT = [math.isqrt(int(TsT[i][i])) for i in range(3)]
absTs = [math.isqrt(int(TTs[i][i])) for i in range(3)]
assert all(a * a == TsT[i][i] for i, a in enumerate(absT)) and all(a * a == TTs[i][i] for i, a in enumerate(absTs))
print("|T| =", absT, " |T*| =", absTs)
a, b = F(1, 16), F(64)
sandwich = all(a * a * TsT[i][i] <= TTs[i][i] <= b * b * TsT[i][i] for i in range(3))
ordered = 0 <= a <= 1 <= b
print("alpha^2|T|^2 <= |T*|^2 <= beta^2|T|^2:", sandwich, " 0<=alpha<=1<=beta:", ordered)
gm = [math.isqrt(absT[i] * absTs[i]) for i in range(3)]
assert all(g * g == absT[i] * absTs[i] for i, g in enumerate(gm))
print("|T| # |T*| (commuting diagonals, so entrywise sqrt of product) =", gm)
c = min(4, 8)   # alpha^(-1/2)=4, beta^(1/2)=8
assert F(4) ** 2 == 1 / a and 8 * 8 == b
lhs = [F(absT[i] + absTs[i], 2) for i in range(3)]
rhs = [c * g for g in gm]
holds = [l <= r for l, r in zip(lhs, rhs)]
print("LHS diag =", [str(x) for x in lhs], " RHS diag =", rhs, " LHS<=RHS entrywise:", holds)
normal = TsT == TTs
print("T normal?", normal)

reproduced = (diag(TsT) and diag(TTs) and sandwich and ordered and holds == [False, True, True] and not normal)
print("REPRODUCED: the hypotheses hold and the claimed inequality fails at the first diagonal entry" if reproduced else "MISMATCH: the check did not reproduce the finding")
sys.exit(0 if reproduced else 1)

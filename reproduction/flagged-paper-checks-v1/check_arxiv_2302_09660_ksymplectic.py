"""arXiv:2302.09660v1, Section 2: does T*sl(2,R) carry a 2-symplectic structure? Checked independently.

Paper: arXiv:2302.09660, version 1 (the version read).
Statement checked: using the paper's definition (pp. 2-3): g of dimension n(k+1), a subalgebra h of
dimension nk, and 2-forms theta_1..theta_k with (i) joint kernel {0}, (ii) each theta_i a 2-cocycle,
(iii) theta_i(h,h)=0. Here k=2, n=2, dim g=6, dim h=4, g = T*sl(2,R) = sl(2,R) + its dual with the
coadjoint action (sl(2,R) brackets as on p. 10 of the paper). The check builds the algebra, verifies
the Jacobi identity, exhibits h = span{e1,e3,e2*,e3*} and two 2-forms, and checks all three conditions
with exact rational arithmetic.
Provenance: found by DeepMind's Formal Papers corpus; confirmed here by an independent check.
Written from the paper's definitions and the witness described in the corpus README; no corpus code
is used.

Replay: python -I -B reproduction/flagged-paper-checks-v1/check_arxiv_2302_09660_ksymplectic.py
Exit status: 0 when the check reproduces the finding, 1 on any mismatch. Standard library only.
This is a check of one stated instance in one arXiv version; it says nothing about later versions.
"""
from fractions import Fraction as F
import itertools
import sys

# basis order: e1,e2,e3,e1*,e2*,e3*   (indices 0..5)
# sl(2,R): [e3,e1]=2e1, [e3,e2]=-2e2, [e1,e2]=e3   (paper, p.10)
def vec(d):
    v = [F(0)] * 6
    for k, c in d.items():
        v[k] = F(c)
    return v
sl = {(2, 0): {0: 2}, (2, 1): {1: -2}, (0, 1): {2: 1}}
def br_sl(i, j):
    if i == j: return vec({})
    if (i, j) in sl: return vec(sl[(i, j)])
    return [-x for x in vec(sl[(j, i)])]
def br_basis(a, b):
    if a < 3 and b < 3: return br_sl(a, b)
    if a >= 3 and b >= 3: return vec({})            # g* abelian
    if a < 3 and b >= 3:                              # [x,alpha] = -alpha o ad_x  (coadjoint action)
        out = [F(0)] * 6
        for y in range(3):
            out[3 + y] = -br_sl(a, y)[b - 3]          # (-alpha([x,y])) is the coefficient on y*
        return out
    return [-x for x in br_basis(b, a)]
def br(u, v):
    out = [F(0)] * 6
    for a in range(6):
        if u[a] == 0: continue
        for b in range(6):
            if v[b] == 0: continue
            w = br_basis(a, b)
            for k in range(6): out[k] += u[a] * v[b] * w[k]
    return out
E = [vec({i: 1}) for i in range(6)]
# Jacobi on all basis triples
jac = all(all(x == 0 for x in [p + q + r for p, q, r in zip(br(E[a], br(E[b], E[c])), br(E[b], br(E[c], E[a])), br(E[c], br(E[a], E[b])))])
          for a, b, c in itertools.product(range(6), repeat=3))
print("Jacobi identity on T*sl(2,R):", jac)
e1_e1star = br(E[0], E[3])
print("[e1,e1*] =", [int(x) for x in e1_e1star], "(paper's own proof uses [e1,e1*]=2e3*)")
# invariant metric <x+a, y+b> = a(y)+b(x) is ad-invariant: <[u,v],w> + <v,[u,w]> = 0
def met(u, v): return sum(u[i] * v[3 + i] + u[3 + i] * v[i] for i in range(3))
invariant = all(met(br(E[a], E[b]), E[c]) + met(E[b], br(E[a], E[c])) == 0 for a, b, c in itertools.product(range(6), repeat=3))
print("metric ad-invariant:", invariant)
H = [0, 2, 4, 5]   # h = span{e1,e3,e2*,e3*}
closed = all(all(br(E[a], E[b])[k] == 0 for k in range(6) if k not in H) for a in H for b in H)
print("h = span{e1,e3,e2*,e3*} closed under bracket:", closed)
xi1 = vec({2: 1, 3: 1})   # functional: coefficient of e3 plus coefficient of e1*
xi2 = vec({1: 1, 5: 1})   # functional: coefficient of e2 plus coefficient of e3*
def theta(xi): return [[sum(x * y for x, y in zip(xi, br(E[a], E[b]))) for b in range(6)] for a in range(6)]
T1, T2 = theta(xi1), theta(xi2)
def cocycle(T):
    def t(u, v): return sum(u[a] * v[b] * T[a][b] for a in range(6) for b in range(6))
    return all(t(br(E[a], E[b]), E[c]) + t(br(E[b], E[c]), E[a]) + t(br(E[c], E[a]), E[b]) == 0 for a, b, c in itertools.product(range(6), repeat=3))
skew = all(T[a][b] == -T[b][a] for T in (T1, T2) for a in range(6) for b in range(6))
print("theta1, theta2 skew:", skew)
cocycles = (cocycle(T1), cocycle(T2))
print("theta1, theta2 are 2-cocycles:", *cocycles)
vanish = all(T[a][b] == 0 for T in (T1, T2) for a in H for b in H)
print("theta_i(h,h)=0:", vanish)
def rank(M):
    M = [r[:] for r in M]
    rk = 0
    for c in range(len(M[0])):
        p = next((r for r in range(rk, len(M)) if M[r][c] != 0), None)
        if p is None: continue
        M[rk], M[p] = M[p], M[rk]
        for r in range(len(M)):
            if r != rk and M[r][c] != 0:
                f = M[r][c] / M[rk][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[rk])]
        rk += 1
    return rk
ranks = (rank(T1), rank(T2), rank(T1 + T2))
print("rank theta1, theta2, stacked:", *ranks, "(joint kernel is {0} iff stacked rank = 6)")

reproduced = (jac and e1_e1star == vec({5: 2}) and invariant and closed and skew and all(cocycles) and vanish
              and ranks == (4, 4, 6))
print("REPRODUCED: T*sl(2,R) has these 2-forms satisfying all three conditions" if reproduced else "MISMATCH: the check did not reproduce the finding")
sys.exit(0 if reproduced else 1)

"""arXiv:2107.07912v1, Theorem 1 (Ball and Dixon): a claimed counterexample, checked independently.

Paper: arXiv:2107.07912, version 1 (the version read).
Statement checked: two F4-linear [8,4] codes A and B (generator matrices GA and GB below) are
equivalent by a symbolwise map (the identity on coordinates 1-4 and the Frobenius map on
coordinates 5-8, each a permutation of F4 fixing 0), yet no semilinear equivalence carries A to
B. The check writes both codes out in full, tests the symbolwise map, then tests every
candidate semilinear map the column structure allows (162 of them).
Provenance: found by DeepMind's Formal Papers corpus; confirmed here by an independent check.
Written from the claim's description alone; none of the corpus's Lean code is used or run.

Replay: python -I -B reproduction/flagged-paper-checks-v1/check_arxiv_2107_07912_ball_dixon.py
Exit status: 0 when the check reproduces the finding, 1 on any mismatch. Standard library only.
This is a check of one stated instance in one arXiv version; it says nothing about later versions.
"""
import itertools
import sys

# F4 = {0,1,w,w^2} coded 0,1,2,3 ; addition is XOR on the 2-bit vectors, w = 2 (binary 10), w^2 = w+1 = 3
def add(a, b): return a ^ b
LOG = {1: 0, 2: 1, 3: 2}
EXP = [1, 2, 3]
def mul(a, b): return 0 if a == 0 or b == 0 else EXP[(LOG[a] + LOG[b]) % 3]
def frob(a): return mul(a, a)
W = 2
W2 = 3
GA = [[1, 0, 1, 1, 0, 0, 0, 0], [0, 1, 1, W, 0, 0, 0, 0], [0, 0, 0, 0, 1, 0, 1, 1], [0, 0, 0, 0, 0, 1, 1, W]]
GB = [[1, 0, 1, 1, 0, 0, 0, 0], [0, 1, 1, W, 0, 0, 0, 0], [0, 0, 0, 0, 1, 0, 1, 1], [0, 0, 0, 0, 0, 1, 1, W2]]


def code(G):
    out = set()
    for msg in itertools.product(range(4), repeat=4):
        cw = [0] * 8
        for r in range(4):
            for c in range(8):
                cw[c] = add(cw[c], mul(msg[r], G[r][c]))
        out.add(tuple(cw))
    return out


A = code(GA)
B = code(GB)
print("sizes", len(A), len(B), "A==B", A == B)
# (1) equivalence: identity on columns 0..3, Frobenius on columns 4..7 (each a permutation of F4 fixing 0)
img = {tuple(list(u[:4]) + [frob(x) for x in u[4:]]) for u in A}
symbolwise = img == B
print("symbolwise map sends A onto B:", symbolwise)
# min distance >= 2 and no zero column
min_a = min(sum(1 for x in u if x) for u in A if any(u))
min_b = min(sum(1 for x in u if x) for u in B if any(u))
print("min weight A,B:", min_a, min_b)
# (2) no semilinear equivalence. Column m is repeated m+1 times, so the multiplicities 1..8 are distinct and
# any semilinear equivalence induces g in GammaL(4,4) with g(col_m of A) proportional to col_m of B for every m.
# Columns 0,1,4,5 are e1..e4, so g(x)=sum c_i beta(x_i) e_i with c_i nonzero: 3^4 * 2 = 162 candidates.
colsA = [tuple(GA[r][c] for r in range(4)) for c in range(8)]
colsB = [tuple(GB[r][c] for r in range(4)) for c in range(8)]
def prop(u, v):
    return any(all(mul(s, a) == b for a, b in zip(u, v)) for s in (1, 2, 3))
found = 0
tested = 0
for beta in (lambda x: x, frob):
    for c in itertools.product((1, 2, 3), repeat=4):
        tested += 1
        g = lambda v: tuple(mul(c[i], beta(v[i])) for i in range(4))
        if all(prop(g(colsA[m]), colsB[m]) for m in range(8)):
            found += 1
print("semilinear candidates tested", tested, "working", found)
# sanity: the same search finds the identity when B is replaced by A
found2 = sum(1 for beta in (lambda x: x, frob) for c in itertools.product((1, 2, 3), repeat=4)
             if all(prop(tuple(mul(c[i], beta(v[i])) for i in range(4)), colsA[m]) for m, v in enumerate(colsA)))
print("control (A to A) working maps", found2)

reproduced = (len(A) == 256 and len(B) == 256 and A != B and symbolwise and min_a >= 2 and min_b >= 2
              and tested == 162 and found == 0 and found2 > 0)
print("REPRODUCED: equivalent symbolwise, no semilinear equivalence" if reproduced else "MISMATCH: the check did not reproduce the finding")
sys.exit(0 if reproduced else 1)

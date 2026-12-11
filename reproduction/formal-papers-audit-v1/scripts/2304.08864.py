# check_2304_08864.py -- exact check of the counterexample to Theorem 13 of arXiv 2304.08864v1
# Chatterjee, Sen, Wang, "Online fair division with arbitrary entitlements".
#
# STATEMENT (Theorem 13, p.5): "The weighted balanced LIKE mechanism is envy-free ex-ante."
# DEFINITIONS USED (paper):
#  Sec.1.2 (p.2) / Sec.4 (p.3): n agents, each with a fixed weight w_i > 0 (entitlement); 0/1 utilities; m items arrive one by
#     one; each agent bids 1 (likes) or 0 for the item.
#  Weighted Balanced LIKE (p.2 and p.3): item F_i at step i goes to the agent with the least |A_{j,i-1}| / w_j
#     (A_{j,k} = set of items given to j up to round k); "if multiple items [agents] have an equal score, then it is distributed
#     uniformly at random between them".  As in Balanced LIKE (Sec.3.1, p.2) only agents who bid for the item are feasible
#     (game tree p.4: if nobody bids, nobody receives the item).
#  Ex-ante envy-freeness: not defined separately for the weighted setting except in the proof of Theorem 11 (p.5), where it is used as
#     E[u_i(A_j)]/w_j <= E[u_i(A_i)]/w_i  for all agents i,j      (READING W; E[u_i(A_j)] = sum_k P(F_k,j) u_i(F_k), Sec.2 p.2).
#  This is the only reading under which the paper's Theorem 11 (weighted LIKE) is true and proved, and it is the standard
#  weighted envy-freeness of [CISZ21] cited on p.1.  The unweighted reading E[u_i(A_j)] <= E[u_i(A_i)] (READING U) is also computed.
# COUNTEREXAMPLE (corpus): weights (60,40) (the weights of the paper's own Figure 2), one item both agents like: both agents
#     score 0 -> uniform tie -> each gets it with prob 1/2; agent 1 has E[u_1(A_2)]/w_2 = 1/80 > E[u_1(A_1)]/w_1 = 1/120.
# CHECKED: that instance exactly (Fractions), the two-item version, a sweep over all 0/1 bid profiles for n=2 with m=3 and m=4, and n=3 with m=3 (the one-item and two-item cases are run separately above),
#     and several weight vectors, under both readings.  CONTROL: equal weights -> the mechanism is ex-ante envy-free under both readings
#     (Aleksandrov et al. Thm 6 as quoted in the paper, p.3), which tests the implementation.
# NOT CHECKED: other tie-breaking conventions or "least among all agents, bidders or not" variants.
import builtins as _builtins
import re as _re
_UNLABELLED = ('===', '---', 'CONTROL:', 'CONTROL RESULT:', 'CONTROL FAILED:', 'VERDICT:', 'ARGUED:', 'COMPUTED:', 'NOT CHECKED:', 'FINGERPRINT FAILED:', 'READING:')
_HEADER = _re.compile(r'^(#|TEST:|(?!PASS|FAIL)[A-Z][A-Z0-9-]{2,}[ ,]+[A-Z][A-Z0-9-]{2,})')
def print(*args, sep=' ', end=chr(10), **kw):
    """Lines are labelled COMPUTED by default. Lines that state a reading or an argument carry ARGUED: or READING: explicitly; section headers (all-caps titles, # lines, === and --- rules) and lines with another label (CONTROL, VERDICT, NOT CHECKED) are left unlabelled."""
    text = sep.join(str(a) for a in args)
    lines = [('COMPUTED: ' + ln) if ln.strip() and not ln.strip().startswith(_UNLABELLED) and not _HEADER.match(ln.strip()) else ln for ln in text.split(chr(10))]
    _builtins.print(chr(10).join(lines), end=end, **kw)

from fractions import Fraction as F
from itertools import product

def alloc_probs(weights, bids):
    """bids[i][k] in {0,1}.  Returns P[k][j] = probability agent j receives item k (exact)."""
    n, m = len(weights), len(bids[0])
    dist = {tuple([0] * n): F(1)}
    P = [[F(0)] * n for _ in range(m)]
    for k in range(m):
        new = {}
        for counts, pr in dist.items():
            feas = [j for j in range(n) if bids[j][k] == 1]
            if not feas:
                new[counts] = new.get(counts, 0) + pr
                continue
            score = {j: F(counts[j]) / weights[j] for j in feas}
            lo = min(score.values())
            winners = [j for j in feas if score[j] == lo]
            for j in winners:
                c = list(counts); c[j] += 1; c = tuple(c)
                new[c] = new.get(c, 0) + pr / len(winners)
                P[k][j] += pr / len(winners)
        dist = new
    return P

def expected_u(weights, bids):
    n, m = len(weights), len(bids[0])
    P = alloc_probs(weights, bids)
    # E[u_i(A_j)] = sum_k P(F_k, j) u_i(F_k)
    return [[sum(P[k][j] * bids[i][k] for k in range(m)) for j in range(n)] for i in range(n)]

def envy(weights, bids):
    """returns (weighted-envy pairs, unweighted-envy pairs) as lists of (i,j,lhs,rhs)"""
    n = len(weights)
    E = expected_u(weights, bids)
    W, U = [], []
    for i in range(n):
        for j in range(n):
            if i == j: continue
            if E[i][j] / weights[j] > E[i][i] / weights[i]: W.append((i + 1, j + 1, E[i][j] / weights[j], E[i][i] / weights[i]))
            if E[i][j] > E[i][i]: U.append((i + 1, j + 1, E[i][j], E[i][i]))
    return W, U, E

ok = True
print("=== Paper's own weights (60,40), ONE item, both agents bid 1 ===")
w = [F(60), F(40)]
bids = [[1], [1]]
P = alloc_probs(w, bids)
print("COMPUTED: P(F1, agent1), P(F1, agent2) =", P[0][0], P[0][1])
W, U, E = envy(w, bids)
print("COMPUTED: E[u_i(A_j)] matrix:", [[str(x) for x in r] for r in E])
print("COMPUTED: agent 1: E[u_1(A_2)]/w_2 =", E[0][1] / w[1], "  E[u_1(A_1)]/w_1 =", E[0][0] / w[0])
print("COMPUTED: weighted envy (READING W) pairs:", [(i, j, str(a), str(b)) for i, j, a, b in W])
print("COMPUTED: unweighted envy (READING U) pairs:", U)
ce1 = (P[0][0] == F(1, 2) and P[0][1] == F(1, 2) and len(W) == 1 and W[0][:2] == (1, 2) and W[0][2] == F(1, 80) and W[0][3] == F(1, 120))
print("COMPUTED: one-item counterexample under READING W holds:", ce1, "; under READING U envy exists:", len(U) > 0)

print("\n=== (60,40), TWO items, both bid on both ===")
bids2 = [[1, 1], [1, 1]]
P2 = alloc_probs(w, bids2)
print("COMPUTED: P matrix (rows items):", [[str(x) for x in r] for r in P2])
W2, U2, E2 = envy(w, bids2)
print("COMPUTED: E[u_i(A_j)]:", [[str(x) for x in r] for r in E2])
print("COMPUTED: weighted envy pairs:", [(i, j, str(a), str(b)) for i, j, a, b in W2], " unweighted envy pairs:", U2)
ce2 = len(W2) == 1 and W2[0][:2] == (1, 2) and E2[0][0] == F(1) and E2[0][1] == F(1)

print("\n=== SWEEP over all 0/1 bid profiles ===")
def sweep(n, m, weight_sets):
    res = {}
    for ws in weight_sets:
        wv = [F(x) for x in ws]
        nW = nU = tot = 0
        first = None
        for flat in product((0, 1), repeat=n * m):
            bids = [list(flat[i * m:(i + 1) * m]) for i in range(n)]
            W_, U_, _ = envy(wv, bids)
            tot += 1
            nW += bool(W_); nU += bool(U_)
            if U_ and first is None: first = (bids, U_[0])
        res[tuple(ws)] = (tot, nW, nU, first)
    return res
sets2 = [(1, 1), (1, 2), (2, 3), (60, 40), (3, 1)]
sets3 = [(1, 1, 1), (1, 2, 3), (1, 1, 2)]
control_ok = True
for n, m, sets in ((2, 3, sets2), (2, 4, sets2), (3, 3, sets3)):
    r = sweep(n, m, sets)
    for ws, (tot, nW, nU, first) in r.items():
        print("n=%d m=%d weights=%s: %d profiles; weighted-envy (W) in %d; unweighted-envy (U) in %d%s" %
              (n, m, ws, tot, nW, nU, ("; first U example bids=%s pair=%s" % (first[0], tuple(str(x) for x in first[1]))) if first else ""))
        if len(set(ws)) == 1:
            if nW or nU: control_ok = False
print("COMPUTED: CONTROL (equal weights: no envy under either reading, as in Aleksandrov et al.):", control_ok)

# Ex-ante envy-freeness (READING W) needs every instance; the one-item instance is already a violation.
verdict = ce1 and ce2 and control_ok
print("ARGUED: the verdict is for READING W (weighted envy), the reading under which the paper states and proves Theorem 13 (header); it is a reading, not something this run decides")
print("\nREADING: under READING U the one-item instance is NOT a counterexample (1/2 <= 1/2); see the sweep line(s) above for READING U.")
print("VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE" if verdict else "VERDICT: DOES NOT HOLD")

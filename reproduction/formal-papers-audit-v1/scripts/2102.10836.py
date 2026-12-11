# OBJECT: J_i is feasibleNeighborSet (Papers/arxiv_2102_10836/NetworkStructure.lean) and the instance is counterexample_existence_from_union_and_nonempty_fin4 (same file): 4 UAVs, P_ij = 1, S_i = 1, Pmax = sigma^2 = tau = eta = w_b = t_tau = 1, gain h_ij = 1 inside the pairs {0,1}, {2,3} and 1/2 otherwise (UAV k of the Lean file is node k+1 here).
# WEAKEST STEP: the statement is tested on this one instance (4 UAVs, positive parameters, J_i computed below from the Lean definition's conditions by exact arithmetic); the claim about strongly connected subgraphs with largest distance I-1 is exhaustive here only for it.
import builtins as _builtins
import re as _re
_UNLABELLED = ('===', '---', 'CONTROL:', 'CONTROL RESULT:', 'CONTROL FAILED:', 'VERDICT:', 'ARGUED:', 'COMPUTED:', 'NOT CHECKED:', 'FINGERPRINT FAILED:', 'READING:')
_HEADER = _re.compile(r'^(#|TEST:|(?!PASS|FAIL)[A-Z][A-Z0-9-]{2,}[ ,]+[A-Z][A-Z0-9-]{2,})')
def print(*args, sep=' ', end=chr(10), **kw):
    """Lines are labelled COMPUTED by default. Lines that state a reading or an argument carry ARGUED: or READING: explicitly; section headers (all-caps titles, # lines, === and --- rules) and lines with another label (CONTROL, VERDICT, NOT CHECKED) are left unlabelled."""
    text = sep.join(str(a) for a in args)
    lines = [('COMPUTED: ' + ln) if ln.strip() and not ln.strip().startswith(_UNLABELLED) and not _HEADER.match(ln.strip()) else ln for ln in text.split(chr(10))]
    _builtins.print(chr(10).join(lines), end=end, **kw)

from collections import deque
from fractions import Fraction as F

NODES = [1, 2, 3, 4]


def analyse(J, say):
    """Enumerate every edge subset of the allowed directed edges; return (strongly connected subsets, subsets whose every node has largest distance 3)."""

    union = set()
    for i in NODES:
        union |= set(J[i])
    say("union of J_i:", sorted(union), " equals {1,2,3,4}:", union == {1, 2, 3, 4})
    say("each J_i nonempty:", all(len(J[i]) > 0 for i in NODES))

    allowed = [(i, j) for i in NODES for j in J[i]]
    say("allowed directed edges:", allowed)

    strong_count = 0
    eq3_count = 0
    for mask in range(1 << len(allowed)):
        E = [allowed[k] for k in range(len(allowed)) if (mask >> k) & 1]
        out = {i: [] for i in NODES}
        for (a, b) in E:
            out[a].append(b)
        ecc = {}
        for src in NODES:
            dist = {src: 0}
            q = deque([src])
            while q:
                u = q.popleft()
                for v in out[u]:
                    if v not in dist:
                        dist[v] = dist[u] + 1
                        q.append(v)
            if len(dist) < len(NODES):
                ecc[src] = None  # some node unreachable: infinite
            else:
                ecc[src] = max(dist[v] for v in NODES if v != src)
        strongly = all(ecc[i] is not None for i in NODES)
        eq3 = all(ecc[i] == 3 for i in NODES)
        strong_count += strongly
        eq3_count += eq3
        say("E =", E, " ecc =", {i: ("inf" if ecc[i] is None else ecc[i]) for i in NODES},
              " strongly connected:", strongly, " all ecc==3:", eq3)

    say("subsets strongly connected:", strong_count)
    say("subsets with largest distance == 3 for every node:", eq3_count)
    return strong_count, eq3_count


def feasible_set(i, P, h, S, Pmax, sigma2, tau, eta, wb, tTau):
    """J_i as in feasibleNeighborSet: j != i, sigma2 > 0, P_ij <= Pmax, tau <= P_ij h_ij / sigma2, rate > 0 and eta S_i / rate <= tTau, rate = wb log2(1 + P_ij h_ij / sigma2).
    The rate conditions are decided exactly: rate > 0 iff snr > 0; eta S_i / rate <= tTau iff log2(1 + snr) >= eta S_i / (tTau wb) = p/q iff (1 + snr)^q >= 2^p."""
    assert sigma2 > 0 and wb > 0 and tTau > 0
    out = []
    for j in NODES:
        if j == i:
            continue
        snr = P[i][j] * h[i][j] / sigma2
        e = eta * S[i] / (tTau * wb)
        rate_ok = snr > 0 and (1 + snr) ** e.denominator >= 2 ** e.numerator
        if P[i][j] <= Pmax and tau <= snr and rate_ok:
            out.append(j)
    return out
def derive_J(h):
    P = {i: {j: F(1) for j in NODES} for i in NODES}
    S = {i: F(1) for i in NODES}
    assert all(h[i][j] > 0 for i in NODES for j in NODES) and all(P[i][j] > 0 for i in NODES for j in NODES)
    return {i: feasible_set(i, P, h, S, F(1), F(1), F(1), F(1), F(1), F(1)) for i in NODES}
h_pairs = {i: {j: (F(1) if ((i - 1) // 2 == (j - 1) // 2 and i != j) else F(1, 2)) for j in NODES} for i in NODES}
J = derive_J(h_pairs)
print("J_i computed from the Lean instance's parameters (gain 1 inside the pairs, 1/2 otherwise; P = S = Pmax = sigma^2 = tau = eta = w_b = t_tau = 1):", J)
if J != {1: [2], 2: [1], 3: [4], 4: [3]}:
    print("FINGERPRINT FAILED: the computed J_i are", J, "(the Lean file states J_0 = {1}, J_1 = {0}, J_2 = {3}, J_3 = {2}, i.e. {1: [2], 2: [1], 3: [4], 4: [3]} here)")
    raise SystemExit(1)
strong_count, eq3_count = analyse(J, print)
holds = strong_count == 0 and eq3_count == 0
# CONTROL: the same enumeration on J = a directed 4-cycle (union of the J_i is {1,2,3,4}); there the full cycle is strongly connected with largest distance 3 for every node.
h_cycle = {i: {j: (F(1) if j == i % 4 + 1 else F(1, 2)) for j in NODES} for i in NODES}
J_cycle = derive_J(h_cycle)   # the same derivation with gain 1 along the directed 4-cycle i -> i+1 and 1/2 elsewhere
c_strong, c_eq3 = analyse(J_cycle, lambda *x, **k: None)
print("CONTROL: same derivation of J_i and same enumeration with gain 1 along the directed 4-cycle (J_i computed: %s), where a strongly connected subgraph with largest distance 3 exists" % J_cycle)
if not (c_strong >= 1 and c_eq3 >= 1):
    print("CONTROL FAILED: the enumeration found", c_strong, "strongly connected subsets and", c_eq3, "with largest distance 3 for every node (needed: at least 1 of each)")
    raise SystemExit(1)
print("CONTROL RESULT: statement holds on the control (subsets strongly connected: %d, subsets with largest distance == 3 for every node: %d)" % (c_strong, c_eq3))
print("VERDICT: COUNTEREXAMPLE HOLDS" if holds else "VERDICT: DOES NOT HOLD")

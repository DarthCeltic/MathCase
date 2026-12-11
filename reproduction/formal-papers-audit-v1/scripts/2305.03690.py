# check_2305_03690.py -- exact check of the counterexample to Theorem 1.2(i) of arXiv 2305.03690v1
# B. Pittel, "Counting subtrees of the branching process tree by the number of leaves".
#
# STATEMENT (Theorem 1.2 (i), p.2): for a critical offspring law {p_j} (p0>0, sum j p_j = 1, finite variance, p1<1),
#     for each fixed t >= 1:  lim_{l->inf} P(script-L = t | L = l) = (1 - p1) P(L = t).
#   (ii) says P(script-L > l^{1/2}/log^2 l | L = l) = p1 + O(l^{-1/4} log l).   [(ii) is NOT checked here, see end]
# DEFINITIONS (paper p.1):  Galton-Watson tree T with P(T=T) = prod_v p_{d(v,T)};  L = number of leaves (out-degree 0);
#   X(t) = number of (full) subtrees of T with t leaves, "sum_t X(t) = V(T) = |V(T)|": one subtree per vertex v, namely v with all its
#   descendants; V = number of vertices; script-L = number of leaves of the subtree chosen uniformly among the V subtrees, so
#   P(script-L = t | T) = X(t)/V and P(script-L=t | L) = E[X(t)/V | L].
#   Lemma 2.1 (p.4): E[X(t) | L=l] = (1-p1)/p0 * (l-t+1) P(L=l-t+1) P(L=t) / P(L=l), resting on f(t,t) = P(L=t)  (p.3).
# COUNTEREXAMPLE LAW (corpus): p = (1/4, 1/2, 1/4): critical (mean 1), variance 1/2 (finite), p0 = 1/4 > 0, p1 = 1/2 < 1.
# METHOD (independent of the paper's generating functions): exact dynamic programme over ALL trees by vertex count n and leaf
#   count l, carrying mass M(n,l) = sum P(T) and Xmass(n,l) = sum P(T) X_T(t), with X_T(t) = [L_T = t] + sum over children.
#   Because E[X/V ; L=l, V=n] = Xmass/n is LINEAR in X, no joint distribution is needed.  Trees with V>N are cut off; since 0 <= X/V <= 1
#   the cut-off part contributes between 0 and (P(L=l) - included mass), so the output is a rigorous bracket [lo, hi].
#   P is represented as integer weights w(T) = 2^{#single-child vertices} over 4^{V} (p*4 = 1,2,1) -- exact.
# ARGUED IN THIS COMMENT (it decides nothing: the verdict rests on the exact brute-force comparisons for l <= 8 below; this argument explains why the pattern continues for larger l): for p=(1/4,1/2,1/4) each tree with l leaves is
#   a binary tree R with 2l-1 vertices (uniform among plane binary trees with l leaves) with a geometric chain of extra single-child
#   vertices above each vertex of R, chains i.i.d.; the counts Y_v = 1 + chain_v are i.i.d., V = sum_v Y_v, and a chosen vertex lies on the chain of
#   v with probability Y_v/V, so by exchangeability E[Y_v/V] = 1/(2l-1): P(script-L=t | L=l) = E[#{v in R with t leaves below}]/(2l-1) =
#   exactly the BINARY-case value (paper's Theorem 1.1(i)).  In particular t=1: P(script-L=1|L=l) = l/(2l-1) > 1/2 for every l.
#   Since (1-p1) P(L=1) = (1/2)(1/2) = 1/4, the limit claimed in Theorem 1.2(i) is false for t=1 (the true limit is 1/2 = P(L=1)).
# WEAKEST STEP: the claim about l -> infinity rests on the derivation of the closed form for the binary-law value (the exchangeability argument in the comment above); the exact brute force checks that closed form only for l <= 8 (vertex cut-off 130). The verdict is decided by the l <= 8 comparisons alone.
import builtins as _builtins
import re as _re
_UNLABELLED = ('===', '---', 'CONTROL:', 'CONTROL RESULT:', 'CONTROL FAILED:', 'VERDICT:', 'ARGUED:', 'COMPUTED:', 'NOT CHECKED:', 'FINGERPRINT FAILED:', 'READING:')
_HEADER = _re.compile(r'^(#|TEST:|(?!PASS|FAIL)[A-Z][A-Z0-9-]{2,}[ ,]+[A-Z][A-Z0-9-]{2,})')
def print(*args, sep=' ', end=chr(10), **kw):
    """Lines are labelled COMPUTED by default. Lines that state a reading or an argument carry ARGUED: or READING: explicitly; section headers (all-caps titles, # lines, === and --- rules) and lines with another label (CONTROL, VERDICT, NOT CHECKED) are left unlabelled."""
    text = sep.join(str(a) for a in args)
    lines = [('COMPUTED: ' + ln) if ln.strip() and not ln.strip().startswith(_UNLABELLED) and not _HEADER.match(ln.strip()) else ln for ln in text.split(chr(10))]
    _builtins.print(chr(10).join(lines), end=end, **kw)

from fractions import Fraction as Fr
from math import comb

def dp(wts, base, t, N, lmax):
    """wts=(w0,w1,w2) integer weights per vertex type (probability p_j = w_j/base).  Returns M[n][l], XM[n][l] (integers, P = value/base^n)."""
    w0, w1, w2 = wts
    M = [[0] * (lmax + 1) for _ in range(N + 1)]
    XM = [[0] * (lmax + 1) for _ in range(N + 1)]
    M[1][1] = w0
    XM[1][1] = w0 * (1 if t == 1 else 0)
    for n in range(2, N + 1):
        for l in range(1, lmax + 1):
            # one child
            if w1:
                m = M[n - 1][l]
                M[n][l] += w1 * m
                XM[n][l] += w1 * (XM[n - 1][l] + (m if l == t else 0))
            # two children (ordered), n = 1 + n1 + n2, l = l1 + l2
            if w2 and l >= 2:
                for l1 in range(1, l):
                    l2 = l - l1
                    for n1 in range(1, n - 1):
                        n2 = n - 1 - n1
                        m1, m2 = M[n1][l1], M[n2][l2]
                        if m1 == 0 or m2 == 0: continue
                        M[n][l] += w2 * m1 * m2
                        XM[n][l] += w2 * (XM[n1][l1] * m2 + m1 * XM[n2][l2] + (m1 * m2 if l == t else 0))
    return M, XM

def pL(m):  # P(L=m) for the binary law and for p=(1/4,1/2,1/4) (same L law): f = 1 - sqrt(1-x)
    return Fr(comb(2 * m - 2, m - 1), m * 2 ** (2 * m - 1))

def binary_value(l, t):
    # exact: P(script-L=t|L=l) = E[X(t)|L=l]/(2l-1), E[X(t)|L=l] = C(2k,k)/4^k * P(L=t)/P(L=l), k=l-t   (Lemma 2.1 with p1=0, p0=1/2)
    k = l - t
    return Fr(comb(2 * k, k), 4 ** k) * pL(t) / pL(l) / (2 * l - 1)

ok = True
def check(name, cond):
    global ok
    print("COMPUTED: " + ("PASS " if cond else "FAIL ") + name)
    ok = ok and cond

def argued(text, sanity):
    """A line that is argued in words, not decided by this run: it never feeds the verdict.  `sanity` is a computed cross-check of the stated pattern on the range shown; if it fails the verdict is withdrawn."""
    global ok
    print("ARGUED: " + text + ("" if sanity else "   [the cross-check on the range shown FAILED]"))
    ok = ok and sanity

p0, p1, p2 = Fr(1, 4), Fr(1, 2), Fr(1, 4)
print("law p=(1/4,1/2,1/4): mean =", p1 + 2 * p2, " variance =", p1 + 4 * p2 - 1, " p0 =", p0, " p1 =", p1)
check("critical, p0>0, finite variance, p1<1", p1 + 2 * p2 == 1 and p0 > 0 and p1 < 1)
check("f=1-sqrt(1-x) solves (1.1): f = p0 x + p1 f + p2 f^2 (series check to x^30)",
      all(pL(m) == (p0 * (1 if m == 1 else 0)) + p1 * pL(m) + p2 * sum(pL(a) * pL(m - a) for a in range(1, m)) for m in range(1, 31)))

N, LMAX = 130, 8
print("\n--- Lemma 2.1 / base case f(t,t) = P(L=t):  E[X(t) 1(L=l)] for (l,t)=(1,1) ---")
M, XM = dp((1, 2, 1), 4, 1, N, LMAX)
partial = sum(Fr(XM[n][1], 4 ** n) for n in range(1, N + 1))
mass = sum(Fr(M[n][1], 4 ** n) for n in range(1, N + 1))
print("P(L=1) exact =", pL(1), " mass of trees with <=%d vertices =" % N, float(mass))
print("E[X(1) 1(L=1)] partial sum over V<=%d =" % N, float(partial), " (closed form p0/(1-p1)^2 = %s)" % (p0 / (1 - p1) ** 2))
print("paper's f(1,1) = P(L=1) =", pL(1))
check("true E[X(1)1(L=1)] >= partial sum > paper's value P(L=1)=1/2   (one-leaf trees are paths of k+1 vertices, X(1)=k+1)", partial > pL(1))
paper_21 = (1 - p1) / p0 * 1 * pL(1) * pL(1) / pL(1)      # Lemma 2.1 at l=t=1: E[X(1)|L=1]
print("COMPUTED: Lemma 2.1 gives E[X(1)|L=1] =", paper_21, "; true E[X(1)|L=1] = 1/(1-p1) =", 1 / (1 - p1))
print("ARGUED: V given L=1 is geometric, which is why the closed form 1/(1-p1) holds")
check("Lemma 2.1 wrong at l=t=1", partial / pL(1) > paper_21 + Fr(9, 10))

print("\n--- brute-force bracket of P(script-L=t | L=l) for p=(1/4,1/2,1/4), l<=%d, all t; V<=%d ---" % (LMAX, N))
worst_gap = Fr(0)
allin = True
Mbin_cache = {}
rows = []
for t in range(1, LMAX + 1):
    M, XM = dp((1, 2, 1), 4, t, N, LMAX)
    for l in range(t, LMAX + 1):
        Pl = pL(l)
        inc = sum(Fr(M[n][l], 4 ** n) for n in range(1, N + 1))
        lo = sum(Fr(XM[n][l], n * 4 ** n) for n in range(1, N + 1)) / Pl
        hi = lo + (Pl - inc) / Pl
        bv = binary_value(l, t)
        paper_lim = (1 - p1) * pL(t)
        inside = lo <= bv <= hi
        allin = allin and inside
        worst_gap = max(worst_gap, hi - lo)
        rows.append((l, t, lo, hi, bv, inside))
for (l, t, lo, hi, bv, inside) in rows:
    if t <= 2 or l == t:
        print("l=%d t=%d  bracket [%.12f, %.12f]  binary-law exact value %.12f  in bracket: %s   P(L=t)=%.6f  (1-p1)P(L=t)=%.6f"
              % (l, t, float(lo), float(hi), float(bv), inside, float(pL(t)), float((1 - p1) * pL(t))))
print("largest bracket width:", float(worst_gap))
check("binary-law exact value lies in the brute-force bracket for every (l,t), l<=%d (2nd way of computing the same quantity)" % LMAX, allin)
check("brackets are tight (width < 1e-9)", worst_gap < Fr(1, 10 ** 9))

print("\n--- CONTROL: binary law (1/2,0,1/2): exact DP vs paper's Theorem 1.1(i) machinery, l<=%d ---" % LMAX)
okb = True
for t in range(1, LMAX + 1):
    M, XM = dp((1, 0, 1), 2, t, 2 * LMAX, LMAX)
    for l in range(t, LMAX + 1):
        n = 2 * l - 1
        val = Fr(XM[n][l], n * 2 ** n) / Fr(M[n][l], 2 ** n)      # all trees have V=2l-1 vertices
        okb = okb and (val == binary_value(l, t)) and Fr(M[n][l], 2 ** n) == pL(l)
check("binary case: DP = formula from Lemma 2.1 (p1=0) and P(L=l) matches, all l,t<=%d" % LMAX, okb)
check("binary case: sum_t P(script-L=t|L=l) = 1 for l<=%d" % LMAX, all(sum(binary_value(l, t) for t in range(1, l + 1)) == 1 for l in range(1, LMAX + 1)))

print("\n--- the claim of Theorem 1.2(i) against the exact values (law p=(1/4,1/2,1/4)) ---")
print("t=1: exact P(script-L=1|L=l) = l/(2l-1); claimed limit (1-p1)P(L=1) = 1/4")
okf = all(binary_value(l, 1) == Fr(l, 2 * l - 1) for l in range(1, 400))
argued("P(script-L=1|L=l) = l/(2l-1) for every l, from the exchangeability argument in the header (binary-case formula); equal to the general formula at every l < 400 on this run", okf)
for l in (1, 2, 8, 100, 1000, 10 ** 6):
    print("  l=%-8d l/(2l-1) = %.9f" % (l, l / (2 * l - 1)))
argued("l/(2l-1) > 1/2 > 1/4 for every l (since 2l > 2l-1), so the limit, if it exists, is >= 1/2 and cannot be 1/4; checked here for l < 400 only", all(Fr(l, 2 * l - 1) > Fr(1, 2) for l in range(1, 400)))
# first three t: ratio exact / P(L=t) at large l tends to 1 (Theorem 1.1 binary), not to 1-p1
for t in (1, 2, 3):
    l = 3000
    print("  t=%d l=%d: exact/P(L=t) = %.6f   (claimed limit ratio 1-p1 = 0.5)" % (t, l, float(binary_value(l, t) / pL(t))))
argued("the closed-form value at l=3000, t=1,2,3 is within 1% of P(L=t), not (1-p1)P(L=t) (the closed form is the binary-law value; the brute force reaches only l <= 8)",
       all(abs(binary_value(3000, t) / pL(t) - 1) < Fr(1, 100) for t in (1, 2, 3)))
bracket_t1 = [r for r in rows if r[1] == 1 and r[0] == LMAX][0]
check("brute-force bracket at l=%d, t=1 is above 1/2 (so far from the claimed limit 1/4)" % LMAX, bracket_t1[2] > Fr(1, 2))
print("\nNOT CHECKED: part (ii) (needs l astronomically large: threshold l^{1/2}/log^2 l is < 2 for all l < 5*10^4, so (ii) is untestable at feasible l) and other laws p.")


def claim_1_2_i_matches(p1_law, l=3000, ts=(1, 2, 3), tol=Fr(1, 100)):
    """Theorem 1.2(i) read at finite l: P(script-L=t | L=l) is within tol (relative) of the claimed limit (1 - p1) P(L=t) for each t in ts.  The exact value is binary_value for every critical law with p0 > 0 here (see the comment above)."""
    return all(abs(binary_value(l, t) / ((1 - p1_law) * pL(t)) - 1) < tol for t in ts)


main_matches = claim_1_2_i_matches(p1)
control_matches = claim_1_2_i_matches(Fr(0))
print("CONTROL: Theorem 1.2(i) itself on the binary law (p0, p1, p2) = (1/2, 0, 1/2), where p1 = 0 and the claimed limit (1-p1)P(L=t) = P(L=t) is the true Theorem 1.1(i), tested at l = 3000, t = 1, 2, 3 by the same function")
if not (control_matches and okb):
    print("CONTROL FAILED: claim_1_2_i_matches on the p1 = 0 law gave", control_matches, "(ratios at l = 3000, t = 1, 2, 3:", [float(binary_value(3000, t) / pL(t)) for t in (1, 2, 3)], ") and the DP-versus-formula check gave", okb, "(needed: both true)")
    raise SystemExit(1)
print("CONTROL RESULT: statement holds on the control (p1 = 0: exact value / claimed limit =", [float(binary_value(3000, t) / pL(t)) for t in (1, 2, 3)], "at t = 1, 2, 3, l = 3000; on the law with p1 = 1/2 the same function says the claim matches:", main_matches, ")")
print("VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE" if ok else "VERDICT: DOES NOT HOLD")

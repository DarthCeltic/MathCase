# check_2208_03398.py -- exact check of the counterexample to Theorem 1 (Eq. 9) of arXiv 2208.03398v1
# Shih-Yu Chang, "Geometric Approach For Majorizing Measures".
#
# STATEMENT (Theorem 1, p.3): Given two compact objects with non-empty interior in R^n, A and B, two volume-preserving linear maps
#   rho, varrho, any real numbers s,t>0 and any natural number m:
#       [Vol_n(s rho(A) (+) t varrho(B))]^{1/m} <= C1 ( s [beta_{rho(A)} Vol_n(rho(A))]^{1/m} + t [beta_{varrho(B)} Vol_n(varrho(B))]^{1/m} ).
#   (printed "where C2 is a constant", evidently C1 of Eq. (7): "There is a constant C1, independent of n" (p.3).)
# DEFINITIONS (paper, p.2-3):  (+) = Minkowski sum;  s rho(A) = {s x : x in rho(A)};  volume-preserving linear map: |det| = 1;
#   S_D = circumscribed ball of the compact D, beta_D = Vol(S_D)/Vol(D) (Eq. 8), so beta_D Vol(D) = Vol(S_D);  "All objects are assumed to be compact with
#   non-empty interior" (Sec. 2 opening).  In Eq. (7) the maps rho, varrho are existentially quantified; Theorem 1 as printed does not say.  Both readings are
#   covered: the script tries several (rho, varrho) and the failure comes from homogeneity in (s,t), so it occurs for EVERY pair of volume-preserving maps.
# COUNTEREXAMPLE (corpus, made concrete): n = 2, m = 1, A = B = [-1,1]^2 (compact, non-empty interior, even convex and centrally symmetric), s = t = lambda.
#   LHS = Vol(lambda rho(A) (+) lambda varrho(B)) = lambda^2 * Vol(rho(A) (+) varrho(B)) (degree n = 2),  RHS = C1 * lambda * (const) (degree 1).
#   Hence for every fixed finite C1 the inequality fails once lambda > C1 * const / Vol(rho(A)(+)varrho(B)).
# EXACT METHOD: the Minkowski sum of two convex polygons is the convex hull of all pairwise vertex sums; its area is computed exactly (Fractions, shoelace).
#   The circumscribed ball of a centrally symmetric polygon is centred at the centre (for any centre c, max(|v-c|,|-v-c|) >= |v|), radius^2 = max |vertex|^2 (rational);
#   Vol(S_D) = pi r^2 is irrational: ONLY exact rational BOUNDS 3 < pi < 22/7 are used (3 < 3.14159... < 22/7 = 3.142857...), in the direction that makes each
#   conclusion rigorous (upper bound pi<22/7 to show the inequality FAILS, lower bound pi>3 to show the control HOLDS).
# CONTROLS: the same computation with m = n = 2 (the case of the genuine reverse Brunn-Minkowski, homogeneous of degree 1 on both sides) satisfies the inequality
#   with C1 = 1 for all tested (rho,varrho,s,t); the exact area formula 4(s+t)^2 for rho=varrho=id is reproduced by the hull computation.
# NOT CHECKED: other A, B; n > 2; whether the paper's Lemma 2/3 survive with s+t = 1, m = 1 (not needed for this statement).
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
from math import isqrt

def hull(points):
    pts = sorted(set(points))
    def cross(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo = []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    up = []
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]
def area(poly):
    return abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))) / 2
def apply(M, pts): return [(M[0][0] * x + M[0][1] * y, M[1][0] * x + M[1][1] * y) for x, y in pts]
def det(M): return M[0][0] * M[1][1] - M[0][1] * M[1][0]
def msum(P, Q): return hull([(p[0] + q[0], p[1] + q[1]) for p in P for q in Q])
def r2(P): return max(x * x + y * y for x, y in P)    # radius^2 of the circumscribed disc of a centrally symmetric polygon centred at 0

ok = True
def check(name, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + name)
    ok = ok and cond

SQ = [(F(-1), F(-1)), (F(1), F(-1)), (F(1), F(1)), (F(-1), F(1))]
maps = {
    "rho=id, varrho=id": ([[F(1), F(0)], [F(0), F(1)]], [[F(1), F(0)], [F(0), F(1)]]),
    "rho=diag(2,1/2), varrho=id": ([[F(2), F(0)], [F(0), F(1, 2)]], [[F(1), F(0)], [F(0), F(1)]]),
    "rho=diag(3,1/3), varrho=shear[[1,1],[0,1]]": ([[F(3), F(0)], [F(0), F(1, 3)]], [[F(1), F(1)], [F(0), F(1)]]),
    "rho=rot(3/5,4/5), varrho=diag(1/2,2)": ([[F(3, 5), F(-4, 5)], [F(4, 5), F(3, 5)]], [[F(1, 2), F(0)], [F(0), F(2)]]),
}
for name, (R, Q) in maps.items():
    assert abs(det(R)) == 1 and abs(det(Q)) == 1
PI_LO, PI_HI = F(3), F(22, 7)

def data(R, Q, s, t):
    PA, PB = apply(R, SQ), apply(Q, SQ)
    lhs = area(msum([(s * x, s * y) for x, y in PA], [(t * x, t * y) for x, y in PB]))
    vlo = (min(r2(PA), r2(PB)) * PI_LO)     # lower bound of min(Vol S)
    vhi = (max(r2(PA), r2(PB)) * PI_HI)     # upper bound of max(Vol S)
    return lhs, vlo, vhi

print("=== exact area, homogeneity and the case rho=varrho=id ===")
R0, Q0 = maps["rho=id, varrho=id"]
for s, t in ((F(1), F(1)), (F(2), F(3)), (F(1, 2), F(7, 3))):
    lhs, _, _ = data(R0, Q0, s, t)
    print("  s=%s t=%s: hull area of s[-1,1]^2 (+) t[-1,1]^2 = %s ; 4(s+t)^2 = %s" % (s, t, lhs, 4 * (s + t) ** 2))
    check("   hull computation reproduces 4(s+t)^2", lhs == 4 * (s + t) ** 2)

print("\n=== m = 1, n = 2: for every fixed C1 the inequality FAILS once lambda is large (s=t=lambda) ===")
all_fail = True
for name, (R, Q) in maps.items():
    base, vlo, vhi = data(R, Q, F(1), F(1))
    print("-- %s: Vol(rho(A)(+)varrho(B)) = %s, r^2 values: rho %s varrho %s, Vol(S) <= %s" % (name, base, r2(apply(R, SQ)), r2(apply(Q, SQ)), float(vhi)))
    # homogeneity of degree 2
    homog = all(data(R, Q, F(l), F(l))[0] == l * l * base for l in (2, 5, 17))
    check("   Vol(lambda rho(A)(+)lambda varrho(B)) = lambda^2 Vol(...) (lambda=2,5,17)", homog)
    for C1 in (F(1), F(10), F(10) ** 3, F(10) ** 6, F(10) ** 12, F(10) ** 30):
        # RHS <= C1 (s+t) * max Vol(S) = 2 C1 lambda vhi ; violation if lambda^2 base > 2 C1 lambda vhi, i.e. lambda > 2 C1 vhi / base
        lam = 2 * C1 * vhi / base + 1
        lhs, _, vh = data(R, Q, lam, lam)
        rhs_upper = C1 * (lam + lam) * vh        # m=1: [V]^{1/1}
        fails = lhs > rhs_upper
        all_fail = all_fail and fails
        if C1 in (F(1), F(10) ** 3, F(10) ** 30):
            print("   C1=%s: lambda=%s ; LHS=%.6e > RHS upper bound=%.6e : %s" % (C1 if C1 < 10 ** 6 else "%.0e" % float(C1), float(lam) if lam < 10 ** 9 else "%.3e" % float(lam), float(lhs), float(rhs_upper), fails))
check("for every tested (rho,varrho) and C1 in {1,10,1e3,1e6,1e12,1e30} the inequality (m=1, n=2) fails at an explicit lambda", all_fail)

print("\n=== m = 3 > n = 2: fails for small lambda (s=t=lambda), for every fixed C1 ===")
all_fail3 = True
for name, (R, Q) in maps.items():
    base, vlo, vhi = data(R, Q, F(1), F(1))
    for C1 in (F(1), F(10) ** 3, F(10) ** 6):
        # LHS^(1/3) <= C1 * RHSinner  <=>  LHS <= C1^3 (lam a + lam b)^3 <= C1^3 (2 lam)^3 max V ; violated if lam^2 base > 8 C1^3 lam^3 vhi
        lam = base / (16 * C1 ** 3 * vhi)         # then 8 C1^3 lam vhi = base/2 < base
        lhs, _, vh = data(R, Q, lam, lam)
        rhs_cubed_upper = C1 ** 3 * 8 * lam ** 3 * vh
        all_fail3 = all_fail3 and lhs > rhs_cubed_upper
check("m=3: inequality fails at explicit small lambda for every tested (rho,varrho), C1", all_fail3)

print("\n=== CONTROL: m = n = 2 (the genuine reverse Brunn-Minkowski degree) holds with C1 = 1 for the same data ===")
ctrl = True
for name, (R, Q) in maps.items():
    for (s, t) in ((F(1), F(1)), (F(1, 1000), F(1, 1000)), (F(1000), F(1000)), (F(1), F(50)), (F(37, 10), F(1, 9))):
        lhs, vlo, vhi = data(R, Q, s, t)
        # need LHS^{1/2} <= C1 (s sqrt(V1) + t sqrt(V2));  RHS^2 >= (s+t)^2 min V   (rigorous lower bound; C1 = 1)
        rhs_sq_lower = (s + t) ** 2 * vlo
        ctrl = ctrl and lhs <= rhs_sq_lower
check("m=2: LHS <= (s sqrt V1 + t sqrt V2)^2 with C1=1, all 4 map pairs x 5 (s,t) choices", ctrl)
base, vlo, vhi = data(R0, Q0, F(1), F(1))
print("  e.g. id,id, s=t=1: LHS = %s, RHS^2 >= %s (C1=1)" % (base, 4 * vlo))

print("ARGUED: LHS scales like lambda^n = lambda^2 and RHS like lambda^1 (m=1), so no constant C1 works for any volume-preserving pair (homogeneity; computed above only at the sampled C1 and lambda values); only m = n is scale-consistent, so the statement for any natural number m (Eq. 7, Thm 1) is false")
print("VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE" if ok else "VERDICT: DOES NOT HOLD")

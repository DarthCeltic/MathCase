# check_2403_10247.py -- exact check of the counterexample to Theorem 3.7 of arXiv 2403.10247v1
# Fongi & Gonzalez, "Proper splittings of Hilbert space operators".
#
# STATEMENT (Theorem 3.7, p.7): Consider T in L(H) with closed range and T = U - V a proper splitting of T.
#   If U^+ V in L^+ cap K then the proper splitting of T converges. Moreover rho(U^+ V) = rho(T^+ V)/(1+rho(T^+ V)) < 1.
# DEFINITIONS (paper):
#  Sec.2 (p.3): H complex Hilbert space, L(H) bounded operators, K compact operators, L^+ positive operators
#      (<Tx,x> >= 0), rho = spectral radius; T^+ Moore-Penrose inverse (T X T = T, X T X = X, T X = P_T, X T = P_{T*}).
#  Def 3.1 (p.6): T with closed range; proper splitting T = U - V, U,V in L(H), R(U)=R(T) and N(U)=N(T).
#  Iterative process (2) (p.6): X_{i+1} = Y_M X_i + Z_M with Y_M the reduced solution for M of U Y = V
#      (M closed, M (+) N(T) = H, R(Y_M) in M).  Theorem 3.2 / Cor 3.3 (p.6): converges for all X_0 iff rho(Y_M)<1,
#      resp. iff rho(U^+ V)<1.  For M = N(T)^perp, Y_M = U^+ V (verified below directly).
# COUNTEREXAMPLE (corpus): H = C^1, T = I, U = -I, V = -2I.  Also checked, embedded in H = C^2 with a rational rotation
#   Q (so non-trivial kernel, non-diagonal matrices): T = Q diag(1,0) Q^T, U = Q diag(-1,0) Q^T.
# CHECKED: proper-splitting conditions by ranks; U^+ V symmetric positive semidefinite (hence in L^+; finite dimension so
#   in K); the actual iteration with M = N(T)^perp diverges (exact rational iteration); rho(U^+V) >= 1; the printed
#   formula fails; also the proof's step "U^+V in L^+ iff T^+V in L^+" fails.  CONTROLS: a splitting with U^+V in L^+ where
#   everything the theorem says does hold (so a bug would show), and Penrose equations for every pseudoinverse computed.
# NOT CHECKED: infinite-dimensional H (the paper's setting includes finite dimension, H=C^n is a complex Hilbert space).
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

def mm(A, B): return [[sum(A[i][k] * B[k][j] for k in range(len(B))) for j in range(len(B[0]))] for i in range(len(A))]
def tr_(A): return [list(r) for r in zip(*A)]
def sub(A, B): return [[a - b for a, b in zip(r, s)] for r, s in zip(A, B)]
def add_(A, B): return [[a + b for a, b in zip(r, s)] for r, s in zip(A, B)]
def eye(n): return [[F(int(i == j)) for j in range(n)] for i in range(n)]
def zeros(m, n): return [[F(0)] * n for _ in range(m)]
def sc(c, A): return [[c * a for a in r] for r in A]
def rank(A):
    M = [list(map(F, r)) for r in A]
    rk = 0
    rows, cols = len(M), len(M[0]) if M else 0
    for c in range(cols):
        p = next((i for i in range(rk, rows) if M[i][c] != 0), None)
        if p is None: continue
        M[rk], M[p] = M[p], M[rk]
        for i in range(rows):
            if i != rk and M[i][c] != 0:
                f = M[i][c] / M[rk][c]
                M[i] = [a - f * b for a, b in zip(M[i], M[rk])]
        rk += 1
    return rk
def inv(A):
    n = len(A)
    M = [list(map(F, A[i])) + eye(n)[i] for i in range(n)]
    for c in range(n):
        p = next(i for i in range(c, n) if M[i][c] != 0)
        M[c], M[p] = M[p], M[c]
        pv = M[c][c]
        M[c] = [x / pv for x in M[c]]
        for i in range(n):
            if i != c and M[i][c] != 0:
                f = M[i][c]
                M[i] = [a - f * b for a, b in zip(M[i], M[c])]
    return [r[n:] for r in M]
def colspace_basis(A):
    # greedy independent columns
    cols = [[A[i][j] for i in range(len(A))] for j in range(len(A[0]))]
    chosen = []
    for c in cols:
        if rank(tr_(chosen + [c])) > len(chosen):
            chosen.append(c)
    return tr_(chosen) if chosen else None
def pinv(A):
    # Moore-Penrose via full-rank factorization A = F G
    m, n = len(A), len(A[0])
    Fm = colspace_basis(A)
    if Fm is None: return zeros(n, m)
    # solve G: F G = A  using left inverse of F
    FtF_inv = inv(mm(tr_(Fm), Fm))
    G = mm(mm(FtF_inv, tr_(Fm)), A)
    GGt_inv = inv(mm(G, tr_(G)))
    return mm(mm(tr_(G), GGt_inv), mm(FtF_inv, tr_(Fm)))
def penrose_ok(A, X):
    AX, XA = mm(A, X), mm(X, A)
    return (mm(AX, A) == A and mm(XA, X) == X and AX == tr_(AX) and XA == tr_(XA))
def eig_sym2(A):
    # real symmetric 2x2: exact rational eigenvalues if discriminant is a rational square
    t = A[0][0] + A[1][1]; d = A[0][0] * A[1][1] - A[0][1] * A[1][0]
    disc = t * t - 4 * d
    n, dd = disc.numerator, disc.denominator
    sn, sd = isqrt(n), isqrt(dd)
    assert sn * sn == n and sd * sd == dd, "irrational eigenvalue (not needed here)"
    s = F(sn, sd)
    return sorted([(t - s) / 2, (t + s) / 2])
def eigenvalues(A):
    if len(A) == 1: return [A[0][0]]
    return eig_sym2(A)
def is_sym(A): return A == tr_(A)
def psd(A):
    assert is_sym(A)
    return all(e >= 0 for e in eigenvalues(A))
def show(name, A): print("  %s = %s" % (name, [[str(x) for x in r] for r in A]))

def analyse(label, T, U, expect_converge):
    print("\n=== %s ===" % label)
    n = len(T)
    V = sub(U, T)
    show("T", T); show("U", U); show("V=U-T", V)
    ok = {}
    print("ARGUED: T has closed range, since every operator on a finite-dimensional space has closed range")
    ok["R(U)=R(T)"] = rank(U) == rank(T) == rank([ra + rb for ra, rb in zip(U, T)])
    ok["N(U)=N(T)"] = rank(U) == rank(T) == rank(U + T)        # stacked rows: same row space <=> same null space
    Up, Tp = pinv(U), pinv(T)
    ok["Penrose eqs for U^+"] = penrose_ok(U, Up)
    ok["Penrose eqs for T^+"] = penrose_ok(T, Tp)
    UpV, TpV = mm(Up, V), mm(Tp, V)
    show("U^+", Up); show("T^+", Tp); show("U^+V", UpV); show("T^+V", TpV)
    ok["U^+V symmetric"] = is_sym(UpV)
    ok["U^+V in L^+ (PSD)"] = ok["U^+V symmetric"] and psd(UpV)
    print("ARGUED: U^+V is compact, since every operator on a finite-dimensional space is compact")
    # Y_M for M = N(T)^perp: U Y = V and R(Y) in N(T)^perp  (Y = U^+V)
    PN = sub(eye(n), mm(Tp, T))                      # projection onto N(T)
    ok["Y=U^+V solves U Y = V"] = mm(U, UpV) == V
    ok["R(Y) in N(T)^perp"] = mm(PN, UpV) == zeros(n, n)
    for k, v in ok.items(): print("  %-34s %s" % (k, v))
    eU, eT = eigenvalues(UpV), eigenvalues(TpV)
    rU, rT = max(abs(e) for e in eU), max(abs(e) for e in eT)
    print("  eigenvalues(U^+V) =", [str(e) for e in eU], " rho(U^+V) =", rU)
    print("  eigenvalues(T^+V) =", [str(e) for e in eT], " rho(T^+V) =", rT)
    claim = rT / (1 + rT)
    print("  paper's claimed rho(U^+V) = rho(T^+V)/(1+rho(T^+V)) =", claim)
    # iteration X_{i+1} = Y X_i (W = 0, Z = 0), X_0 = I, exact
    X = eye(n)
    sizes = []
    for i in range(1, 41):
        X = mm(UpV, X)
        if i in (1, 2, 5, 10, 20, 40):
            sizes.append((i, max(abs(x) for r in X for x in r)))
    print("  iteration max-entry |X_i| (i, value):", [(i, float(v)) for i, v in sizes])
    iteration_converges = sizes[-1][1] < F(1, 1000) and rU < 1
    hyp = ok["R(U)=R(T)"] and ok["N(U)=N(T)"] and ok["U^+V in L^+ (PSD)"] and ok["Penrose eqs for U^+"] and ok["Penrose eqs for T^+"] and ok["Y=U^+V solves U Y = V"] and ok["R(Y) in N(T)^perp"]
    print("  hypotheses of Thm 3.7 met:", hyp, "; rho<1:", rU < 1, "; formula holds:", rU == claim,
          "; iteration tail small:", sizes[-1][1] < F(1, 1000))
    # step of the proof / Prop 3.5 (1<->2): U^+V in L^+ iff T^+V in L^+
    tv_psd = is_sym(TpV) and psd(TpV)
    print("  U^+V in L^+:", ok["U^+V in L^+ (PSD)"], " T^+V in L^+:", tv_psd)
    return hyp, rU < 1, rU == claim, tv_psd

def Qrot(D):
    Q = [[F(3, 5), F(-4, 5)], [F(4, 5), F(3, 5)]]
    return mm(mm(Q, D), tr_(Q))

res = {}
res["CE1  H=C^1, T=I, U=-I, V=-2I"] = analyse("COUNTEREXAMPLE 1: H=C^1, T=I, U=-I", [[F(1)]], [[F(-1)]], False)
T2 = Qrot([[F(1), F(0)], [F(0), F(0)]])
res["CE2  C^2 rotated, U=Q diag(-1,0) Q^T"] = analyse("COUNTEREXAMPLE 2: H=C^2, T=Q diag(1,0)Q^T, U=Q diag(-1,0)Q^T",
                                                      T2, Qrot([[F(-1), F(0)], [F(0), F(0)]]), False)
res["CTRL1 C^1, T=I, U=2I"] = analyse("CONTROL 1: H=C^1, T=I, U=2I, V=I", [[F(1)]], [[F(2)]], True)
res["CTRL2 C^2 rotated, U=Q diag(2,0) Q^T"] = analyse("CONTROL 2: H=C^2, T=Q diag(1,0)Q^T, U=Q diag(2,0)Q^T",
                                                     T2, Qrot([[F(2), F(0)], [F(0), F(0)]]), True)

print()
ce = [res["CE1  H=C^1, T=I, U=-I, V=-2I"], res["CE2  C^2 rotated, U=Q diag(-1,0) Q^T"]]
ct = [res["CTRL1 C^1, T=I, U=2I"], res["CTRL2 C^2 rotated, U=Q diag(2,0) Q^T"]]
# tuple = (hypotheses met, rho<1, formula holds, T^+V in L^+)
ce_ok = all(h and (not r) and (not f) and (not t) for h, r, f, t in ce)
ctrl_ok = all(h and r and f and t for h, r, f, t in ct)
print("counterexamples: hypotheses met, rho>=1, formula false, T^+V not in L^+ :", ce_ok)
print("controls: hypotheses met, rho<1, formula true, T^+V in L^+            :", ctrl_ok)
print("VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE" if (ce_ok and ctrl_ok) else "VERDICT: DOES NOT HOLD")

# check_2204_10489.py -- exact check of the counterexample to the converse part of Theorem 1 of arXiv 2204.10489v1
# L. Hu, S. Li, R. Yang, "Generalized weighted composition operators on weighted Hardy spaces".
#
# STATEMENT (Theorem 1, second part, p.4): "Conversely, let a0, a1 in D and a2 in C. If phi and psi are analytic maps of D,
#   defined as in equations (1) and (2), then D_{m,psi,phi} is J_w-symmetric on H^2(beta) only if a0 = 0 or a1 = 0 or both are 0."
# DEFINITIONS (paper, pp.1-4):
#  H^2(beta): f = sum a_n z^n, ||f||^2 = sum |a_n|^2 beta(n)^2, beta(0)=1, liminf beta(n)^{1/n} >= 1 (p.1).  Here beta = 1 (Hardy space H^2,
#     listed on p.2), orthonormal basis e_n = z^n/beta(n).  Kernel K_alpha(z) = sum conj(alpha)^n z^n/beta(n)^2 (p.1);
#     K^[m]_alpha(z) = sum_{n>=m} n!/(n-m)! conj(alpha)^{n-m} z^n / beta(n)^2   (p.2; the printed "z^n beta(n)^2" is extraction of z^n/beta(n)^2).
#  D_{m,psi,phi} f(z) = psi(z) f^(m)(phi(z)), m in N (N contains 0: p.2 says m=0 gives psi C_phi), phi analytic self-map of D.  (p.2)
#  J_w f(z) = f(w conj(z)), |w| = 1 (p.2).  T is J_w-symmetric iff T = J_w T^* J_w (p.2).
#  Theorem 1 (p.3) hypotheses: m in N, phi analytic self-map of D, psi in H(D) not identically 0, D_{m,psi,phi} bounded on H^2(beta).
#  (1) phi(z) = a0 + beta(m+1)^2 a1 q(z) / ((m+1) conj(w)^{m+1} beta(m)^2 p(z)),   (2) psi(z) = beta(m)^2 a2/(m!)^2 K^[m]_{w a0}(z),
#  p(z) = sum_{n>=m} n!/(n-m)! (conj(w) a0 z)^{n-m}/beta(n)^2,  q(z) = sum_{n>=m+1} n!/(n-m-1)! conj(w)^n a0^{n-m-1} z^{n-m}/beta(n)^2   (3),(4);
#  a0 = phi(0), a1 = phi'(0), a2 = psi^(m)(0).
# COUNTEREXAMPLE (corpus): beta=1, w=1, a0=1/4, a1=1/16, a2=1:  phi = 1/(4-z), psi = 4^{m+1} z^m/(m! (4-z)^{m+1}), m = 0,1,2,3.
# METHOD: (a) build phi, psi from the paper's formulas (1)-(4) as exact power series and compare with the closed forms;
#   (b) J-symmetry: with beta=1,w=1 and J f(z)=f(conj z) fixing every basis vector z^n, T = J T^* J  <=>  <T e_j,e_i> = <T e_i,e_j>, i.e.
#   the matrix M_ij = <D z^j, z^i> = j!/(j-m)! [z^i](psi phi^{j-m}) is symmetric (Garcia-Wogen); checked for all i,j<=NN, plus
#   (c) the paper's own criterion (6): psi(alpha) sum n!/(n-m)! phi(alpha)^{n-m} z^n = psi(z) sum n!/(n-m)! phi(z)^{n-m} alpha^n, in closed form
#   m! z^m psi(alpha)/(1-phi(alpha) z)^{m+1} = m! alpha^m psi(z)/(1-phi(z) alpha)^{m+1}, checked exactly at 17x17 rational points
#   (both sides equal c z^m alpha^m/(4-z-alpha)^{m+1}, symmetric -- shown in the printed algebra).
#   (d) boundedness (ARGUED in words, not computed): |phi| <= 1/3 on the closed disc, psi analytic on |z|<4, so D is bounded on H^2.
# CONTROLS: the Theorem-1 formulas applied with a0=0 or a1=0 (the cases the paper allows) give symmetric matrices; a non-symmetric operator
#   (psi = 1 with the same phi, m=0) is detected as non-symmetric, so the symmetric-test can fail.
# NOT CHECKED: weights beta other than 1, w other than 1, the proof's equation (14).
# WEAKEST STEP: boundedness of D on H^2 (a hypothesis of Theorem 1) is argued in words, not computed; J-symmetry itself is decided by the exact computations (symmetric 24x24 block, criterion (6) at rational points).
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
from math import factorial

DEG = 40          # series truncation degree
NN = 24           # matrix size checked exactly (needs DEG >= NN)

def smul(a, b, deg=DEG):
    r = [F(0)] * (deg + 1)
    for i, x in enumerate(a):
        if x == 0: continue
        for j, y in enumerate(b):
            if i + j > deg: break
            r[i + j] += x * y
    return r
def sadd(a, b): return [x + y for x, y in zip(a, b)]
def sconst(c): return [F(c)] + [F(0)] * DEG
def spow(a, k):
    r = sconst(1)
    for _ in range(k): r = smul(r, a)
    return r
def sinv(a):   # 1/a, a[0] != 0
    r = [F(0)] * (DEG + 1); r[0] = 1 / a[0]
    for n in range(1, DEG + 1):
        r[n] = -sum(a[k] * r[n - k] for k in range(1, n + 1)) / a[0]
    return r
Z = [F(0), F(1)] + [F(0)] * (DEG - 1)

ok = True
def check(name, cond):
    global ok
    print("COMPUTED: " + ("PASS " if cond else "FAIL ") + name)
    ok = ok and cond

def argued(text):
    """A step argued in words and not computed by this run; it is printed with its reason and never feeds `ok`."""
    print("ARGUED: " + text)

def phi_psi_from_paper(m, a0, a1, a2):
    """beta=1, w=1: series of (1) and (2) built literally from the sums (3),(4) and K^[m]."""
    p = [F(0)] * (DEG + 1)
    for n in range(m, DEG + m + 1):
        k = n - m
        if k <= DEG: p[k] += F(factorial(n), factorial(n - m)) * a0 ** k            # p(z) = sum n!/(n-m)! (a0 z)^{n-m}
    q = [F(0)] * (DEG + 1)
    for n in range(m + 1, DEG + m + 1):
        k = n - m
        if k <= DEG: q[k] += F(factorial(n), factorial(n - m - 1)) * a0 ** (n - m - 1)   # q(z) = sum n!/(n-m-1)! a0^{n-m-1} z^{n-m}
    ratio = smul(q, sinv(p))
    phi = sadd(sconst(a0), [a1 * F(1, m + 1) * x for x in ratio])                  # beta=1, w=1
    K = [F(0)] * (DEG + 1)
    for n in range(m, DEG + 1):
        K[n] = F(factorial(n), factorial(n - m)) * a0 ** (n - m)                    # K^[m]_{a0}(z), a0 real
    psi = [a2 / factorial(m) ** 2 * x for x in K]
    return phi, psi

def matrix(m, phi, psi, n):
    M = [[F(0)] * n for _ in range(n)]
    for j in range(n):
        if j < m: continue
        col = smul(psi, spow(phi, j - m))
        c = F(factorial(j), factorial(j - m))
        for i in range(n):
            M[i][j] = c * col[i]
    return M
def symmetric(M): return all(M[i][j] == M[j][i] for i in range(len(M)) for j in range(len(M)))

a0, a1, a2 = F(1, 4), F(1, 16), F(1)
print("a0 = %s, a1 = %s, a2 = %s: a0,a1 in D (|.|<1): %s, both nonzero: %s" % (a0, a1, a2, abs(a0) < 1 and abs(a1) < 1, a0 != 0 and a1 != 0))
for m in (0, 1, 2, 3):
    print("\n=== m = %d ===" % m)
    phi, psi = phi_psi_from_paper(m, a0, a1, a2)
    phi_cf = sinv(sadd(sconst(4), [-x for x in Z]))                               # 1/(4-z)
    psi_cf = [F(4) ** (m + 1) / factorial(m) * x for x in smul(spow(Z, m), spow(phi_cf, m + 1))]
    check("series of formula (1) equals 1/(4-z) to degree %d" % DEG, phi == phi_cf)
    check("series of formula (2) equals 4^{m+1} z^m/(m!(4-z)^{m+1}) to degree %d" % DEG, psi == psi_cf)
    check("a0 = phi(0) = 1/4, a1 = phi'(0) = 1/16, a2 = psi^(m)(0) = 1",
          phi[0] == a0 and phi[1] == a1 and psi[m] * factorial(m) == a2)
    argued("|z| <= 1 so |4-z| >= 4-|z| >= 3, hence |phi(z)| = 1/|4-z| <= 1/3 < 1 and phi maps the disc into itself; psi is analytic on |z| < 4, so D is bounded on H^2 (a hypothesis of Theorem 1; not computed here)")
    # (b) matrix symmetric
    M = matrix(m, phi, psi, NN)
    check("matrix <D z^j, z^i> (i,j<%d) is exactly symmetric  => J_1-symmetric (T = J T^* J)" % NN, symmetric(M))
    nonzero = sum(1 for r in M for x in r if x != 0)
    print("  nonzero entries in the %dx%d block: %d; M[0][0..3] = %s" % (NN, NN, nonzero, [str(M[0][j]) for j in range(4)]))
    # (c) criterion (6) in closed form at rational points
    def side(psi_f, phi_f, z, al):   # psi(al) m! z^m/(1-phi(al) z)^{m+1}
        return psi_f(al) * factorial(m) * z ** m / (1 - phi_f(al) * z) ** (m + 1)
    phi_f = lambda x: 1 / (4 - x)
    psi_f = lambda x: F(4) ** (m + 1) * x ** m / (factorial(m) * (4 - x) ** (m + 1))
    pts = [F(k, 20) for k in range(-8, 9)]
    eq = all(side(psi_f, phi_f, z, al) == side(psi_f, phi_f, al, z) for z in pts for al in pts)
    check("criterion (6) in closed form holds exactly at all 17x17 rational points of (-0.4..0.4)^2", eq)
    zz, aa = F(1, 5), F(-1, 3)
    print("  e.g. z=%s, alpha=%s: LHS(6) = %s, RHS(6) = %s, 4^{m+1}m!... closed form c z^m a^m/(4-z-a)^{m+1} = %s"
          % (zz, aa, side(psi_f, phi_f, zz, aa), side(psi_f, phi_f, aa, zz),
             F(4) ** (m + 1) * zz ** m * aa ** m / (4 - zz - aa) ** (m + 1)))
    check("closed form equals the symmetric expression c z^m a^m/(4-z-a)^{m+1}",
          side(psi_f, phi_f, zz, aa) == F(4) ** (m + 1) * zz ** m * aa ** m / (4 - zz - aa) ** (m + 1))
    # CONTROLS
    for (b0, b1, tag) in ((F(0), F(1, 16), "a0=0, a1!=0"), (F(1, 4), F(0), "a0!=0, a1=0"), (F(0), F(0), "a0=a1=0")):
        ph, ps = phi_psi_from_paper(m, b0, b1, a2)
        check("CONTROL (%s): Theorem-1 operator is symmetric (paper's allowed cases)" % tag, symmetric(matrix(m, ph, ps, 12)))

print("\n=== CONTROL: a non-symmetric operator is detected (m=0, phi=1/(4-z), psi=1) ===")
phi0 = sinv(sadd(sconst(4), [-x for x in Z]))
Mns = matrix(0, phi0, sconst(1), 10)
check("matrix for psi=1, phi=1/(4-z) is NOT symmetric (test can fail)", not symmetric(Mns))
print("  M[0][1] = %s, M[1][0] = %s" % (Mns[0][1], Mns[1][0]))
phi1, psi1 = phi_psi_from_paper(0, a0, a1, a2)
print("\nCOMPUTED: for m=0..3 the operator built from (1),(2) with a0=1/4, a1=1/16 (both nonzero) is J_1-symmetric")
print("ARGUED: so 'J_w-symmetric only if a0=0 or a1=0 or both are 0' fails.")
print("VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE" if ok else "VERDICT: DOES NOT HOLD")

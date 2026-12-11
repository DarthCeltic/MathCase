# WEAKEST STEP: the claim that the eigenvector allocations are optimal is tested against one non-eigenvector candidate pair (P1n, P2n) only; a single pair beating the minimum of the nine refutes the claim, but it does not map the whole set of allocations.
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


def zeros():
    return [[F(0)] * 3 for _ in range(3)]


def ident():
    m = zeros()
    for i in range(3):
        m[i][i] = F(1)
    return m


def matmul(a, b):
    return [[sum((a[i][k] * b[k][j] for k in range(3)), F(0)) for j in range(3)] for i in range(3)]


def matadd(a, b):
    return [[a[i][j] + b[i][j] for j in range(3)] for i in range(3)]


def scal(c, a):
    return [[c * a[i][j] for j in range(3)] for i in range(3)]


def trace(a):
    return sum((a[i][i] for i in range(3)), F(0))


def inverse(m):
    n = 3
    aug = [list(row) + ident()[i] for i, row in enumerate(m)]
    for col in range(n):
        piv = next((r for r in range(col, n) if aug[r][col] != 0), None)
        if piv is None:
            raise ValueError("singular matrix")
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [x / pv for x in aug[col]]
        for r in range(n):
            if r != col and aug[r][col] != 0:
                fct = aug[r][col]
                aug[r] = [aug[r][k] - fct * aug[col][k] for k in range(2 * n)]
    return [row[n:] for row in aug]


H = [[F(3), F(0), F(0)], [F(0), F(1), F(0)], [F(0), F(0), F(0)]]
N0, N1, N2 = F(3), F(4), F(5)


def f(P1, P2, Hm=None):
    Hm = H if Hm is None else Hm
    M = matadd(matadd(scal(N0, ident()), scal(N1, P1)), scal(N2, P2))
    return trace(matmul(Hm, inverse(M)))


def unit_proj(a):
    m = zeros()
    m[a][a] = F(1)
    return m


eigen_values = {}
for a in range(3):
    for b in range(3):
        val = f(unit_proj(a), unit_proj(b))
        eigen_values[(a, b)] = val
        print("P1 = diag(e_%d), P2 = diag(e_%d): f = %s" % (a, b, val))

min_eigen = min(eigen_values.values())
print("minimum over the nine eigenvector allocations:", min_eigen)
print("matches expected 29/56:", min_eigen == F(29, 56))

P1n = [[F(1, 2), F(1, 2), F(0)], [F(1, 2), F(1, 2), F(0)], [F(0), F(0), F(0)]]
P2n = [[F(4, 5), F(-2, 5), F(0)], [F(-2, 5), F(1, 5), F(0)], [F(0), F(0), F(0)]]


def is_symmetric(p):
    return all(p[i][j] == p[j][i] for i in range(3) for j in range(3))


for name, P in (("P1", P1n), ("P2", P2n)):
    print(name, "=", [[str(x) for x in row] for row in P])
    print(name, "symmetric:", is_symmetric(P))
    print(name, "P*P == P:", matmul(P, P) == P)
    print(name, "trace:", trace(P))
    print(name, "is one of the three eigen-projections:",
          any(P == unit_proj(a) for a in range(3)))

f_non = f(P1n, P2n)
print("f(non-eigenvector choice) =", f_non, " matches expected 1/2:", f_non == F(1, 2))
print("f(non-eigenvector) < minimum over nine:", f_non < min_eigen)

holds = f_non < min_eigen


def eigen_allocation_is_optimal(Hm):
    """The statement under test, on the matrix Hm: no non-eigenvector choice (P1n, P2n) does better than the best of the nine eigen-allocations."""
    best = min(f(unit_proj(a), unit_proj(b), Hm) for a in range(3) for b in range(3))
    other = f(P1n, P2n, Hm)
    return other >= best, best, other


print("CONTROL: same f, the same nine allocations and the same candidate pair with H = I, where the eigen-allocation is optimal")
c_ok, c_best, c_other = eigen_allocation_is_optimal(ident())
if not c_ok:
    print("CONTROL FAILED: the non-eigenvector pair gives", c_other, "against a minimum of", c_best, "over the nine allocations (needed: the pair is not below the minimum)")
    raise SystemExit(1)
print("CONTROL RESULT: statement holds on the control (minimum over the nine = %s, non-eigenvector value = %s, the latter is not smaller)" % (c_best, c_other))
print("VERDICT: COUNTEREXAMPLE HOLDS" if holds else "VERDICT: DOES NOT HOLD")

import builtins as _builtins
import re as _re
_UNLABELLED = ('===', '---', 'CONTROL:', 'CONTROL RESULT:', 'CONTROL FAILED:', 'VERDICT:', 'ARGUED:', 'COMPUTED:', 'NOT CHECKED:', 'FINGERPRINT FAILED:', 'READING:')
_HEADER = _re.compile(r'^(#|TEST:|(?!PASS|FAIL)[A-Z][A-Z0-9-]{2,}[ ,]+[A-Z][A-Z0-9-]{2,})')
def print(*args, sep=' ', end=chr(10), **kw):
    """Lines are labelled COMPUTED by default. Lines that state a reading or an argument carry ARGUED: or READING: explicitly; section headers (all-caps titles, # lines, === and --- rules) and lines with another label (CONTROL, VERDICT, NOT CHECKED) are left unlabelled."""
    text = sep.join(str(a) for a in args)
    lines = [('COMPUTED: ' + ln) if ln.strip() and not ln.strip().startswith(_UNLABELLED) and not _HEADER.match(ln.strip()) else ln for ln in text.split(chr(10))]
    _builtins.print(chr(10).join(lines), end=end, **kw)

from itertools import product

MOD = 0b1011  # x^3 + x + 1


def gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        b >>= 1
        a <<= 1
        if a & 0b1000:
            a ^= MOD
    return r


def gpow(a, n):
    r = 1
    for _ in range(n):
        r = gmul(r, a)
    return r


def ginv(a):
    for b in range(1, 8):
        if gmul(a, b) == 1:
            return b
    raise ValueError("no inverse")


def bit(x, lam):
    return (x >> lam) & 1


def fmt_vec(v):
    return "".join(str(x) for x in v)


ALPHA = 2
L = [gpow(ALPHA, i) for i in range(7)]
print("alpha^7 =", gpow(ALPHA, 7))
print("L = [alpha^0..alpha^6] =", L)
print("L are the 7 nonzero elements of GF(8):", sorted(L) == list(range(1, 8)))


def g(x):
    return gmul(x, x) ^ x ^ 1  # X^2 + X + 1


print("g(x) for x=0..7:", [g(x) for x in range(8)])
roots = [x for x in range(8) if g(x) == 0]
print("roots of g in GF(8):", roots, " no root:", roots == [])

gi = [ginv(g(Li)) for Li in L]
print("g(L_i)^-1 for i=0..6:", gi)


def syndromes(e):
    S = []
    for j in range(7):
        s = 0
        for i in range(7):
            if e[i]:
                s ^= gmul(gi[i], gpow(L[i], j))
        S.append(s)
    return S


def eval_poly_gf8(coeffs, x):
    # coeffs[t] is coefficient of X^t
    val = 0
    for t, c in enumerate(coeffs):
        val ^= gmul(c, gpow(x, t))
    return val


def variant_paper(S):
    # Q_lambda(X) = sum_t bit_lambda(S_{6-t}) X^t
    out = [0] * 7
    for lam in range(3):
        coeffs = [bit(S[6 - t], lam) for t in range(7)]
        for i in range(7):
            if eval_poly_gf8(coeffs, L[i]) != 0:
                out[i] = 1
    return out


def variant_reversed(S):
    # coefficient of X^t is bit_lambda(S_t)
    out = [0] * 7
    for lam in range(3):
        coeffs = [bit(S[t], lam) for t in range(7)]
        for i in range(7):
            if eval_poly_gf8(coeffs, L[i]) != 0:
                out[i] = 1
    return out


def control(S):
    coeffs = [S[6 - t] for t in range(7)]
    return [1 if eval_poly_gf8(coeffs, L[i]) != 0 else 0 for i in range(7)]


def alpha_symmetry(h):
    return all(h[k] == h[(2 * k) % 7] for k in range(7))


weight_one = []
for k in range(7):
    e = [1 if i == k else 0 for i in range(7)]
    S = syndromes(e)
    v1 = variant_paper(S)
    v2 = variant_reversed(S)
    c = control(S)
    print("error e =", fmt_vec(e), " position k =", k)
    print("  S_0..S_6 =", S)
    print("  paper variant output     =", fmt_vec(v1), " correct:", v1 == e)
    print("  reversed variant output  =", fmt_vec(v2), " correct:", v2 == e)
    print("  control output           =", fmt_vec(c), " correct:", c == e)
    weight_one.append((e, v1, v2, c))

control_all_ok = all(c == e for (e, _, _, c) in weight_one)
paper_wrong = any(v1 != e for (e, v1, _, _) in weight_one)
rev_wrong = any(v2 != e for (e, _, v2, _) in weight_one)
print("control correct for all 7 weight-one errors:", control_all_ok)
print("paper variant wrong for at least one weight-one error:", paper_wrong)
print("reversed variant wrong for at least one weight-one error:", rev_wrong)

# alpha-symmetry check on outputs
paper_sym_w1 = all(alpha_symmetry(v1) for (_, v1, _, _) in weight_one)
rev_sym_w1 = all(alpha_symmetry(v2) for (_, _, v2, _) in weight_one)
paper_sym_all = True
rev_sym_all = True
for bits in product((0, 1), repeat=7):
    S = syndromes(list(bits))
    if not alpha_symmetry(variant_paper(S)):
        paper_sym_all = False
    if not alpha_symmetry(variant_reversed(S)):
        rev_sym_all = False
print("paper variant: e_hat(alpha^k)==e_hat(alpha^(2k)) on weight-one outputs:", paper_sym_w1)
print("reversed variant: e_hat(alpha^k)==e_hat(alpha^(2k)) on weight-one outputs:", rev_sym_w1)
print("paper variant: symmetry holds on all 128 error vectors:", paper_sym_all)
print("reversed variant: symmetry holds on all 128 error vectors:", rev_sym_all)

holds = control_all_ok and paper_wrong and rev_wrong
print("VERDICT: COUNTEREXAMPLE HOLDS" if holds else "VERDICT: DOES NOT HOLD")

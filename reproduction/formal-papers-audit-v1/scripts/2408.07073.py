# check_2408_07073.py  -- exact check of the counterexample to Theorem 4.7 of arXiv 2408.07073v1
# Higuera-Reyes, "Uniform and couniform dimensions of inverse polynomial modules over skew Ore polynomials".
#
# STATEMENT (Theorem 4.7, p.8): If M[x^-1]_R is a right Bass module then corank(M[x^-1]_A) = corank(M_R).
# DEFINITIONS USED (all from the paper):
#  Def 2.1 (p.3): sigma automorphism of R, delta a locally nilpotent sigma-derivation, A = R(x;sigma,delta),
#      commutation rule  x r = sigma(r) x + x delta(r) x.   sigma-derivation (p.3): delta(rs)=sigma(r)delta(s)+delta(r)s.
#  sigma' = sigma^-1, delta' = -delta sigma^-1 (p.4).  f_ik = sum of all words in sigma',delta' with i letters sigma'
#      and k-i letters delta' (p.4).
#  (2.4) (p.4): m x^-k r = sum_{i=0}^k m f_ik(r) x^-i.
#  (3.1),(3.2) (p.6): A-module structure on M[x^-1]:  m x^-1 r = m sigma'(r) x^-1 + m delta'(r);  x^-i x^j = x^(-i+j) if j<=i, else 0.
#  Def 4.1 (p.7): corank(M) = sup{k : M surjects onto a direct sum of k non-zero modules}.
#  Hollow (p.7): sum of any two proper submodules is proper; hollow iff corank = 1 (Varadarajan, quoted p.7).
#  Bass module (p.7): every proper submodule lies in a maximal submodule.  R right perfect => every nonzero module has a
#      maximal submodule (Exercise 24.7 of Lam, quoted p.7), hence every module is Bass; R below is finite (Artinian).
# COUNTEREXAMPLE (from the corpus): R = F2[e]/(e^2), sigma = id, delta(a+be) = b, M = R_R.
#   N = eR, Q = { f = sum f_k x^-k : (f_k)_0 = (f_{k+1})_1 for all k }  (f_k = (f_k)_0 + (f_k)_1 e).
#   Claim: N[x^-1] and Q are proper A-submodules of R[x^-1] with N[x^-1] + Q = R[x^-1]; hence M[x^-1]_A is not hollow,
#   corank >= 2 (it surjects onto M/Q (+) M/N[x^-1], both non-zero, by the Chinese-remainder map), while corank(R_R) = 1.
# WHAT IS CHECKED: finite ring facts exhaustively; module axioms and closure of Q, N[x^-1] on ALL elements of degree <= K
#   (exhaustive enumeration); Q+N = everything for all elements of degree <= D (explicit and brute-force).
# WHAT IS NOT CHECKED BY ENUMERATION: closure for ALL degrees; covered by the closed-form coefficient identity below.
# CLOSED FORM (char 2, sigma = id): f_ik = C(k,i) delta'^(k-i); delta'^2 = 0, delta'(e)=1, so  (m x^-k) e = m e x^-k + k m x^-(k-1).
#   Hence (f e)_j = f_j e + (j+1) f_{j+1}, so ((f e)_j)_0 = (j+1)(f_{j+1})_0 and ((f e)_{j+1})_1 = (f_{j+1})_0 + (j+2)(f_{j+2})_1.
#   If f in Q ((f_{j+1})_0 = (f_{j+2})_1 =: a) these are (j+1)a and (1+j+2)a, equal mod 2.  And (f x)_j = f_{j+1} keeps the Q-condition.
# WEAKEST STEP: non-hollowness is shown by two explicit submodules Q and N[x^-1] of the infinite module, with closure verified exhaustively only for degrees <= 5 and by a closed-form coefficient identity beyond; the delta = 0 control searches submodule pairs inside the degree <= 4 window only, so it shows the method can fail there, not that R[x^-1] is hollow for delta = 0.
import builtins as _builtins
import re as _re
_UNLABELLED = ('===', '---', 'CONTROL:', 'CONTROL RESULT:', 'CONTROL FAILED:', 'VERDICT:', 'ARGUED:', 'COMPUTED:', 'NOT CHECKED:', 'FINGERPRINT FAILED:', 'READING:')
_HEADER = _re.compile(r'^(#|TEST:|(?!PASS|FAIL)[A-Z][A-Z0-9-]{2,}[ ,]+[A-Z][A-Z0-9-]{2,})')
def print(*args, sep=' ', end=chr(10), **kw):
    """Lines are labelled COMPUTED by default. Lines that state a reading or an argument carry ARGUED: or READING: explicitly; section headers (all-caps titles, # lines, === and --- rules) and lines with another label (CONTROL, VERDICT, NOT CHECKED) are left unlabelled."""
    text = sep.join(str(a) for a in args)
    lines = [('COMPUTED: ' + ln) if ln.strip() and not ln.strip().startswith(_UNLABELLED) and not _HEADER.match(ln.strip()) else ln for ln in text.split(chr(10))]
    _builtins.print(chr(10).join(lines), end=end, **kw)

import itertools

def run():
    ok_all = True
    def check(name, cond):
        nonlocal ok_all
        print(("PASS " if cond else "FAIL ") + name)
        if not cond:
            ok_all = False
        return cond

    # ---- ring R = F2[e]/(e^2), element (a,b) = a + b e
    R = [(a, b) for a in (0, 1) for b in (0, 1)]
    def add(r, s): return ((r[0] + s[0]) % 2, (r[1] + s[1]) % 2)
    def mul(r, s): return ((r[0] * s[0]) % 2, (r[0] * s[1] + r[1] * s[0]) % 2)
    ONE, E, ZERO = (1, 0), (0, 1), (0, 0)
    check("R associative", all(mul(mul(r, s), t) == mul(r, mul(s, t)) for r in R for s in R for t in R))
    check("R has identity", all(mul(ONE, r) == r == mul(r, ONE) for r in R))
    check("e^2 = 0", mul(E, E) == ZERO)

    def build(delta_on):
        sigma = lambda r: r
        sinv = sigma
        delta = (lambda r: (r[1], 0)) if delta_on else (lambda r: (0, 0))
        dprime = lambda r: tuple((-x) % 2 for x in delta(sinv(r)))   # delta' = -delta sigma^-1
        return sigma, sinv, delta, dprime
    sigma, sinv, delta, dprime = build(True)
    check("delta additive", all(delta(add(r, s)) == add(delta(r), delta(s)) for r in R for s in R))
    check("delta is a sigma-derivation (sigma=id): d(rs)=s(r)d(s)+d(r)s",
          all(delta(mul(r, s)) == add(mul(sigma(r), delta(s)), mul(delta(r), s)) for r in R for s in R))
    check("delta locally nilpotent (delta^2 = 0)", all(delta(delta(r)) == ZERO for r in R))
    print("delta(e) =", delta(E), " ; J(R) = eR = {0,e}; delta(e)=1 is not in J(R)")

    # ---- right ideals of R: R_R hollow, so corank(R_R) = 1
    subsets = []
    for mask in range(1 << 4):
        S = [R[i] for i in range(4) if mask >> i & 1]
        if ZERO in S and all(add(s, t) in S for s in S for t in S) and all(mul(s, r) in S for s in S for r in R):
            subsets.append(frozenset(S))
    print("right ideals of R:", [sorted(s) for s in subsets])
    proper = [s for s in subsets if len(s) < 4]
    def span_sum(S, T): return frozenset(add(s, t) for s in S for t in T)
    hollowR = all(len(span_sum(S, T)) < 4 for S in proper for T in proper)
    check("R_R hollow (sum of any two proper right ideals is proper) => corank(R_R)=1", hollowR)

    # ---- the A-module R[x^-1]; element = tuple f of R-elements, f[k] = coefficient of x^-k
    def make_ops(delta_on):
        sigma, sinv, delta, dprime = build(delta_on)
        def fik(i, k, r):
            tot = ZERO
            for pos in itertools.combinations(range(k), i):   # positions of sigma' letters
                v = r
                for p in range(k):
                    v = sinv(v) if p in pos else dprime(v)
                tot = add(tot, v)
            return tot
        def act_r(f, r):      # (2.4): m x^-k r = sum_i m f_ik(r) x^-i
            g = [ZERO] * len(f)
            for k, m in enumerate(f):
                for i in range(k + 1):
                    g[i] = add(g[i], mul(m, fik(i, k, r)))
            return tuple(g)
        def act_x(f):         # (3.2): x^-k x = x^-(k-1) (k>=1), x^0 x = 0
            return tuple(f[1:]) + (ZERO,)
        return sigma, delta, act_r, act_x

    def allf(K):  # all elements of degree <= K
        return itertools.product(R, repeat=K + 1)
    def fadd(f, g): return tuple(add(a, b) for a, b in zip(f, g))

    # ---- module axioms (control: formulas (2.4),(3.2) really give an A-module with the relation x r = s(r) x + x d(r) x)
    sigma, delta, act_r, act_x = make_ops(True)
    Kc = 4
    check("(f r) s = f (rs) for all f of degree <=%d, r,s in R  [right R-module]" % Kc,
          all(act_r(act_r(f, r), s) == act_r(f, mul(r, s)) for f in allf(Kc) for r in R for s in R))
    check("f -> f r additive (deg<=2)",
          all(act_r(fadd(f, g), r) == fadd(act_r(f, r), act_r(g, r)) for f in allf(2) for g in allf(2) for r in R))
    # right action of the relation:  (f x) r = (f sigma(r)) x + ((f x) delta(r)) x
    check("A-relation (f x) r = (f sigma(r)) x + ((f x) delta(r)) x for all f of degree <=%d, r in R" % Kc,
          all(act_r(act_x(f), r) == fadd(act_x(act_r(f, sigma(r))), act_x(act_r(act_x(f), delta(r))))
              for f in allf(Kc) for r in R))
    check("closed form (m x^-k) e = m e x^-k + k m x^-(k-1), k<=6",
          all(act_r(tuple(m if j == k else ZERO for j in range(7)), E) ==
              tuple(add(mul(m, E) if j == k else ZERO, m if (j == k - 1 and k % 2 == 1) else ZERO) for j in range(7))
              for k in range(7) for m in R))

    # ---- submodules N[x^-1] and Q
    def inN(f): return all(c in (ZERO, E) for c in f)              # N = eR = {0,e}
    def inQ(f):
        g = tuple(f) + (ZERO, ZERO)
        return all(g[k][0] == g[k + 1][1] for k in range(len(f) + 1))
    K = 5
    for name, pred in (("N[x^-1]", inN), ("Q", inQ)):
        cnt = 0
        good = True
        for f in allf(K):
            if pred(f):
                cnt += 1
                if not pred(act_x(f)): good = False
                for r in R:
                    if not pred(act_r(f, r)): good = False
        print("%s: %d elements of degree <= %d" % (name, cnt, K))
        check("%s closed under x and all r in R (all elements of degree <= %d)" % (name, K), good)
        check("%s closed under addition (deg<=3)" % name,
              all(pred(fadd(f, g)) for f in allf(3) if pred(f) for g in allf(3) if pred(g)))
    check("Q is proper: constant polynomial 1 not in Q", not inQ((ONE,)))
    check("N[x^-1] is proper: constant polynomial 1 not in N[x^-1]", not inN((ONE,)))

    # ---- Q + N[x^-1] = R[x^-1]
    D = 3
    allgood = True
    for f in allf(D):
        found = False
        for n in itertools.product((ZERO, E), repeat=D + 2):
            q = fadd(tuple(f) + (ZERO,), tuple(n))
            if inQ(q):
                found = True
                break
        allgood = allgood and found
    check("brute force: every f of degree <=%d equals q+n, q in Q, n in N[x^-1]" % D, allgood)
    D2 = 5
    good2 = True
    for f in allf(D2):
        a = [f[k][0] for k in range(D2 + 1)] + [0, 0]
        q = tuple((a[k], a[k - 1] if k >= 1 else 0) for k in range(D2 + 2))           # q_k = a_k + a_{k-1} e
        n = tuple(((0, (f[k][1] - (a[k - 1] if k >= 1 else 0)) % 2) if k <= D2 else (0, (0 - a[k - 1]) % 2))
                  for k in range(D2 + 2))                                              # n_k = (b_k - a_{k-1}) e
        ff = tuple(f) + (ZERO,)
        good2 = good2 and fadd(q, n) == ff and inQ(q) and inN(n)
    check("explicit f = q + n (q_k=a_k+a_{k-1}e, n_k=(b_k-a_{k-1})e) for all f of degree <=%d" % D2, good2)

    print("ARGUED: R[x^-1]_A has proper submodules Q and N[x^-1] with Q + N[x^-1] = R[x^-1], so it is NOT hollow (closure and the sum are computed above for degrees <= 5; for every degree this rests on the closed forms printed above)")
    print("ARGUED: R[x^-1] -> R[x^-1]/Q (+) R[x^-1]/N[x^-1] is onto (Chinese remainder, since Q + N[x^-1] = R[x^-1]) with both factors non-zero, so corank(M[x^-1]_A) >= 2")
    print("ARGUED: corank(M_R) = corank(R_R) = 1 (R_R hollow, computed above), and M[x^-1]_R is Bass since R is finite (Artinian, hence right perfect; paper Remark 4.4)")

    # ---- CONTROL: delta = 0 (Annin's setting): Q is NOT closed under e, so the counterexample genuinely needs delta != 0
    sigma0, delta0, act_r0, act_x0 = make_ops(False)
    check("CONTROL (delta=0): Q is not closed under action of e",
          any(not inQ(act_r0(f, E)) for f in allf(3) if inQ(f)))
    check("CONTROL (delta=0): module relation also holds (formulas consistent)",
          all(act_r0(act_x0(f), r) == fadd(act_x0(act_r0(f, sigma0(r))), act_x0(act_r0(act_x0(f), delta0(r))))
              for f in allf(3) for r in R))
    # ---- CONTROL (Annin's setting): the same witness search, run in the window of elements of degree <= L, with delta = 0 and with delta = 1.
    def covering_pairs(delta_on, L):
        """Count ordered pairs of A-submodules of the degree <= L window, neither containing the constant 1, whose sum contains every element of degree <= L-1.
        Such a pair is a window version of two proper submodules summing to the whole module (what the counterexample needs)."""
        _, _, ar, ax = make_ops(delta_on)
        els = list(itertools.product(R, repeat=L + 1))
        vec = {e: sum((c[0] << (2 * k)) | (c[1] << (2 * k + 1)) for k, c in enumerate(e)) for e in els}
        Xm = {vec[e]: vec[ax(e)] for e in els}
        Em = {vec[e]: vec[ar(e, E)] for e in els}
        def close(gens):
            S = {0}
            fr = list(gens)
            while fr:
                v = fr.pop()
                if v in S:
                    continue
                S |= {t ^ v for t in S}
                fr += [Xm[v], Em[v]]
            return frozenset(S)
        cycs = {close([v]) for v in vec.values()}
        subs = set(cycs)
        grew = True
        while grew:
            grew = False
            for a in list(subs):
                for b in cycs:
                    c = frozenset(x ^ y for x in a for y in b)
                    if c not in subs:
                        subs.add(c)
                        grew = True
        one = vec[tuple([ONE] + [ZERO] * L)]
        without_one = [t for t in subs if one not in t]
        target = {v for e, v in vec.items() if e[L] == ZERO}
        return sum(1 for a in without_one for b in without_one if target <= {x ^ y for x in a for y in b})
    L = 4
    pairs_delta = covering_pairs(True, L)
    pairs_zero = covering_pairs(False, L)
    print("CONTROL: the same pair search in the degree <= %d window with delta = 0 (Annin's setting), where corank equality holds, against delta = 1" % L)
    if pairs_delta == 0 or pairs_zero != 0:
        print("CONTROL FAILED: covering pairs found with delta = 1: %d, with delta = 0: %d (needed: at least one, and none)" % (pairs_delta, pairs_zero))
        raise SystemExit(1)
    print("CONTROL RESULT: statement holds on the control (delta = 0: %d covering pairs of proper submodules, so the sum of two proper submodules stays proper in the window; delta = 1: %d covering pairs)" % (pairs_zero, pairs_delta))
    print("VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE" if ok_all else "VERDICT: DOES NOT HOLD")

run()

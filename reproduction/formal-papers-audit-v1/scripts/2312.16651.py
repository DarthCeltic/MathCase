"""Rank 16 check: arXiv:2312.16651v1 (Hoekstra-Mendoza, Licona-Velazquez, Rojas-Monroy),
"The kernel-subdivision number of a digraph".

Flagged statement (paper Theorem 1.4, tournament formula):
  kappa(T) = sum_{i=1}^{alpha(T)-1} i   for every tournament T,
where alpha(T) is the minimum size of an absorbent set and kappa(T) is the
minimum number of arcs whose subdivision gives a digraph with a kernel.

Definitions used (paper, Introduction, Defs 0.1 and 0.2):
  kernel N: independent (no arc between any two vertices of N) and absorbent
            (every vertex u not in N has an arc (u,v) with v in N).
  absorbent set K for a digraph D: every u in V(D)\\K has an arc (u,v), v in K.
  D_Lambda: subdivide each arc of Lambda (arc (u,v) becomes u->w->v with new w).
  kappa(D) = min |Lambda| such that D_Lambda has a kernel.

Counterexample tested: the Paley tournament on Z_7 (i->j iff j-i mod 7 in {1,2,4}).
Exact integer combinatorics only (brute force over vertex subsets and arc subsets).

Controls (known to agree with the formula): the transitive tournament on 3
vertices (alpha=1, kappa=0) and the directed 3-cycle (alpha=2, kappa=1).

Not checked: the claim for tournaments other than the ones listed (the
counterexample alone refutes the universal statement); the paper's proof.
"""
import builtins as _builtins
import re as _re
_UNLABELLED = ('===', '---', 'CONTROL:', 'CONTROL RESULT:', 'CONTROL FAILED:', 'VERDICT:', 'ARGUED:', 'COMPUTED:', 'NOT CHECKED:', 'FINGERPRINT FAILED:', 'READING:')
_HEADER = _re.compile(r'^(#|TEST:|(?!PASS|FAIL)[A-Z][A-Z0-9-]{2,}[ ,]+[A-Z][A-Z0-9-]{2,})')
def print(*args, sep=' ', end=chr(10), **kw):
    """Lines are labelled COMPUTED by default. Lines that state a reading or an argument carry ARGUED: or READING: explicitly; section headers (all-caps titles, # lines, === and --- rules) and lines with another label (CONTROL, VERDICT, NOT CHECKED) are left unlabelled."""
    text = sep.join(str(a) for a in args)
    lines = [('COMPUTED: ' + ln) if ln.strip() and not ln.strip().startswith(_UNLABELLED) and not _HEADER.match(ln.strip()) else ln for ln in text.split(chr(10))]
    _builtins.print(chr(10).join(lines), end=end, **kw)

from itertools import combinations


def tournament_from_arcs(n, arcs):
    arcs = set(arcs)
    # sanity: a tournament has exactly one arc per unordered pair
    for u in range(n):
        for v in range(u + 1, n):
            assert ((u, v) in arcs) != ((v, u) in arcs), ("not a tournament", u, v)
    return sorted(arcs)


def paley7():
    return tournament_from_arcs(7, [(i, j) for i in range(7) for j in range(7)
                                    if i != j and (j - i) % 7 in (1, 2, 4)])


def transitive3():
    return tournament_from_arcs(3, [(0, 1), (0, 2), (1, 2)])


def cyclic3():
    return tournament_from_arcs(3, [(0, 1), (1, 2), (2, 0)])


def min_absorbent(n, arcs):
    """alpha(T): minimal |K| such that every vertex outside K has an arc into K."""
    arcset = set(arcs)
    best = None
    for size in range(0, n + 1):
        for K in combinations(range(n), size):
            Ks = set(K)
            ok = all(any((u, v) in arcset for v in Ks) for u in range(n) if u not in Ks)
            if ok:
                return size, K
    return None


def has_kernel(nv, arcs):
    """Exact search: is there N subset of vertices that is independent and absorbent?"""
    arcset = set(arcs)
    for mask in range(1 << nv):
        N = [v for v in range(nv) if mask >> v & 1]
        indep = all(((u, v) not in arcset and (v, u) not in arcset)
                    for u, v in combinations(N, 2))
        if not indep:
            continue
        absorbed = True
        for u in range(nv):
            if mask >> u & 1:
                continue
            if not any((u, v) in arcset for v in N):
                absorbed = False
                break
        if absorbed:
            return True, N
    return False, None


def subdivide(n, arcs, Lam):
    """Return (number of vertices, arc list) of D_Lambda."""
    new_arcs = []
    nv = n
    for (u, v) in arcs:
        if (u, v) in Lam:
            w = nv
            nv += 1
            new_arcs.append((u, w))
            new_arcs.append((w, v))
        else:
            new_arcs.append((u, v))
    return nv, new_arcs


def kappa(n, arcs, max_size=None):
    """Exact kappa(D): smallest |Lambda| with D_Lambda having a kernel."""
    for size in range(0, (max_size if max_size is not None else len(arcs)) + 1):
        for Lam in combinations(arcs, size):
            nv, na = subdivide(n, arcs, set(Lam))
            ok, N = has_kernel(nv, na)
            if ok:
                return size, Lam, N
    return None


def report(name, n, arcs, formula_check=True):
    arcs = tournament_from_arcs(n, arcs) if not isinstance(arcs, list) else arcs
    alpha, K = min_absorbent(n, arcs)
    formula = sum(range(1, alpha))  # sum_{i=1}^{alpha-1} i = C(alpha,2)
    print(f"{name}: n={n} arcs={len(arcs)}")
    print(f"  alpha(T) = {alpha} (minimal absorbent set {list(K)})")
    print(f"  formula sum_(i=1)^(alpha-1) i = {formula}")
    if n <= 7:
        # kappa search: only sizes up to 'formula' are needed to decide equality
        # if kappa < formula we find it; we scan sizes 0..formula to find the minimum
        res = kappa(n, arcs, max_size=formula)
        if res is None:
            print(f"  kappa(T) > {formula} (no Lambda of size <= {formula} gives a kernel)")
            return alpha, formula, None
        size, Lam, N = res
        print(f"  kappa(T) = {size} with Lambda = {list(Lam)}; kernel of subdivided digraph N = {N}")
        # proof of minimality: no smaller Lambda works (done by scanning sizes in order)
        print(f"  formula equality holds: {size == formula}")
        return alpha, formula, size
    return alpha, formula, None


def main():
    print("CONTROL 1 (transitive tournament on 3 vertices; statement known to hold)")
    a1, f1, k1 = report("T3 transitive", 3, transitive3())
    print()
    print("CONTROL 2 (directed 3-cycle; statement known to hold)")
    a2, f2, k2 = report("C3 cyclic", 3, cyclic3())
    print()
    print("TEST: Paley tournament QR_7 on Z_7 (arc i->j iff j-i in {1,2,4} mod 7)")
    a, f, k = report("QR7 Paley", 7, paley7())
    print()
    # The statement is refuted if kappa != formula. kappa is exact when the
    # search found the minimum; sizes 0..f-1 were exhausted before reporting.
    refuted = (k is None) or (k != f)  # k None means kappa > formula
    print("statement value (formula) =", f, " computed kappa =", k)
    print("CONTROL: the same report function on the transitive 3-tournament and the directed 3-cycle, where the formula holds (alpha 1, formula 0, kappa 0 and alpha 2, formula 1, kappa 1)")
    if not ((a1, f1, k1) == (1, 0, 0) and (a2, f2, k2) == (2, 1, 1)):
        print("CONTROL FAILED: the function gave (alpha, formula, kappa) =", (a1, f1, k1), "on the transitive 3-tournament and", (a2, f2, k2), "on the directed 3-cycle (needed: (1, 0, 0) and (2, 1, 1))")
        raise SystemExit(1)
    print("CONTROL RESULT: statement holds on both controls ((alpha, formula, kappa) = %s and %s)" % ((a1, f1, k1), (a2, f2, k2)))
    if refuted:
        print("VERDICT: COUNTEREXAMPLE HOLDS")
    else:
        print("VERDICT: DOES NOT HOLD")


if __name__ == "__main__":
    main()

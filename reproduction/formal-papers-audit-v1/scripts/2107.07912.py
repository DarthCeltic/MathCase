# Independent check of the claimed counterexample to Ball-Dixon Theorem 1 (arXiv:2107.07912v1).
# Written from the corpus's definitions; none of the corpus's Lean code is run.
# OBJECT: `Papers.arxiv_2107_07912.decompCodeA` and `decompCodeB` (generators `decompGenMatrixA`, `decompGenMatrixB`; block matrices `blockGenA`, `blockGenB`;
#   coordinates `DecompCoord := Σ m : Fin 8, Fin (m.val + 1)`), in arxiv/2107.07912/Papers/arxiv_2107_07912/MainThmCounterexample.lean of
#   google-deepmind/formal-papers-2021 at 004978f6b3c53f11d0c073f7d55999ab54f90b82 (DecompCoord line 270, block matrices lines 587-593 over lines 331-340,
#   decomposable codes lines 595-611, equivalence theorem `isCodeEquivalent_decompCodeA_decompCodeB` line 622, `Fin 36` reindexing line 751).
# WEAKEST STEP: the search over equivalences is complete only through the reduction of a semilinear monomial map between two codes to an invertible 4x4 matrix M, a field automorphism beta
#   and a bijection of coordinates with scalars, so that M must carry the weighted multiset of projective column points of beta(G_A) onto that of G_B; this reduction is checked here only on the length-8 control.
import itertools
from collections import Counter
# F4 = {0,1,w,w^2} coded 0,1,2,3 ; addition is XOR on the 2-bit vectors, w = 2 (binary 10), w^2 = w+1 = 3
def add(a,b): return a^b
LOG={1:0,2:1,3:2}; EXP=[1,2,3]
def mul(a,b): return 0 if a==0 or b==0 else EXP[(LOG[a]+LOG[b])%3]
def frob(a): return mul(a,a)
W=2; W2=3
# The block matrices as the Lean source lists them (entries .zero .one .omega .omegaSq), then converted to the field coding above.
LEAN_ENTRY={"zero":0,"one":1,"omega":W,"omegaSq":W2}
LEAN_BLOCK_A=[["one","zero","one","one","zero","zero","zero","zero"],["zero","one","one","omega","zero","zero","zero","zero"],
              ["zero","zero","zero","zero","one","zero","one","one"],["zero","zero","zero","zero","zero","one","one","omega"]]
LEAN_BLOCK_B=[row[:] for row in LEAN_BLOCK_A]; LEAN_BLOCK_B[3][7]="omegaSq"   # blockGenB differs from blockGenA in this one entry
GA=[[LEAN_ENTRY[x] for x in row] for row in LEAN_BLOCK_A]
GB=[[LEAN_ENTRY[x] for x in row] for row in LEAN_BLOCK_B]
def cols(G): return [tuple(G[r][c] for r in range(4)) for c in range(len(G[0]))]
def repeat(G, mults):
    """Repeat column m of G mults[m] times, in order: the corpus's decomposition coordinates (fibre of size m+1 over column m)."""
    cs = cols(G)
    out = [[] for _ in range(4)]
    for m, k in enumerate(mults):
        for _ in range(k):
            for r in range(4): out[r].append(cs[m][r])
    return out
def code(G):
    n = len(G[0]); out = set()
    for msg in itertools.product(range(4), repeat=4):
        cw = [0]*n
        for r in range(4):
            for c in range(n): cw[c] = add(cw[c], mul(msg[r], G[r][c]))
        out.add(tuple(cw))
    return out
def minweight(C): return min(sum(1 for x in u if x) for u in C if any(u))

MULT36 = [m + 1 for m in range(8)]          # fibre sizes 1..8, total length 36
GA36 = repeat(GA, MULT36); GB36 = repeat(GB, MULT36)
A = code(GA36); B = code(GB36)
# Fingerprint of the object, from the Lean definitions: 4 rows (Fin 4), 8 blocks (Fin 8), fibre of size m+1 over block m, total length 36 (DecompCoord, decompCoordEquivFin),
# field of order 4, codes of dimension 4 (4^4 = 256 words), blockGenB differing from blockGenA in exactly the entry (3,7).
LEAN_FINGERPRINT = {"rows": 4, "blocks": 8, "fibre_sizes": [1, 2, 3, 4, 5, 6, 7, 8], "length": 36, "field_order": 4, "words": 256, "entries_differing": [(3, 7)]}
built = {"rows": len(GA36), "blocks": len(GA[0]), "fibre_sizes": list(MULT36), "length": len(GA36[0]), "field_order": 4, "words": len(A),
         "entries_differing": [(r, c) for r in range(4) for c in range(8) if GA[r][c] != GB[r][c]]}
if built != LEAN_FINGERPRINT or len(B) != 256 or len(set(map(tuple, zip(*GA)))) != 8:
    print("FINGERPRINT FAILED: the object built here is", built, "(with", len(B), "words in B), the Lean definitions give", LEAN_FINGERPRINT)
    raise SystemExit(1)
print("COMPUTED: FINGERPRINT: length", built["length"], ", dimension 4 (", built["words"], "words ), fibre sizes", built["fibre_sizes"], ", block matrices differ in entries", built["entries_differing"], ", all as in the Lean definitions")
print("COMPUTED: length", len(GA36[0]), "sizes", len(A), len(B), "A==B", A == B)
# (1) code equivalence in the corpus's sense: id on fibres 0..3, Frobenius on fibres 4..7 (symbol by symbol, each a permutation of F4 fixing 0)
fibre = [m for m, k in enumerate(MULT36) for _ in range(k)]
img = {tuple(x if fibre[i] < 4 else frob(x) for i, x in enumerate(u)) for u in A}
print("COMPUTED: symbolwise map sends A onto B:", img == B)
zero_col = any(all(x == 0 for x in col) for col in cols(GA36)) or any(all(x == 0 for x in col) for col in cols(GB36))
print("COMPUTED: min weight A,B:", minweight(A), minweight(B), "; zero columns:", zero_col)

# (2) Semilinear monomial equivalence, searched completely.  A map phi(c)_i = lam_i * beta(c_pi(i)) (pi a permutation of coordinates, lam_i nonzero scalars,
# beta in Aut(F4) = {id, Frobenius}) sends the code A = {m G_A} onto B = {m G_B} exactly when there is an invertible 4x4 matrix M over F4 with, for every coordinate i of B,
# column_i(G_B) = lam_i * M * beta(column_pi(i)(G_A)) (beta applied entrywise).  So M carries the multiset of projective points {beta(col)} of G_A, each with its
# multiplicity, onto the multiset of projective points of G_B.  Search: for each beta, choose images for four columns of G_A that form a basis (columns 0, 1, 4, 5,
# the unit vectors) among columns of G_B of the same multiplicity, choose the four scalars, which determines M; then require M to be invertible and to carry
# the whole multiset of A's points onto the multiset of B's points, multiplicities included.  Nothing about the order of the other columns is assumed.
def point(v):
    """Projective point of a nonzero vector over F4: the representative whose first nonzero entry is 1."""
    for a in v:
        if a: return tuple(mul(next(s for s in (1, 2, 3) if mul(s, a) == 1), x) for x in v)
    return None
def apply_M(M, v):  # M is a list of 4 columns; returns sum_j v_j * M_j
    out = [0]*4
    for j in range(4):
        for r in range(4): out[r] = add(out[r], mul(v[j], M[j][r]))
    return tuple(out)
def search(GA_, GB_, mults, basis=(0, 1, 4, 5)):
    """All (beta index, images of the basis columns, scalars, M) for which M carries A's weighted point multiset onto B's."""
    ca, cb = cols(GA_), cols(GB_)
    target = Counter()
    for j, c in enumerate(cb): target[point(c)] += mults[j]
    found = []
    for bi, beta in enumerate((lambda x: x, frob)):
        bca = [tuple(beta(x) for x in c) for c in ca]
        for tau in itertools.permutations(range(len(cb)), 4):
            if any(mults[tau[t]] != mults[basis[t]] for t in range(4)): continue
            for s in itertools.product((1, 2, 3), repeat=4):
                # M e_j = s_j * (column tau_j of G_B), where column basis[j] of beta(G_A) is the unit vector e_j
                M = [tuple(mul(s[t], x) for x in cb[tau[t]]) for t in range(4)]
                got = Counter()
                ok = True
                for j, c in enumerate(bca):
                    w = apply_M(M, c)
                    if not any(w): ok = False; break
                    got[point(w)] += mults[j]
                if ok and got == target: found.append((bi, tau, s, M))
    return found
def unit_ok(GA_, basis=(0, 1, 4, 5)):
    ca = cols(GA_)
    return all(ca[basis[t]] == tuple(1 if r == t else 0 for r in range(4)) for t in range(4))
assert unit_ok(GA)
found = search(GA, GB, MULT36)
print("COMPUTED: semilinear equivalences A to B at length 36, complete search:", len(found))
# sanity: the same search finds an equivalence from A to A (the identity)
found2 = search(GA, GA, MULT36)
print("COMPUTED: sanity (A to A) working maps:", len(found2))
# min distance >= 2 and no zero column are the theorem's hypotheses
hyp = minweight(A) >= 2 and minweight(B) >= 2 and not zero_col
holds = img == B and hyp and len(found) == 0 and len(found2) >= 1

# CONTROL: the same search on the 8 columns without repetition (all multiplicities 1); it must find a working map, and the map it finds must carry every codeword of A onto a codeword of B.
MULT8 = [1]*8
A8 = code(GA); B8 = code(GB)
c_found = search(GA, GB, MULT8)
def applies(code_from, code_to, GA_, GB_, hit):
    """Check a found (beta, tau, s, M) on codewords: apply M*beta to the columns, match each column of B to an unused image column up to a scalar, and compare the codes."""
    bi, tau, s, M = hit
    beta = (lambda x: x, frob)[bi]
    cols_img = [apply_M(M, tuple(beta(x) for x in c)) for c in cols(GA_)]
    used = set(); lam_perm = []
    for cbv in cols(GB_):
        for i, ci in enumerate(cols_img):
            if i in used: continue
            sc = next((t for t in (1, 2, 3) if tuple(mul(t, x) for x in ci) == cbv), None)
            if sc is not None: used.add(i); lam_perm.append((i, sc)); break
        else: return False
    img_codes = {tuple(mul(lam_perm[k][1], beta(u[lam_perm[k][0]])) for k in range(len(lam_perm))) for u in code_from}
    return img_codes == code_to
verified = bool(c_found) and applies(A8, B8, GA, GB, c_found[0])
# the explicit map on the 8 columns: swap coordinates 6 and 7 and scale coordinates 4 to 7 by (1,3,1,1), taking B onto A
pi = (0, 1, 3, 2); lam = (1, 3, 1, 1)
explicit = {tuple(list(u[:4]) + [mul(lam[i], u[4+pi[i]]) for i in range(4)]) for u in B8} == A8
print("ARGUED: the search is complete because a semilinear monomial map between the two codes is exactly an invertible 4x4 matrix M, a field automorphism beta and a coordinate bijection with scalars, so M must carry the weighted multiset of projective column points of beta(G_A) onto that of G_B (the reduction is argued in the header comments and checked only on the length-8 control below)")
print("CONTROL: the same search at length 8 (no repetition), where swapping coordinates 6 and 7 and scaling by (1,3,1,1) is a monomial equivalence B to A")
if not (c_found and verified and explicit):
    print("CONTROL FAILED: the search found", len(c_found), "equivalences at length 8; the found map verifies:", verified, "; the explicit map verifies:", explicit, "(needed: at least one, and both true)")
    raise SystemExit(1)
print("CONTROL RESULT: statement holds on the control (equivalences found at length 8:", len(c_found), "; the first carries A onto B codeword by codeword:", verified, "; the explicit swap-and-scale map B to A:", explicit, ")")
print("VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE" if holds else "VERDICT: DOES NOT HOLD")

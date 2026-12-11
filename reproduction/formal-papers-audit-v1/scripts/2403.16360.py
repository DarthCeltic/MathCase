# WEAKEST STEP: the action of A5 on the 6-cube {+1,-1}^6 is built by hand from the coset action of A5 on A5/D5 with the character chi of D5; if that construction is not a CAT(0) cube complex automorphism group in the paper's sense, the orbit sizes would not bear on the theorem. The structural checks below test the construction, not the paper's definition of a cube complex. The link from the computed orbit sizes to Main Theorem Part 1 is argued (see the ARGUED line), not computed.
import builtins as _builtins
import re as _re
_UNLABELLED = ('===', '---', 'CONTROL:', 'CONTROL RESULT:', 'CONTROL FAILED:', 'VERDICT:', 'ARGUED:', 'COMPUTED:', 'NOT CHECKED:', 'FINGERPRINT FAILED:', 'READING:')
_HEADER = _re.compile(r'^(#|TEST:|(?!PASS|FAIL)[A-Z][A-Z0-9-]{2,}[ ,]+[A-Z][A-Z0-9-]{2,})')
def print(*args, sep=' ', end=chr(10), **kw):
    """Lines are labelled COMPUTED by default. Lines that state a reading or an argument carry ARGUED: or READING: explicitly; section headers (all-caps titles, # lines, === and --- rules) and lines with another label (CONTROL, VERDICT, NOT CHECKED) are left unlabelled."""
    text = sep.join(str(a) for a in args)
    lines = [('COMPUTED: ' + ln) if ln.strip() and not ln.strip().startswith(_UNLABELLED) and not _HEADER.match(ln.strip()) else ln for ln in text.split(chr(10))]
    _builtins.print(chr(10).join(lines), end=end, **kw)

from itertools import permutations, product


def compose(p, q):
    # (p*q)(x) = p[q[x]]
    return tuple(p[q[x]] for x in range(5))


def perm_inverse(p):
    inv = [0] * 5
    for i, pi in enumerate(p):
        inv[pi] = i
    return tuple(inv)


def is_even(p):
    seen = [False] * 5
    sign = 1
    for i in range(5):
        if not seen[i]:
            length = 0
            j = i
            while not seen[j]:
                seen[j] = True
                j = p[j]
                length += 1
            if length % 2 == 0:
                sign = -sign
    return sign == 1


IDENT = tuple(range(5))
A5 = [p for p in permutations(range(5)) if is_even(p)]
print("COMPUTED:", "A5 order:", len(A5))

r = (1, 2, 3, 4, 0)
s = tuple((-x) % 5 for x in range(5))
print("COMPUTED:", "r =", r, " s =", s, " r even:", is_even(r), " s even:", is_even(s))

rot = []
x = IDENT
for _ in range(5):
    rot.append(x)
    x = compose(r, x)
rot_set = set(rot)

D5 = {IDENT}
frontier = [IDENT]
while frontier:
    new = []
    for h in frontier:
        for gen in (r, s):
            k = compose(gen, h)
            if k not in D5:
                D5.add(k)
                new.append(k)
    frontier = new
print("COMPUTED:", "D5 order:", len(D5), " rotation subgroup order:", len(rot_set))


def chi(h):
    return 1 if h in rot_set else -1


hom_ok = all(chi(compose(a, b)) == chi(a) * chi(b) for a in D5 for b in D5)
print("COMPUTED:", "chi is a homomorphism on D5:", hom_ok)

reps = []
coset_of = {}
for g in A5:
    if g in coset_of:
        continue
    j = len(reps)
    reps.append(g)
    for h in D5:
        coset_of[compose(g, h)] = j
print("COMPUTED:", "number of left cosets:", len(reps), " elements covered:", len(coset_of))
for i, t in enumerate(reps):
    print("t_%d =" % i, t)

sigma = {}
sign = {}
membership_ok = True
for g in A5:
    sg = []
    eg = []
    for ti in reps:
        y = compose(g, ti)
        j = coset_of[y]
        h = compose(perm_inverse(reps[j]), y)
        if h not in D5:
            membership_ok = False
        sg.append(j)
        eg.append(chi(h))
    sigma[g] = sg
    sign[g] = eg
print("COMPUTED:", "every g*t_i = t_j*h with h in D5:", membership_ok)
print("COMPUTED:", "every sigma_g is a permutation of 0..5:",
      all(sorted(sigma[g]) == list(range(6)) for g in A5))

vecs = [tuple(v) for v in product((1, -1), repeat=6)]


def act(g, v):
    out = [0] * 6
    for i in range(6):
        out[sigma[g][i]] = sign[g][i] * v[i]
    return tuple(out)


def dist(a, b):
    return sum(1 for x, y in zip(a, b) if x != y)


maps = {tuple(act(g, v) for v in vecs) for g in A5}
distinct_ok = len(maps) == 60
print("COMPUTED:", "the 60 maps on the 64 vectors pairwise distinct:", distinct_ok, " (count", len(maps), ")")

comp_fail = 0
for g1 in A5:
    for g2 in A5:
        g12 = compose(g1, g2)
        for v in vecs:
            if act(g12, v) != act(g1, act(g2, v)):
                comp_fail += 1
print("COMPUTED:", "composition (g1*g2).v == g1.(g2.v) failures:", comp_fail)

hamming_fail = 0
for g in A5:
    for v in vecs:
        for w in vecs:
            if dist(act(g, v), act(g, w)) != dist(v, w):
                hamming_fail += 1
print("COMPUTED:", "Hamming-distance preservation failures:", hamming_fail)

v0 = (1,) * 6
neg_v0 = (-1,) * 6
interval_ok = all(dist(v0, w) + dist(w, neg_v0) == 6 for w in vecs)
print("COMPUTED:", "interval check dist(v0,w)+dist(w,-v0)==6 for all w:", interval_ok, "(true in every Hamming cube, so it says nothing about the action; not used in the verdict)")

# Main Theorem Part 1 (LeConte.tex lines 147-149, as cited in the corpus note; its Lean form is `refute_main_theorem_part1` in FiniteOrbitCounterexample.lean of formal-papers-2024 at 8c34f76d):
# for a group acting faithfully by Hamming isometries on a finite-dimensional median cube set and preserving a Roller interval, there are a point x and N <= D with a FINITE orbit
# of size exactly 2^N.  An action on the 6-cube [0,1]^6 (D = 6, the whole cube being the preserved interval) with no orbit of size 2^N for any N therefore contradicts it.
orbits = {frozenset(act(g, v) for g in A5) for v in vecs}
orbit_sizes = sorted(len(o) for o in orbits)
print("COMPUTED:", "number of distinct orbits:", len(orbits))
print("COMPUTED:", "sorted orbit sizes:", orbit_sizes)
powers = {1, 2, 4, 8, 16, 32, 64}
bad = [sz for sz in orbit_sizes if sz in powers]
print("COMPUTED:", "orbit sizes in {1,2,4,8,16,32,64}:", bad)

all_checks = distinct_ok and comp_fail == 0 and hamming_fail == 0 and hom_ok and membership_ok
print("COMPUTED:", "all structural checks pass:", all_checks)
print("ARGUED: the 64 vectors are the points of the Roller compactification of the 6-cube, the 60 maps are distinct (a faithful action) and preserve Hamming distance, and the whole cube is a Roller interval preserved by every map; so Part 1 would give an orbit of size 2^N with N <= 6, and the orbit sizes above contain none (this link from the computation to the theorem is the corpus note's reading of the statement; it is not computed here)")
holds = all_checks and not bad


def power_of_two_orbit_sizes(G):
    """The script's orbit counter on the same vectors and the same action, for the group G (a list of elements of A5); returns the orbit sizes that are powers of two."""
    sizes = sorted(len({frozenset(act(g, v) for g in G)}.pop()) for v in vecs)
    return [sz for sz in sizes if sz in powers], sizes


# CONTROL: the same counter for the subgroup {identity, s} of order 2, acting through the same action.  A 2-group has only orbits of size 1 or 2, so the theorem's conclusion (an orbit of size 2^N) must be found.
c_group = [IDENT, s]
c_pow, c_sizes = power_of_two_orbit_sizes(c_group)
print("CONTROL: same orbit counter for the subgroup {identity, s} of order 2 acting through the same action, where an orbit of size 2^N must exist")
if not c_pow or any(sz not in (1, 2) for sz in c_sizes):
    print("CONTROL FAILED: the counter reported orbit sizes", sorted(set(c_sizes)), "for a group of order", len(c_group), "(needed: sizes in {1, 2} and at least one power of two)")
    raise SystemExit(1)
print("CONTROL RESULT: statement holds on the control (orbit sizes found:", sorted(set(c_sizes)), ", all powers of two)")
print("VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE" if holds else "VERDICT: DOES NOT HOLD")

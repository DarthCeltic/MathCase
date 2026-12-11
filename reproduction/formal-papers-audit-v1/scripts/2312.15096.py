#!/usr/bin/env python3
# rank02_check.py -- independent exact check of the claimed counterexample to Lemma 11 of
# arXiv:2312.15096v1 (Kostitsyna, Ophelders, Parada, Peters, Sonke, Speckmann,
# "Optimal In-Place Compaction of Sliding Cubes").  Python standard library only, integers only.
#
# =====================================================================================
# DEFINITIONS, AS READ FROM THE PAPER'S OWN TEXT (section / figure references are to v1)
# =====================================================================================
# [Sec.2 Preliminaries]
#  * Configuration C = finite subset of Z^3 (its elements are "cubes"); cubes are adjacent iff at unit
#    distance (6-neighbourhood); G_C = graph on C with these adjacencies.  A cell is a vertex of G_{Z^3}
#    not in C.
#  * STANDING ASSUMPTIONS (searched for 'always', 'assume', 'From now on', 'ease of exposition'):
#      S1 "We always require a configuration to remain connected, that is, G_C must be connected."  (Sec.2)
#      S2 "For ease of exposition we assume C consists of at least two cubes."                       (Sec.2)
#      S3 "We call a configuration C nonnegative if C subset N^3."  The algorithm works on nonnegative
#         configurations; "From now on, let C be an unfinished nonnegative configuration." (Sec.3, para 1)
#      S4 unfinished: a cube c=(x,y,z) is finished if {0..x}x{0..y}x{0..z} is completely in C; C is
#         finished if all its cubes are; unfinished = not finished.                                (Sec.2)
#      S5 (Sec.3, 'Handling low components') root R := low component containing (0,0,0) if (0,0,0) in C,
#         else an arbitrary low component.  (Here (0,0,0) is in C, so R is determined.)
#      S6 (Sec.3) the moves (a-g) are applied "in between"; Lemma 11's hypothesis is that NONE of the
#         moves (a-g) is available.
#  * Moves (Sec.1 + Sec.2, Fig.1): a move replaces one cube c in C by a cube c' not in C.  Consider a unit
#    4-cycle gamma of G_{Z^3}.  SLIDE: three cubes of gamma are in C, c' is the cube of gamma not in C,
#    and c is adjacent to c'.  CONVEX TRANSITION: gamma has exactly two cubes of C, they are adjacent,
#    c is one of them, c' is the vertex of gamma NOT adjacent to c (the opposite corner).  The slide /
#    convex transition is a move iff C\{c} is connected.  (Configuration stays connected: c' is adjacent
#    to a remaining cube.)
#  * Subpillar <x,y,zb..zt> = {x}x{y}x{zb..zt}; head (x,y,zt); support <x,y,zb..zt-1>.  Pillar = maximal
#    subpillar.  Two sets are adjacent if one has a cube adjacent to a cube of the other.  "Sides" of a
#    subpillar: (x+-1,y),(x,y+-1).  A set S is non-cut if G_{C\S} is connected or empty; a pillar is
#    non-cut iff it is a non-cut vertex of the pillar graph.                                  (Sec.2, Sec.3)
# [Sec.3 Algorithm]
#  * Potential of a cube: Pi_c = w_c (cx+2cy+4cz); w_c=5 if cz>1; 4 if cz=1; if cz=0: 3 if cy>1, 2 if cy=1,
#    1 if cy=cz=0.  Pi_C = sum over cubes.  (Sensitivity run below also uses the 'repaired' weights
#    (cx+3cy+9cz) mentioned in the corpus note, which is NOT the paper's.)
#  * Operations on a NON-CUT SUBPILLAR P=<x,y,zb..zt> and an adjacent pillar P'=<x',y',z'b..z't>
#    (Fig.2; each reduces Z_C = sum of z):
#      (a) if P' is a topmost adjacent pillar of P (on its side) and z't <= zt-2: the topmost cube of P
#          admits a convex transition (to (x',y',zt-1)).
#      (b) if z'b > zb and (x,y,z'b-1) is not a cut cube: slide (x,y,z'b-1) to (x',y',z'b-1), then slide
#          (x,y,z'b) to (x,y,z'b-1); if P is locked (head has no neighbour but the support) first
#          'unlock' by sliding the head (x,y,zt) to (x',y',zt).
#      (c) if (x,y,zb-1) not in C and z'b < zb: (after unlocking if necessary) slide (x,y,zb) to (x,y,zb-1).
#      (d) if (x,y,zb-1) not in C, P' is a bottommost adjacent pillar and zb=z'b>0: (after unlocking if
#          necessary) convex transition of (x,y,zb) to (x',y',z'b-1).
#      (e) pillar shove: P has at most one adjacent pillar on each side, there is an adjacent P' with
#          z'b>zb (take the lowest such), and a side (x'',y'')!=(x',y') with (x'',y'',zb) not in C; then the
#          subpillar <x,y,zb..z'b> admits a pillar shove: shove(C,Q,(x',y')) = (C\Q) u <x',y',zb..z'b-1>
#          u {(x,y,zb)}, which reduces Z_C by z'b-zb and takes O(|Q|) moves (Fig.3).
#      (f) any move of a cube of C_{>0} (z>0) that reduces the potential and gives a nonnegative config.
#      (g) the same as (f) but for a cube of a (non-root) clear low component L.
#  * Low / high components: components of G_{C_0} (cubes with z=0) / of G_{C_{>0}}.  Low-high graph LH_C:
#    contract those components; d = max distance from R in LH_C.                        (Sec.3, Fig.4)
#  * Clear component: low component L with C\L connected, L != R, and L adjacent to a non-cut pillar P of
#    C\L ("L is connected to a non-cut pillar P in C\L").  Such P is a clearing pillar.  (Sec.3, before
#    Lemma 10)
#  * N := the set of grid cells c neighbouring P with z=1 such that c lies within the bounding box of C
#    (Sec.3, before Lemma 11).  Lemma 11: if C admits no move of type (a-g), L clear, P its clearing
#    pillar, then the cells of N are either all present in C or all absent from C.
#
# =====================================================================================
# AMBIGUITIES (reading chosen / effect on verdict; all variants are executed below where possible)
# =====================================================================================
#  A1 'neighbouring P with z=1': read as the 4 horizontal neighbours (x+-1,y,1),(x,y+-1,1).  Variant: 8
#     neighbours (adds diagonals).  Run below ('nbhd 8').
#  A2 'bounding box of C': read as the axis-parallel box spanned by the cubes of C ('cbox').  Variant: the
#     box [0,max x]x[0,max y]x[0,max z] from the origin ('obox').  Both run below.
#  A3 [length bound for the search below: as read from Sec.3 and Fig.2 of the paper, the longest literal operation among (a)-(d)
#     is (b) with unlocking, i.e. unlock + two slides = 3 moves ((a) is 1 move, (c) and (d) are at most 2); the page number is not recorded here]
#     (a-d) are stated informally ('topmost adjacent pillar' on a side or overall; 'not a cut cube';
#     unlocking).  To be safe the script ALSO tests a strictly larger family: every sequence of <=3 valid
#     moves of cubes originating from any non-cut subpillar that lowers Z_C.  If that family is empty,
#     (a)-(d) are inadmissible under every reading.
#  A4 (e): the shove itself is drawn only in Fig.3 (not extractable as text).  The script checks the
#     PRINTED premises and that the shove result is collision-free, connected, nonnegative, Z-lowering;
#     it does not simulate the O(|P|)-move realisation, except in control (e) (BFS).  If the premises
#     fail, (e) is inadmissible whatever the realisation, so the main verdict does not depend on it.
#  A5 (f)/(g) 'reduces the potential': checked with the paper's weights; sensitivity with repaired
#     weights, with Z_C and with the plain coordinate sum, and the full list of valid moves is printed.
#  A6 R when (0,0,0) not in C is 'arbitrary': not needed here ((0,0,0) is in the configuration).
#  A7 'clearing pillar' is any non-cut pillar of C\L adjacent to L; the lemma is tested for each.
# =====================================================================================

import builtins as _builtins
import re as _re
_UNLABELLED = ('===', '---', 'CONTROL:', 'CONTROL RESULT:', 'CONTROL FAILED:', 'VERDICT:', 'ARGUED:', 'COMPUTED:', 'NOT CHECKED:', 'FINGERPRINT FAILED:', 'READING:')
_HEADER = _re.compile(r'^(#|TEST:|(?!PASS|FAIL)[A-Z][A-Z0-9-]{2,}[ ,]+[A-Z][A-Z0-9-]{2,})')
def print(*args, sep=' ', end=chr(10), **kw):
    """Lines are labelled COMPUTED by default. Lines that state a reading or an argument carry ARGUED: or READING: explicitly; section headers (all-caps titles, # lines, === and --- rules) and lines with another label (CONTROL, VERDICT, NOT CHECKED) are left unlabelled."""
    text = sep.join(str(a) for a in args)
    lines = [('COMPUTED: ' + ln) if ln.strip() and not ln.strip().startswith(_UNLABELLED) and not _HEADER.match(ln.strip()) else ln for ln in text.split(chr(10))]
    _builtins.print(chr(10).join(lines), end=end, **kw)

from collections import deque

DIRS = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
HDIRS = DIRS[:4]


def padd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def nbrs(c):
    return [padd(c, d) for d in DIRS]


def components(S):
    S = set(S)
    seen = set()
    comps = []
    for s in sorted(S):
        if s in seen:
            continue
        comp = {s}
        seen.add(s)
        dq = deque([s])
        while dq:
            u = dq.popleft()
            for v in nbrs(u):
                if v in S and v not in seen:
                    seen.add(v)
                    comp.add(v)
                    dq.append(v)
        comps.append(frozenset(comp))
    return comps


def connected(S):
    return len(S) > 0 and len(components(S)) == 1


def noncut_set(C, S):
    """S is non-cut iff G_{C\\S} is connected or empty (paper, Sec. 3 'Local Z reduction')."""
    rest = set(C) - set(S)
    return len(rest) == 0 or connected(rest)


# ---- potential (paper, Sec. 3 first paragraph; repeated in 'Running time') ----
def weight(c):
    x, y, z = c
    if z > 1:
        return 5
    if z == 1:
        return 4
    if y > 1:
        return 3
    if y == 1:
        return 2
    return 1


def pot_cube(c):
    x, y, z = c
    return weight(c) * (x + 2 * y + 4 * z)


def pot(C):
    return sum(pot_cube(c) for c in C)


def zsum(C):
    return sum(c[2] for c in C)


def nonneg(S):
    return all(min(c) >= 0 for c in S)


def is_finished_cube(C, c):
    x, y, z = c
    for a in range(x + 1):
        for b in range(y + 1):
            for d in range(z + 1):
                if (a, b, d) not in C:
                    return False
    return True


def is_finished(C):
    return all(is_finished_cube(C, c) for c in C)


# ---- moves (paper, Sec. 1 and Sec. 2, Figure 1) ----
def geometric_moves(C):
    """All (kind, c, c', gamma) where gamma is a unit 4-cycle satisfying the slide / convex
    transition pattern; connectivity of C\\{c} is NOT yet checked."""
    C = set(C)
    out = []
    for c in sorted(C):
        for i in range(3):
            for j in range(i + 1, 3):
                for si in (1, -1):
                    for sj in (1, -1):
                        ei = [0, 0, 0]
                        ei[i] = si
                        ej = [0, 0, 0]
                        ej[j] = sj
                        A = padd(c, tuple(ei))
                        B = padd(c, tuple(ej))
                        E = padd(A, tuple(ej))
                        inA, inB, inE = A in C, B in C, E in C
                        g = (c, A, E, B)
                        # slide: three cubes of gamma in C, c' the one not in C, c adjacent to c'
                        if inA and inE and not inB:
                            out.append(("slide", c, B, g))
                        if inB and inE and not inA:
                            out.append(("slide", c, A, g))
                        # convex: exactly two cubes of gamma in C, adjacent; c one of them;
                        # c' the vertex of gamma not adjacent to c (= E)
                        if inA and not inB and not inE:
                            out.append(("convex", c, E, g))
                        if inB and not inA and not inE:
                            out.append(("convex", c, E, g))
    return out


def move_ok(C, c, cp):
    """c -> c' is a pattern-valid move AND C\\{c} connected (the paper's rule)."""
    C = set(C)
    if c not in C or cp in C:
        return False
    pat = any(m[1] == c and m[2] == cp for m in geometric_moves(C))
    if not pat:
        return False
    return connected(C - {c})


def valid_moves(C):
    C = set(C)
    seen = set()
    res = []
    for kind, c, cp, g in geometric_moves(C):
        if (c, cp) in seen:
            continue
        if connected(C - {c}):
            seen.add((c, cp))
            res.append((kind, c, cp))
    return res


def apply_move(C, c, cp):
    return (set(C) - {c}) | {cp}


# ---- pillars (paper, Sec. 2) ----
def pillars(S):
    cols = {}
    for (x, y, z) in S:
        cols.setdefault((x, y), []).append(z)
    res = []
    for (x, y), zs in cols.items():
        zs.sort()
        start = prev = zs[0]
        for z in zs[1:]:
            if z == prev + 1:
                prev = z
            else:
                res.append((x, y, start, prev))
                start = prev = z
        res.append((x, y, start, prev))
    return sorted(res)


def cells_of(p):
    x, y, zb, zt = p
    return {(x, y, z) for z in range(zb, zt + 1)}


def subpillars(S):
    for (x, y, zb, zt) in pillars(S):
        for a in range(zb, zt + 1):
            for b in range(a, zt + 1):
                yield (x, y, a, b)


def adj_sets(S1, S2):
    S2 = set(S2)
    return any(v in S2 for u in S1 for v in nbrs(u))


def adjacent_pillars_on_side(C, P, side):
    """Pillars of C in column `side` having a cube adjacent to a cube of subpillar P."""
    x, y, zb, zt = P
    res = []
    for q in pillars(C):
        if (q[0], q[1]) == side and not (q[3] < zb or q[2] > zt):
            res.append(q)
    return res


def sides_of(P):
    x, y = P[0], P[1]
    return [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]


# ---- low / high components, root, clear components ----
def low_high(C):
    C0 = {c for c in C if c[2] == 0}
    Cp = {c for c in C if c[2] > 0}
    return components(C0), components(Cp)


def root_component(C, lows):
    if (0, 0, 0) in C:
        for L in lows:
            if (0, 0, 0) in L:
                return L
    return None  # arbitrary otherwise


def lh_distances(C, lows, highs, R):
    comps = list(lows) + list(highs)
    idx = {}
    for k, S in enumerate(comps):
        for c in S:
            idx[c] = k
    adj = {k: set() for k in range(len(comps))}
    for c in C:
        for v in nbrs(c):
            if v in C and idx[v] != idx[c]:
                adj[idx[c]].add(idx[v])
    r = comps.index(R)
    dist = {r: 0}
    dq = deque([r])
    while dq:
        u = dq.popleft()
        for v in adj[u]:
            if v not in dist:
                dist[v] = dist[u] + 1
                dq.append(v)
    return comps, dist


def clear_components(C, lows, R):
    """[(L, [clearing pillars])] : C\\L connected, L != R, L adjacent to a non-cut pillar of C\\L."""
    res = []
    for L in lows:
        if L == R:
            continue
        rest = set(C) - set(L)
        if not rest or not connected(rest):
            continue
        cps = []
        for p in pillars(rest):
            if adj_sets(L, cells_of(p)) and noncut_set(rest, cells_of(p)):
                cps.append(p)
        if cps:
            res.append((L, cps))
    return res


def N_set(C, P, box="cbox", nbhd=4):
    x, y, zb, zt = P
    xs = [c[0] for c in C]
    ys = [c[1] for c in C]
    zs = [c[2] for c in C]
    if box == "cbox":
        lo = (min(xs), min(ys), min(zs))
    else:  # 'origin box'
        lo = (0, 0, 0)
    hi = (max(xs), max(ys), max(zs))
    offs = list(HDIRS)
    if nbhd == 8:
        offs += [(1, 1, 0), (1, -1, 0), (-1, 1, 0), (-1, -1, 0)]
    cells = []
    for d in offs:
        c = (x + d[0], y + d[1], 1)
        if all(lo[k] <= c[k] <= hi[k] for k in range(3)):
            cells.append(c)
    return cells


# ---- (a)-(d): literal operations + a deliberately larger 'superset' test ----
def lit_unlock_options(C, P, Pp):
    """Unlocking move of the paper: slide head (x,y,zt) to (x',y',zt)."""
    x, y, zb, zt = P
    xp, yp = Pp[0], Pp[1]
    return ((x, y, zt), (xp, yp, zt))


def try_seq(C, seq):
    """Apply a list of (c, c') moves, each must be a valid move; return final config or None."""
    cur = set(C)
    for c, cp in seq:
        if not move_ok(cur, c, cp):
            return None
        cur = apply_move(cur, c, cp)
    return cur


def lit_a(C, P, Pp, side):
    x, y, zb, zt = P
    xp, yp, zbp, ztp = Pp
    adj = adjacent_pillars_on_side(C, P, side)
    top = max(adj, key=lambda q: q[2])
    if not (Pp == top and ztp <= zt - 2):
        return None, False
    seq = [((x, y, zt), (xp, yp, zt - 1))]
    fin = try_seq(C, seq)
    return seq, (fin is not None and zsum(fin) < zsum(C) and nonneg(fin))


def lit_b(C, P, Pp):
    x, y, zb, zt = P
    xp, yp, zbp, ztp = Pp
    if not (zbp > zb):
        return None, False
    s1 = ((x, y, zbp - 1), (xp, yp, zbp - 1))
    s2 = ((x, y, zbp), (x, y, zbp - 1))
    un = ((x, y, zt), (xp, yp, zt))
    for seq in ([s1, s2], [un, s1, s2], [s1, un, s2]):
        fin = try_seq(C, seq)
        if fin is not None and zsum(fin) < zsum(C) and nonneg(fin):
            return seq, True
    return [s1, s2], False


def lit_c(C, P, Pp):
    x, y, zb, zt = P
    xp, yp, zbp, ztp = Pp
    if not ((x, y, zb - 1) not in C and zbp < zb):
        return None, False
    s = ((x, y, zb), (x, y, zb - 1))
    un = ((x, y, zt), (xp, yp, zt))
    for seq in ([s], [un, s]):
        fin = try_seq(C, seq)
        if fin is not None and zsum(fin) < zsum(C) and nonneg(fin):
            return seq, True
    return [s], False


def lit_d(C, P, Pp, side):
    x, y, zb, zt = P
    xp, yp, zbp, ztp = Pp
    adj = adjacent_pillars_on_side(C, P, side)
    bot = min(adj, key=lambda q: q[2])
    if not ((x, y, zb - 1) not in C and Pp == bot and zb == zbp and zb > 0):
        return None, False
    s = ((x, y, zb), (xp, yp, zbp - 1))
    un = ((x, y, zt), (xp, yp, zt))
    for seq in ([s], [un, s]):
        fin = try_seq(C, seq)
        if fin is not None and zsum(fin) < zsum(C) and nonneg(fin):
            return seq, True
    return [s], False


def superset_abcd(C, maxlen=3):
    """For every non-cut subpillar P: every sequence of <=3 valid moves of cubes that originate
    from P, with all intermediate and final configurations nonnegative, ending with smaller Z_C.
    This contains every instance of (a)-(d) under any reading of their side conditions."""
    C = set(C)
    z0 = zsum(C)
    nsub = 0
    ncut = 0
    nseq = 0
    found = []
    for P in subpillars(C):
        nsub += 1
        if not noncut_set(C, cells_of(P)):
            ncut += 1
            continue
        stack = [(frozenset(C), frozenset(cells_of(P)), [])]
        while stack:
            cur, pset, seq = stack.pop()
            if len(seq) >= maxlen:
                continue
            for kind, c, cp in valid_moves(cur):
                if c not in pset:
                    continue
                if min(cp) < 0:
                    continue
                nxt = frozenset(apply_move(cur, c, cp))
                nseq += 1
                nseq_ = seq + [(c, cp)]
                if zsum(nxt) < z0:
                    found.append((P, nseq_))
                stack.append((nxt, frozenset((set(pset) - {c}) | {cp}), nseq_))
    return dict(subpillars=nsub, cut_subpillars=ncut, noncut=nsub - ncut, sequences=nseq, found=found)


# ---- (e): printed premises + collision/connectivity/Z check on the shove result ----
def check_e(C):
    C = set(C)
    cand = 0
    prem = 0
    adm = []
    for P in subpillars(C):
        if not noncut_set(C, cells_of(P)):
            continue
        cand += 1
        x, y, zb, zt = P
        per_side = {s: adjacent_pillars_on_side(C, P, s) for s in sides_of(P)}
        if any(len(v) > 1 for v in per_side.values()):
            continue
        higher = [(q, s) for s, v in per_side.items() for q in v if q[2] > zb]
        if not higher:
            continue
        q, s1 = min(higher, key=lambda t: t[0][2])
        other = [s for s in sides_of(P) if s != s1 and (s[0], s[1], zb) not in C]
        if not other:
            continue
        prem += 1
        zq = q[2]  # z'_b ; the shoved subpillar is <x,y,zb..z'_b>
        Q = (x, y, zb, zq)
        sup = {(s1[0], s1[1], z) for z in range(zb, zq)}
        collision = any(c in C for c in sup)
        res = (C - cells_of(Q)) | sup | {(x, y, zb)}
        ok = (not collision) and connected(res) and nonneg(res) and zsum(res) < zsum(C) \
            and (s1[0], s1[1], zq) in C
        if ok:
            adm.append((P, Q, s1))
    return dict(candidates=cand, premises=prem, admissible=adm)


# ---------------------------------------------------------------------------------------
# Analysis of one configuration
# ---------------------------------------------------------------------------------------
def analyse(C, pot_fn=None):
    C = set(C)
    if pot_fn is None:
        pot_fn = pot_cube
    r = {}
    r["std"] = dict(connected=connected(C), at_least_two=len(C) >= 2, nonneg=nonneg(C),
                    unfinished=not is_finished(C))
    std_ok = all(r["std"].values())
    r["std_ok"] = std_ok
    lows, highs = low_high(C)
    R = root_component(C, lows)
    r["origin_in_C"] = (0, 0, 0) in C
    if R is None and lows:
        R = lows[0]  # arbitrary root (paper: 'pick R to be an arbitrary low component')
    comps, dist = lh_distances(C, lows, highs, R) if R is not None else ([], {})
    r["lows"] = lows
    r["highs"] = highs
    r["R"] = R
    r["d"] = max(dist.values()) if dist else None
    clears = clear_components(C, lows, R) if R is not None else []
    r["clears"] = clears
    clear_cubes = set()
    for L, _ in clears:
        clear_cubes |= set(L)

    # (a)-(d) literal
    cnt = dict(a_pairs=0, a_pre=0, a_adm=0, b_pairs=0, b_pre=0, b_adm=0,
               c_pairs=0, c_pre=0, c_adm=0, d_pairs=0, d_pre=0, d_adm=0)
    adm_lit = []
    for P in subpillars(C):
        if not noncut_set(C, cells_of(P)):
            continue
        for s in sides_of(P):
            for Pp in adjacent_pillars_on_side(C, P, s):
                x, y, zb, zt = P
                zbp, ztp = Pp[2], Pp[3]
                # (a)
                cnt["a_pairs"] += 1
                seq, ok = lit_a(C, P, Pp, s)
                if seq is not None:
                    cnt["a_pre"] += 1
                if ok:
                    cnt["a_adm"] += 1
                    adm_lit.append(("a", P, Pp, seq))
                # (b)
                cnt["b_pairs"] += 1
                seq, ok = lit_b(C, P, Pp)
                if seq is not None:
                    cnt["b_pre"] += 1
                if ok:
                    cnt["b_adm"] += 1
                    adm_lit.append(("b", P, Pp, seq))
                # (c)
                cnt["c_pairs"] += 1
                seq, ok = lit_c(C, P, Pp)
                if seq is not None:
                    cnt["c_pre"] += 1
                if ok:
                    cnt["c_adm"] += 1
                    adm_lit.append(("c", P, Pp, seq))
                # (d)
                cnt["d_pairs"] += 1
                seq, ok = lit_d(C, P, Pp, s)
                if seq is not None:
                    cnt["d_pre"] += 1
                if ok:
                    cnt["d_adm"] += 1
                    adm_lit.append(("d", P, Pp, seq))
    r["abcd_counts"] = cnt
    r["abcd_literal"] = adm_lit
    r["abcd_superset"] = superset_abcd(C)
    r["e"] = check_e(C)

    # (f) and (g): enumerate every pattern-valid candidate move, then apply the rules
    gm = geometric_moves(C)
    f_cand = [m for m in gm if m[1][2] > 0]
    g_cand = [m for m in gm if m[1] in clear_cubes]
    all_cand = gm

    def classify(cands):
        tested = len(cands)
        conn = 0
        nn = 0
        adm = []
        for kind, c, cp, g in cands:
            if not connected(C - {c}):
                continue
            conn += 1
            if min(cp) < 0:
                continue
            nn += 1
            if pot_fn(cp) < pot_fn(c):
                adm.append((kind, c, cp))
        return dict(tested=tested, connected_ok=conn, nonneg_ok=nn, admissible=sorted(set(adm)))

    r["f"] = classify(f_cand)
    r["g"] = classify(g_cand)
    r["any_cube"] = classify(all_cand)
    r["valid_moves"] = valid_moves(C)
    r["any_move_admissible"] = bool(
        r["abcd_literal"] or r["abcd_superset"]["found"] or r["e"]["admissible"]
        or r["f"]["admissible"] or r["g"]["admissible"])

    # Lemma 11 data
    lem = []
    for L, cps in clears:
        for P in cps:
            row = dict(L=L, P=P)
            for box in ("cbox", "obox"):
                for nb in (4, 8):
                    Ns = N_set(C, P, box, nb)
                    occ = [c for c in Ns if c in C]
                    emp = [c for c in Ns if c not in C]
                    row[(box, nb)] = (Ns, occ, emp, (len(occ) == 0 or len(emp) == 0))
            lem.append(row)
    r["lemma"] = lem
    return r


def fmt(cells):
    return "[" + ", ".join("(%d,%d,%d)" % c for c in sorted(cells)) + "]"



# =====================================================================================
# MAIN
# =====================================================================================
REPAIRED = lambda c: weight(c) * (c[0] + 3 * c[1] + 9 * c[2])

# 12-cube path, listed from the far end of L to the origin (constructed here; the corpus note names
# the shape, P=<2,1,1,1>, but gives no coordinates).
CONFIG12 = [(3, 0, 0), (2, 0, 0), (2, 1, 0), (2, 1, 1), (2, 2, 1), (2, 3, 1),
            (2, 3, 0), (1, 3, 0), (0, 3, 0), (0, 2, 0), (0, 1, 0), (0, 0, 0)]
# control (ii): same L, clearing pillar of height 2
CONTROL_TALL = [(3, 0, 0), (2, 0, 0), (2, 1, 0), (2, 1, 1), (2, 1, 2), (2, 2, 2),
                (1, 2, 2), (0, 2, 2), (0, 2, 1), (0, 2, 0), (0, 1, 0), (0, 0, 0)]
# controls (i): small configurations on which a move of the given type must be found
CONTROLS = {
    "a": [(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 1, 2)],
    "b": [(0, 0, 0), (0, 0, 1), (0, 1, 1)],
    "c": [(0, 0, 0), (0, 0, 1), (0, 1, 1)],
    "d": [(0, 0, 1), (0, 1, 1)],
    "e": [(0, 0, 0), (0, 0, 1), (0, 1, 1)],
    "f": [(0, 0, 1), (0, 0, 2)],
    "g": [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 2, 0), (0, 2, 1)],
}


def bfs_reach(C, target, maxdepth):
    C = frozenset(C)
    target = frozenset(target)
    seen = {C: None}
    frontier = [C]
    for depth in range(maxdepth):
        nxt = []
        for S in frontier:
            for kind, c, cp in valid_moves(S):
                if min(cp) < 0:
                    continue
                T = frozenset(apply_move(S, c, cp))
                if T in seen:
                    continue
                seen[T] = (S, (c, cp))
                if T == target:
                    path = []
                    cur = T
                    while seen[cur] is not None:
                        prev, mv = seen[cur]
                        path.append(mv)
                        cur = prev
                    return list(reversed(path))
                nxt.append(T)
        frontier = nxt
    return None


def show_analysis(name, C, r, detail=True):
    print("---- %s: %d cubes ----" % (name, len(C)))
    print("cubes:", fmt(C))
    print("[standing assumptions]", " ".join("%s=%s" % (k, v) for k, v in r["std"].items()),
          "| origin in C:", r["origin_in_C"])
    print("[low comps]", [fmt(L) for L in r["lows"]])
    print("[high comps]", [fmt(H) for H in r["highs"]])
    print("[root R]", fmt(r["R"]) if r["R"] else None, " [LH distance d] =", r["d"])
    cnt = r["abcd_counts"]
    sp = r["abcd_superset"]
    print("[(a)-(d) literal] (non-cut subpillar P, adjacent pillar P') pairs tested per type:",
          "a=%d b=%d c=%d d=%d" % (cnt["a_pairs"], cnt["b_pairs"], cnt["c_pairs"], cnt["d_pairs"]))
    print("    printed preconditions satisfied: a=%d b=%d c=%d d=%d ;  admissible (valid move sequence, Z drops): "
          "a=%d b=%d c=%d d=%d" % (cnt["a_pre"], cnt["b_pre"], cnt["c_pre"], cnt["d_pre"],
                                   cnt["a_adm"], cnt["b_adm"], cnt["c_adm"], cnt["d_adm"]))
    print("[(a)-(d) superset] subpillars=%d (cut=%d, non-cut=%d); move sequences (<=3 valid moves of cubes of a "
          "non-cut subpillar) enumerated=%d; Z-lowering sequences found=%d"
          % (sp["subpillars"], sp["cut_subpillars"], sp["noncut"], sp["sequences"], len(sp["found"])))
    e = r["e"]
    print("[(e)] non-cut subpillars tested=%d; printed premises satisfied=%d; admissible shoves=%d"
          % (e["candidates"], e["premises"], len(e["admissible"])))
    for key, lab in (("f", "(f) moves of cubes with z>0"), ("g", "(g) moves of cubes of clear low comps"),
                     ("any_cube", "[all cubes, any type]")):
        x = r[key]
        print("[%s] pattern-valid candidate moves (c,gamma)=%d; C\\{c} connected=%d; target nonneg=%d; "
              "potential-reducing admissible=%d %s"
              % (lab, x["tested"], x["connected_ok"], x["nonneg_ok"], len(x["admissible"]),
                 x["admissible"] if x["admissible"] else ""))
    print("[valid moves of the configuration, with Delta Pi(paper) / Delta Pi(repaired 1,3,9) / Delta Z / Delta(x+y+z)]")
    if not r["valid_moves"]:
        print("    (none)")
    for kind, c, cp in r["valid_moves"]:
        ok = min(cp) >= 0
        if ok:
            print("    %-6s %s -> %s : %+d / %+d / %+d / %+d" % (kind, c, cp, pot_cube(cp) - pot_cube(c),
                  REPAIRED(cp) - REPAIRED(c), cp[2] - c[2], sum(cp) - sum(c)))
        else:
            print("    %-6s %s -> %s : result not nonnegative" % (kind, c, cp))
    print("[clear low components and clearing pillars]")
    if not r["clears"]:
        print("    none")
    for L, cps in r["clears"]:
        print("    L=%s  clearing pillars=%s" % (fmt(L), cps))
    for row in r["lemma"]:
        P = row["P"]
        print("    Lemma-11 test for L=%s, P=<%d,%d,%d..%d> (height %d):" % (fmt(row["L"]), P[0], P[1], P[2], P[3], P[3] - P[2] + 1))
        for box in ("cbox", "obox"):
            for nb in (4, 8):
                Ns, occ, emp, allsame = row[(box, nb)]
                print("      box=%s nbhd=%d : N=%s  OCCUPIED=%s  EMPTY=%s  -> %s"
                      % (box, nb, fmt(Ns), fmt(occ), fmt(emp), "all-or-nothing (lemma OK)" if allsame else "MIXED (lemma violated)"))


def hyps_met(r):
    return r["std_ok"] and (not r["any_move_admissible"]) and bool(r["clears"]) and (r["d"] is not None and r["d"] >= 2)


def main():
    print("=" * 100)
    print("MAIN CONFIGURATION (12-cube path)")
    print("=" * 100)
    C = set(CONFIG12)
    assert len(C) == 12 and len(CONFIG12) == 12
    # it really is a path: consecutive cubes adjacent, no other adjacencies (induced path)
    path_ok = all(sum(1 for v in nbrs(c) if v in C) == (1 if i in (0, 11) else 2) for i, c in enumerate(CONFIG12)) and \
        all(CONFIG12[i + 1] in nbrs(CONFIG12[i]) for i in range(11))
    print("induced simple path (every cube has 2 neighbours, ends have 1):", path_ok)
    r = analyse(C)
    show_analysis("main", C, r)
    r_rep = analyse(C, pot_fn=REPAIRED)
    print("[sensitivity: repaired potential] f admissible=%d, g admissible=%d, any-move admissible=%s"
          % (len(r_rep["f"]["admissible"]), len(r_rep["g"]["admissible"]), r_rep["any_move_admissible"]))
    print("[summary] admits any of (a)-(g)? ->", r["any_move_admissible"])
    mixed_all = []
    for row in r["lemma"]:
        for key in (("cbox", 4), ("cbox", 8), ("obox", 4), ("obox", 8)):
            mixed_all.append(not row[key][3])
    mixed_main = any(not row[("cbox", 4)][3] for row in r["lemma"])
    target_P = [row["P"] for row in r["lemma"]]
    print("[summary] clearing pillar(s) derived from definitions:", target_P)
    print("[summary] N mixed under (cbox,4) for some clearing pillar:", mixed_main,
          "; mixed under all four reading combinations:", all(mixed_all) and len(mixed_all) > 0)
    main_hyps = hyps_met(r)
    main_verdict = main_hyps and mixed_main

    print()
    print("=" * 100)
    print("CONTROL (i): each move type (a)-(g) is found on a small configuration (so 'no moves' is not a code artefact)")
    print("=" * 100)
    ctl_ok = True
    for t in "abcdefg":
        Cc = set(CONTROLS[t])
        rc = analyse(Cc)
        if t in "abcd":
            hits = [h for h in rc["abcd_literal"] if h[0] == t]
            ok = bool(hits)
            ex = hits[0][1:] if hits else None
        elif t == "e":
            hits = rc["e"]["admissible"]
            ok = bool(hits)
            ex = hits[0] if hits else None
        else:
            hits = rc[t]["admissible"]
            ok = bool(hits)
            ex = hits[0] if hits else None
        print("type (%s): config %s std_ok=%s -> admissible move found: %s" % (t, fmt(Cc), rc["std_ok"], ok))
        print("          example:", ex)
        if t == "e" and ok:
            P, Q, s1 = ex
            x, y, zb, zt = P
            zq = Q[3]
            sup = {(s1[0], s1[1], z) for z in range(zb, zq)}
            target = (Cc - cells_of(Q)) | sup | {(x, y, zb)}
            path = bfs_reach(Cc, target, 8)
            print("          shove result %s reached by explicit valid nonnegative moves: %s" % (fmt(target), path))
            ok = ok and path is not None
        if t in "abcd" and ok:
            # confirm a literal sequence by replaying it
            seq = hits[0][3]
            fin = try_seq(Cc, seq)
            print("          replayed sequence %s -> Z_C %d -> %d" % (seq, zsum(Cc), zsum(fin)))
        ctl_ok = ctl_ok and ok and rc["std_ok"]
    print("CONTROL (i) PASSED:", ctl_ok)

    print()
    print("=" * 100)
    print("CONTROL (ii): clearing pillar of height >= 2, hypotheses met, lemma conclusion holds")
    print("=" * 100)
    Ct = set(CONTROL_TALL)
    rt = analyse(Ct)
    show_analysis("control-tall", Ct, rt)
    tall_rows = [row for row in rt["lemma"] if row["P"][3] - row["P"][2] + 1 >= 2]
    ctl2 = hyps_met(rt) and bool(tall_rows) and all(row[("cbox", 4)][3] and row[("obox", 4)][3]
                                                      and row[("cbox", 4)][0] != [] for row in tall_rows)
    print("CONTROL (ii) PASSED (hypotheses met, height>=2 clearing pillar, N all-or-nothing and nonempty):", ctl2)

    print()
    print("main: standing assumptions met =", r["std_ok"], "| no move of type (a)-(g) =", not r["any_move_admissible"],
          "| clear component with clearing pillar exists =", bool(r["clears"]), "| d >=2 =", r["d"] is not None and r["d"] >= 2,
          "| N mixed =", mixed_main, "| controls passed =", ctl_ok and ctl2)
    print("CONTROL: the same analysis on small configurations that admit each move type (a)-(g) (control i) and on a configuration with a clearing pillar of height >= 2 where the lemma conclusion holds (control ii)")
    if not (ctl_ok and ctl2):
        print("CONTROL FAILED: control (i) gave", ctl_ok, "and control (ii) gave", ctl2, "(needed: both True)")
        raise SystemExit(1)
    print("CONTROL RESULT: statement holds on the controls (all move types (a)-(g) found on their small configurations: %s; lemma conclusion holds with a tall clearing pillar: %s)" % (ctl_ok, ctl2))
    print("VERDICT: COUNTEREXAMPLE HOLDS" if main_verdict else "VERDICT: DOES NOT HOLD")


if __name__ == "__main__":
    main()

"""Rank 09 check: arXiv:2406.07878v1 (Kehagias, Gkyzis, Karakoulakis, Kyprianidis),
"A Game Theoretic Analysis of the Three-Gambler Ruin Game".

Claims tested (paper, Section 4.3):
  Proposition 4.6: for every p, K, gamma, the discounted game eGamma3(p,K,gamma)
                   has a DETERMINISTIC stationary Nash equilibrium.
  Corollary 4.7:   for every p, K, Gamma3(p,K) has a DETERMINISTIC stationary NE.

Model taken from Section 2-4 of the paper (not from the Lean corpus):
  states (s1,s2,s3), s1+s2+s3=K, s_n>=0. Terminal: (K,0,0),(0,K,0),(0,0,K).
  Each round a player Pn is chosen uniformly among alive players {n: s_n>0}.
  Pn chooses an opponent Pm with s_m>0 (stationary choice x_n(s)); Pn wins one
  unit from Pm with probability p_nm, loses one with probability 1-p_nm, where
  p12=p1, p21=1-p1, p23=p2, p32=1-p2, p31=p3, p13=1-p3.
  Payoff Q_n = probability that Pn ends with all K.
  Discounted version (eGamma3): terminal states are absorbed after payoff q_n(s)=1
  for the winner; equivalently V_n(s) = gamma * sum_s' P(s,s') V_n(s') for
  nonterminal s and V_n(w) = [w is Pn's terminal state] for terminal w.
  gamma = 1 gives Gamma3 (undiscounted).

Method: exact Fraction linear algebra. Every deterministic stationary profile
is enumerated; a profile is a Nash equilibrium only if no player has a profitable
unilateral change at any single interior state, from any starting state. A
profitable single-state change refutes the profile (pure deviations are enough
to refute it). Controls are run first and the script aborts if one fails.

Not checked: deviations that are mixed or that change several states at once
(not needed to refute a profile, but needed to certify an NE); the Proposition
for other (p,K,gamma) values.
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

from fractions import Fraction as F
from itertools import product
import sys

NP = 3  # players are indices 0,1,2 for P1,P2,P3


def make_pw(p1, p2, p3):
    # PW[(n,m)] = probability that player n wins one unit from player m
    return {
        (0, 1): p1, (1, 0): 1 - p1,
        (1, 2): p2, (2, 1): 1 - p2,
        (2, 0): p3, (0, 2): 1 - p3,
    }


def states(K):
    return [(a, b, K - a - b) for a in range(K + 1) for b in range(K + 1 - a)]


def is_terminal(s, K):
    return max(s) == K


def is_interior(s):
    return all(x > 0 for x in s)


def slots(K):
    # each (player, interior state) pair is one stationary choice
    return [(n, s) for s in states(K) if is_interior(s) for n in range(NP)]


def options(slot, K):
    n, s = slot
    alive = [m for m in range(NP) if s[m] > 0]
    return [m for m in alive if m != n]


def transitions(s, profile, PW):
    """Return dict s' -> probability for one round from state s."""
    alive = [n for n in range(NP) if s[n] > 0]
    out = {}
    for n in alive:
        pr = F(1, len(alive))
        if len(alive) == NP:
            m = profile[(n, s)]
        else:
            m = [x for x in alive if x != n][0]
        w = PW[(n, m)]
        win = list(s); win[n] += 1; win[m] -= 1
        lose = list(s); lose[n] -= 1; lose[m] += 1
        for t, q in ((tuple(win), pr * w), (tuple(lose), pr * (1 - w))):
            out[t] = out.get(t, F(0)) + q
    return out


def solve_linear(A, B):
    """Solve A X = B exactly (Gauss-Jordan over Fractions). B is list of columns."""
    n = len(A)
    M = [row[:] + [B[c][i] for c in range(len(B))] for i, row in enumerate(A)]
    for col in range(n):
        piv = next((r for r in range(col, n) if M[r][col] != 0), None)
        if piv is None:
            raise ValueError("singular system")
        M[col], M[piv] = M[piv], M[col]
        pv = M[col][col]
        M[col] = [x / pv for x in M[col]]
        for r in range(n):
            if r != col and M[r][col] != 0:
                f = M[r][col]
                M[r] = [a - f * b for a, b in zip(M[r], M[col])]
    return [[M[i][n + c] for i in range(n)] for c in range(len(B))]


def values(K, PW, profile, gamma):
    """Return V[n][s] for all states s and players n."""
    S = states(K)
    term = [s for s in S if is_terminal(s, K)]
    nonterm = [s for s in S if not is_terminal(s, K)]
    idx = {s: i for i, s in enumerate(nonterm)}
    N = len(nonterm)
    A = [[F(0)] * N for _ in range(N)]
    B = [[F(0)] * N for _ in range(NP)]
    for s in nonterm:
        i = idx[s]
        A[i][i] += 1
        for t, q in transitions(s, profile, PW).items():
            if is_terminal(t, K):
                winner = t.index(K)
                B[winner][i] += gamma * q
            else:
                A[i][idx[t]] -= gamma * q
    cols = solve_linear(A, B)
    V = [dict() for _ in range(NP)]
    for n in range(NP):
        for s in nonterm:
            V[n][s] = cols[n][idx[s]]
        for w in term:
            V[n][w] = F(1) if w[n] == K else F(0)
    return V


def all_profiles(K):
    sl = slots(K)
    for bits in product((0, 1), repeat=len(sl)):
        prof = {}
        for slot, b in zip(sl, bits):
            opts = options(slot, K)
            prof[slot] = opts[b]
        yield prof


def is_pure_ne(K, PW, prof, gamma, base=None):
    """Return (True, None) if no single-slot pure deviation is profitable at any
    start state; else (False, witness)."""
    if base is None:
        base = values(K, PW, prof, gamma)
    for slot in slots(K):
        n, _ = slot
        cur = prof[slot]
        for alt in options(slot, K):
            if alt == cur:
                continue
            dev = dict(prof); dev[slot] = alt
            V2 = values(K, PW, dev, gamma)
            for s0 in states(K):
                if V2[n][s0] > base[n][s0]:
                    return False, (slot, alt, s0, V2[n][s0] - base[n][s0])
    return True, None


def bad_starts(K, PW, prof, gamma, base=None):
    """Set of start states s0 from which some single-slot pure deviation is
    strictly profitable for the deviating player (no early exit)."""
    if base is None:
        base = values(K, PW, prof, gamma)
    bad = set()
    for slot in slots(K):
        n, _ = slot
        for alt in options(slot, K):
            if alt == prof[slot]:
                continue
            dev = dict(prof); dev[slot] = alt
            V2 = values(K, PW, dev, gamma)
            for s0 in states(K):
                if V2[n][s0] > base[n][s0]:
                    bad.add(s0)
    return bad


def fmt_prof(prof, K):
    return " ".join(f"P{n+1}@{s}->P{m+1}" for (n, s), m in sorted(prof.items()))


def controls():
    p1, p2, p3 = F(1, 2), F(3, 4), F(1, 8)
    PW = make_pw(p1, p2, p3)
    # Control A: transition builder vs paper eq. (5) at boundary state (2,1,0)
    K3 = 3
    prof3 = {(n, (1, 1, 1)): None for n in range(NP)}
    prof3 = {}
    for slot in slots(K3):
        prof3[slot] = options(slot, K3)[0]
    tr = transitions((2, 1, 0), prof3, PW)
    print("CONTROL A transitions from (2,1,0):", {k: str(v) for k, v in sorted(tr.items())})
    assert tr == {(3, 0, 0): p1, (1, 2, 0): 1 - p1}, "transition builder disagrees with paper eq (5)"
    # Control B: K=3 boundary values vs closed forms printed in the paper (Section 3)
    V = values(K3, PW, prof3, F(1))
    v210 = V[0][(2, 1, 0)]
    v120 = V[0][(1, 2, 0)]
    print("CONTROL B V1(2,1,0) =", v210, " paper p1/(1-p1+p1^2) =", p1 / (1 - p1 + p1 ** 2))
    print("CONTROL B V1(1,2,0) =", v120, " paper p1^2/(1-p1+p1^2) =", p1 ** 2 / (1 - p1 + p1 ** 2))
    assert v210 == p1 / (1 - p1 + p1 ** 2)
    assert v120 == p1 ** 2 / (1 - p1 + p1 ** 2)
    # Control C: win probabilities sum to 1 at every state (game ends with a winner)
    for K in (3, 4):
        PWk = PW
        prof = next(all_profiles(K))
        Vk = values(K, PWk, prof, F(1))
        for s in states(K):
            tot = sum(Vk[n][s] for n in range(NP))
            assert tot == 1, ("win probabilities do not sum to 1", K, s, tot)
    print("CONTROL C win probabilities sum to 1 at every state for K=3,4: ok")
    # Control D: K=3 known to hold (Lean corpus and paper Section 3): pure NE exists.
    ne3 = []
    for prof in all_profiles(K3):
        ok, _ = is_pure_ne(K3, PW, prof, F(1))
        if ok:
            ne3.append(prof)
    print("CONTROL D K=3 pure stationary NE count for Gamma3 at p=(1/2,3/4,1/8):", len(ne3))
    for prof in ne3:
        print("   NE:", fmt_prof(prof, K3))
    assert len(ne3) >= 1, "control D failed: no pure NE found for K=3"
    return PW


def main():
    p1, p2, p3 = F(1, 2), F(3, 4), F(1, 8)
    PW = controls()
    K = 4
    print()
    print(f"TEST K={K}, p=(p1,p2,p3)=({p1},{p2},{p3}); interior states:",
          [s for s in states(K) if is_interior(s)])
    print("number of stationary pure profiles:", 2 ** len(slots(K)))
    # gamma=1 is Corollary 4.7 (Gamma3). gamma<1 close to 1 is Proposition 4.6
    # (the paper quantifies over all gamma in (0,1); the Lean counterexample
    # needs gamma close to 1). gamma=9/10 is shown for information only.
    refuted = {}
    for gamma in (F(1), F(999, 1000), F(99, 100), F(9, 10)):
        n_ne = 0
        n_total = 0
        examples = []
        for prof in all_profiles(K):
            n_total += 1
            ok, wit = is_pure_ne(K, PW, prof, gamma)
            if ok:
                n_ne += 1
            elif len(examples) < 2:
                examples.append((fmt_prof(prof, K), wit))
        label = "Gamma3 (gamma=1)" if gamma == 1 else f"eGamma3 (gamma={gamma})"
        print(f"{label}: profiles={n_total} pure stationary NE={n_ne} profiles with a profitable unilateral deviation={n_total - n_ne}")
        for desc, (slot, alt, s0, gain) in examples:
            print(f"   example refuted profile: {desc}")
            print(f"      profitable deviation: player P{slot[0]+1} at {slot[1]} switches to P{alt+1}; start {s0}; gain {gain} (exact)")
        refuted[gamma] = (n_ne == 0)
    print()
    # Start-state breakdown for gamma=1 (Corollary 4.7, Gamma3).
    # Paper eq. (13) fixes a generic s(0) with "for all n, all sigma_n"; eq. (14)
    # (Prop. 4.6) has "for all s0 in S". Both readings are reported below.
    print()
    print("START-STATE BREAKDOWN, gamma=1 (Gamma3)")
    interior = [s for s in states(K) if is_interior(s)]
    surv_each = {s: 0 for s in interior}
    surv_all_three = 0
    surv_all_states = 0
    for prof in all_profiles(K):
        base = values(K, PW, prof, F(1))
        bad = bad_starts(K, PW, prof, F(1), base)
        for s in interior:
            if s not in bad:
                surv_each[s] += 1
        if not any(s in bad for s in interior):
            surv_all_three += 1
        if not bad:
            surv_all_states += 1
    for s in interior:
        print(f"  start {s}: profiles with NO profitable single-state deviation measured from this start only = {surv_each[s]} of 512")
    print(f"  profiles with NO profitable deviation from ANY of the three interior starts = {surv_all_three} of 512")
    print(f"  profiles with NO profitable deviation from ANY state in S (paper eq. 14 with s0 in S) = {surv_all_states} of 512")
    for s in interior:
        if surv_each[s] > 0:
            print(f"  fixed-start reading (eq. 13) at start {s}: {surv_each[s]} candidate profiles survive from this start; the fixed-start claim is NOT refuted at this start by single-state deviations")
        else:
            print(f"  fixed-start reading (eq. 13) at start {s}: no profile survives; the fixed-start claim is refuted at this start")
    # Verdict for the flagged statements: Corollary 4.7 (gamma=1) and
    # Proposition 4.6 at the two gamma values 999/1000 and 99/100 both fail.
    holds = refuted[F(1)] and refuted[F(999, 1000)] and refuted[F(99, 100)]
    print("Corollary 4.7 (gamma=1) refuted:", refuted[F(1)])
    print("Proposition 4.6 refuted at gamma=99/100:", refuted[F(99, 100)],
          "; at gamma=999/1000:", refuted[F(999, 1000)],
          "; at gamma=9/10 (information only):", refuted[F(9, 10)])
    refuted_starts = [s0 for s0 in interior if surv_each[s0] == 0]
    surviving_starts = [(s0, surv_each[s0]) for s0 in interior if surv_each[s0] > 0]
    print("READING: the verdict is for 'for all s0 in S' (paper eq. 14 form), where " + str(surv_all_states) + " of 512 profiles have no profitable deviation from any state. Under the fixed-start reading of eq. (13) the claim is refuted at the start(s) " + str(refuted_starts) + "; from the start(s) " + str([str(a) + ' with ' + str(b) + ' surviving profiles' for a, b in surviving_starts]) + " this check does not refute it. So the verdict holds under both readings if the fixed-start claim is meant for every start, and not otherwise.")
    if holds:
        print("VERDICT: COUNTEREXAMPLE HOLDS")
    else:
        print("VERDICT: DOES NOT HOLD")
    sys.stdout.flush()


if __name__ == "__main__":
    main()

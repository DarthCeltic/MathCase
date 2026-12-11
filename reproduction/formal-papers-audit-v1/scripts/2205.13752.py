# Independent check of Lemma 2 of arXiv:2205.13752v1: "A connected Lyndon-word representable graph with N vertices
# must have two adjacent vertices whose degree sum is N."  Definition 1: vertices 1..N, edge {i,j} when i<j and w_i < w_j.
# WEAKEST STEP: the graph is built from Definition 1 as read here (edge when i<j and w_i < w_j, letters ordered a<b<c); a different reading of the order or of 'representable' would change which words count, and only the alphabet {a,b,c} is enumerated.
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
def graph(w):
    N=len(w); return N,{(i,j) for i in range(N) for j in range(i+1,N) if w[i]<w[j]}
def connected(N,E):
    adj={i:set() for i in range(N)}
    for i,j in E: adj[i].add(j); adj[j].add(i)
    seen={0}; st=[0]
    while st:
        for v in adj[st.pop()]:
            if v not in seen: seen.add(v); st.append(v)
    return len(seen)==N
def lemma2_holds(N,E):
    deg=[sum(1 for e in E if v in e) for v in range(N)]
    return any(deg[i]+deg[j]==N for i,j in E)
N,E=graph("abc"); deg=[sum(1 for e in E if v in e) for v in range(N)]
print("word abc: edges",sorted((i+1,j+1) for i,j in E),"degrees",deg,"connected",connected(N,E),"Lemma 2 holds:",lemma2_holds(N,E))
results={}
for L in range(3,8):
    conn=bad=0; first=None
    for w in itertools.product("abc",repeat=L):
        N,E=graph(w)
        if connected(N,E):
            conn+=1
            if not lemma2_holds(N,E):
                bad+=1; first=first or "".join(w)
    print("length",L,": connected words",conn,", violating Lemma 2:",bad,", first:",first)
    results[L]=(conn,bad)
# the same enumeration finds Lemma 2 holding on most connected words (control built into the counts above)
holds = (not lemma2_holds(*graph("abc"))) and all(results[L][1] > 0 for L in results) and all(results[L][0] > results[L][1] for L in results)
print("VERDICT: COUNTEREXAMPLE HOLDS" if holds else "VERDICT: DOES NOT HOLD")

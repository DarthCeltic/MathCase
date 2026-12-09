"""arXiv:2205.13752v1, Lemma 2: a Lyndon-word representable graph, checked independently.

Paper: arXiv:2205.13752, version 1 (the version read).
Statement checked: Lemma 2 says a connected Lyndon-word representable graph with N vertices must
have two adjacent vertices whose degree sum is N. By Definition 1 the graph of a word w has
vertices 1..N and an edge {i,j} when i<j and w_i < w_j. The check takes the word abc (its graph is
the triangle on 3 vertices, connected, every degree 2, every adjacent degree sum 4, not 3), then
counts, for every word of length 3 to 7 over {a,b,c}, how many connected graphs violate the lemma.
Provenance: found by DeepMind's Formal Papers corpus; confirmed here by an independent check.

Replay: python -I -B reproduction/flagged-paper-checks-v1/check_arxiv_2205_13752_lyndon.py
Exit status: 0 when the check reproduces the finding, 1 on any mismatch. Standard library only.
This is a check of one stated instance in one arXiv version; it says nothing about later versions.
"""
import itertools
import sys


def graph(w):
    N = len(w)
    return N, {(i, j) for i in range(N) for j in range(i + 1, N) if w[i] < w[j]}


def connected(N, E):
    adj = {i: set() for i in range(N)}
    for i, j in E:
        adj[i].add(j)
        adj[j].add(i)
    seen = {0}
    st = [0]
    while st:
        for v in adj[st.pop()]:
            if v not in seen:
                seen.add(v)
                st.append(v)
    return len(seen) == N


def lemma2_holds(N, E):
    deg = [sum(1 for e in E if v in e) for v in range(N)]
    return any(deg[i] + deg[j] == N for i, j in E)


N, E = graph("abc")
deg = [sum(1 for e in E if v in e) for v in range(N)]
abc_connected = connected(N, E)
abc_holds = lemma2_holds(N, E)
print("word abc: edges", sorted((i + 1, j + 1) for i, j in E), "degrees", deg, "connected", abc_connected, "Lemma 2 holds:", abc_holds)
counts = {}
for L in range(3, 8):
    conn = bad = 0
    first = None
    for w in itertools.product("abc", repeat=L):
        N, E = graph(w)
        if connected(N, E):
            conn += 1
            if not lemma2_holds(N, E):
                bad += 1
                first = first or "".join(w)
    counts[L] = (conn, bad, first)
    print("length", L, ": connected words", conn, ", violating Lemma 2:", bad, ", first:", first)

EXPECTED = {3: (9, 1, "abc"), 4: (28, 3, "aabc"), 5: (88, 8, "aaabc"), 6: (276, 25, "aaaabc"), 7: (860, 99, "aaaaabc")}
reproduced = abc_connected and not abc_holds and counts == EXPECTED
print("REPRODUCED: the triangle of abc violates Lemma 2, and so do the counted words" if reproduced else "MISMATCH: the check did not reproduce the finding")
sys.exit(0 if reproduced else 1)

"""Check the four-vertex count formulas on explicit cubic triangle-free graphs."""
from collections import Counter
from itertools import combinations, product
import json
from math import comb


def prism(m):
    return {tuple(sorted((u + layer*m, (u+1) % m + layer*m)))
            for u, layer in product(range(m), range(2))} | {(u, u+m) for u in range(m)}


def heawood(start):
    return {(start+i, start+7+(i+offset) % 7)
            for i, offset in product(range(7), (0, 1, 3))}


def connect(left, right, left_edge, right_edge):
    a, b = left_edge
    c, d = right_edge
    return (left - {left_edge}) | (right - {right_edge}) | {
        tuple(sorted((a, c))), tuple(sorted((b, d)))}


def induced_histogram(n, edges):
    adjacency = [0]*n
    for a,b in edges:
        adjacency[a] |= 1<<b
        adjacency[b] |= 1<<a
    if any(rows.bit_count()!=3 for rows in adjacency):
        raise ValueError("Graph is not cubic")
    if any(adjacency[a] & adjacency[b] for a,b in edges):
        raise ValueError("Graph contains a triangle")
    seen={0}
    todo=[0]
    for a in todo:
        for b in range(n):
            if adjacency[a] & (1<<b) and b not in seen:
                seen.add(b)
                todo.append(b)
    if len(seen)!=n:
        raise ValueError("Graph is disconnected")
    bins=Counter()
    for a,b,c,d in combinations(range(n),4):
        ab=(1<<a)|(1<<b)
        cd=(1<<c)|(1<<d)
        twice=(adjacency[a] & (ab|cd)).bit_count()
        twice+=(adjacency[b] & (ab|cd)).bit_count()
        twice+=(adjacency[c] & (ab|cd)).bit_count()
        twice+=(adjacency[d] & (ab|cd)).bit_count()
        bins[twice//2]+=1
    common_pairs=0
    for a,b in combinations(range(n),2):
        common_pairs+=comb((adjacency[a]&adjacency[b]).bit_count(),2)
    if common_pairs!=2*bins[4]:
        raise ValueError("Independent common-neighbor four-cycle check disagrees")
    return [bins[j] for j in range(5)]


def check_case(name,n,edges,expected_q):
    a=induced_histogram(n,edges)
    q=a[4]
    b2=3*n*(n-4)+comb(3*n//2,2)
    if (q!=expected_q or a[3]!=7*n-4*q
            or a[2]!=b2-3*(7*n-4*q)-6*q
            or a[2]*8!=33*n*n-270*n+48*q):
        raise ValueError(f"Count formula mismatch: {name}")
    margins=[a[j-1]*a[j+1]-a[j]**2 for j in range(1,4)]
    if 8*margins[-1]!=(33*q-392)*n*n+178*q*n-80*q*q:
        raise ValueError("Margin formula mismatch")
    return {"graph":name,"vertices":n,"four_cycles":q,
            "induced_edges_0_through_4":a,"margins_j_1_through_3":margins}


def main():
    first=connect(prism(12),heawood(24),(0,1),(24,34))
    second=connect(first,heawood(38),(25,35),(38,48))
    sharp=connect(second,heawood(52),(39,49),(52,62))
    cases=[check_case("hexagonal prism",12,prism(6),6),
           check_case("twelve-sided prism",24,prism(12),12),
           check_case("prism joined to three Heawood graphs",66,sharp,11)]
    if cases[1]["margins_j_1_through_3"][-1]<=0 or any(
            value>0 for value in cases[2]["margins_j_1_through_3"]):
        raise ValueError("Threshold demonstration disagrees")
    print(json.dumps({"status":"PASS_EXACT_FOUR_CYCLE_COUNT_CHECK","rows":cases},indent=2))


if __name__=="__main__":
    main()

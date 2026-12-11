# Independent check: does T*sl(2,R) carry a 2-symplectic structure in the sense of arXiv:2302.09660v1 (Section 2)?
# Definition used (paper, p.2-3): g of dimension n(k+1), a subalgebra h of dimension nk, 2-forms theta_1..theta_k with
# (i) joint kernel {0}, (ii) each theta_i a 2-cocycle, (iii) theta_i(h,h)=0.  Here k=2, n=2, dim g=6, dim h=4.
# Written from the paper's definitions and the witness described in the corpus README; no corpus code used.
# WEAKEST STEP: the bracket of T*sl(2,R) and the subalgebra h are written from the paper's definitions by hand (coadjoint action as [x,alpha] = -alpha o ad_x); if the paper's sign or basis convention differs, the cocycle and rank tests would be run on a different algebra. The control only shows the rank test rejects a pair with a joint kernel.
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
import itertools
# basis order: e1,e2,e3,e1*,e2*,e3*   (indices 0..5)
# sl(2,R): [e3,e1]=2e1, [e3,e2]=-2e2, [e1,e2]=e3   (paper, p.10)
def vec(d):
    v=[F(0)]*6
    for k,c in d.items(): v[k]=F(c)
    return v
sl={(2,0):{0:2},(2,1):{1:-2},(0,1):{2:1}}
def br_sl(i,j):
    if i==j: return vec({})
    if (i,j) in sl: return vec(sl[(i,j)])
    return [-x for x in vec(sl[(j,i)])]
def br_basis(a,b):
    if a<3 and b<3: return br_sl(a,b)
    if a>=3 and b>=3: return vec({})            # g* abelian
    if a<3 and b>=3:                              # [x,alpha] = -alpha o ad_x  (coadjoint action)
        out=[F(0)]*6
        for y in range(3):
            out[3+y] = -br_sl(a,y)[b-3]           # (-alpha([x,y])) is the coefficient on y*
        return out
    return [-x for x in br_basis(b,a)]
def br(u,v):
    out=[F(0)]*6
    for a in range(6):
        if u[a]==0: continue
        for b in range(6):
            if v[b]==0: continue
            w=br_basis(a,b)
            for k in range(6): out[k]+=u[a]*v[b]*w[k]
    return out
E=[vec({i:1}) for i in range(6)]
# Jacobi on all basis triples
jac=all(all(x==0 for x in [p+q+r for p,q,r in zip(br(E[a],br(E[b],E[c])),br(E[b],br(E[c],E[a])),br(E[c],br(E[a],E[b])))])
        for a,b,c in itertools.product(range(6),repeat=3))
print("Jacobi identity on T*sl(2,R):",jac)
print("[e1,e1*] =",[int(x) for x in br(E[0],E[3])],"(paper's own proof uses [e1,e1*]=2e3*)")
# invariant metric <x+a, y+b> = a(y)+b(x) is ad-invariant: <[u,v],w> + <v,[u,w]> = 0
def met(u,v): return sum(u[i]*v[3+i]+u[3+i]*v[i] for i in range(3))
print("metric ad-invariant:",all(met(br(E[a],E[b]),E[c])+met(E[b],br(E[a],E[c]))==0 for a,b,c in itertools.product(range(6),repeat=3)))
H=[0,2,4,5]   # h = span{e1,e3,e2*,e3*}
closed=all(all(br(E[a],E[b])[k]==0 for k in range(6) if k not in H) for a in H for b in H)
print("h = span{e1,e3,e2*,e3*} closed under bracket:",closed)
xi1=vec({2:1,3:1})   # functional: coefficient of e3 plus coefficient of e1*
xi2=vec({1:1,5:1})   # functional: coefficient of e2 plus coefficient of e3*
def theta(xi): return [[sum(x*y for x,y in zip(xi,br(E[a],E[b]))) for b in range(6)] for a in range(6)]
T1,T2=theta(xi1),theta(xi2)
def cocycle(T,n=6,brf=None,Eb=None):
    brf=brf or br; Eb=Eb or E
    def t(u,v): return sum(u[a]*v[b]*T[a][b] for a in range(n) for b in range(n))
    return all(t(brf(Eb[a],Eb[b]),Eb[c])+t(brf(Eb[b],Eb[c]),Eb[a])+t(brf(Eb[c],Eb[a]),Eb[b])==0 for a,b,c in itertools.product(range(n),repeat=3))
print("theta1, theta2 skew:",all(T[a][b]==-T[b][a] for T in (T1,T2) for a in range(6) for b in range(6)))
print("theta1, theta2 are 2-cocycles:",cocycle(T1),cocycle(T2))
print("theta_i(h,h)=0:",all(T[a][b]==0 for T in (T1,T2) for a in H for b in H))
def rank(M):
    M=[r[:] for r in M]; rk=0
    for c in range(len(M[0])):
        p=next((r for r in range(rk,len(M)) if M[r][c]!=0),None)
        if p is None: continue
        M[rk],M[p]=M[p],M[rk]
        for r in range(len(M)):
            if r!=rk and M[r][c]!=0:
                f=M[r][c]/M[rk][c]; M[r]=[x-f*y for x,y in zip(M[r],M[rk])]
        rk+=1
    return rk
print("rank theta1, theta2, stacked:",rank(T1),rank(T2),rank(T1+T2),"(joint kernel is {0} iff stacked rank = 6)")
def k_symplectic_tests(n,brf,Eb,Hb,Ts):
    """The three conditions of the definition for 2-forms Ts on a Lie algebra of dimension n (bracket brf, basis Eb) and the subalgebra spanned by basis indices Hb:
    each theta a 2-cocycle, theta(h,h)=0 for every theta, and joint kernel {0} (stacked rank n). Returns (cocycles, isotropic, rank)."""
    return (all(cocycle(T,n,brf,Eb) for T in Ts), all(T[a][b]==0 for T in Ts for a in Hb for b in Hb), rank([row for T in Ts for row in T]))
def is_two_symplectic(x1,x2):
    """The three conditions for the pair of functionals (x1,x2) on T*sl(2,R), h = span{e1,e3,e2*,e3*}; returns (all three hold, stacked rank)."""
    Ta,Tb=theta(x1),theta(x2)
    c,i,rk=k_symplectic_tests(6,br,E,H,[Ta,Tb])
    return c and i and rk==6, rk
witness_ok,_=is_two_symplectic(xi1,xi2)
# CONTROL: the same rank test on a pair with a nonzero joint kernel: xi2 replaced by xi1.  Both forms are cocycles vanishing on h, but the stacked rank is that of theta1 alone, below 6, so the test must reject it.
c_ok,c_rank=is_two_symplectic(xi1,xi1)
print("CONTROL: same conditions on the pair (xi1, xi1), whose two 2-forms share a nonzero joint kernel and so must not be a 2-symplectic structure")
if c_ok or c_rank>=6:
    print("CONTROL FAILED: on the pair (xi1, xi1) the conditions gave accepted =",c_ok,"with stacked rank",c_rank,"(needed: rejected, and rank below 6)")
    raise SystemExit(1)
print("CONTROL RESULT: statement holds on the control (the pair (xi1, xi1) is rejected: stacked rank",c_rank,"< 6)")
# CONTROL (accepting): the paper's own Example 2 (arXiv:2302.09660v1, p.4; main.tex lines 379-384): sl(2,R) with [e3,e1]=2e1, [e3,e2]=-2e2, [e1,e2]=e3, the 2-forms
# theta1 = e3* ^ e2* + b e1* ^ e2* and theta2 = e1* ^ e2*, which the paper states to be a 2-symplectic structure.  The paper prints the subalgebra as "h0 = span{h, g}", names that are not in
# its declared basis; the subalgebra used here is span{e1,e3}, on which both forms vanish.  Here b = 1.
def brs(u,v):  # bracket of sl(2,R) on coordinate vectors of length 3 in the basis e1,e2,e3
    out=[F(0)]*3
    for a in range(3):
        for b_ in range(3):
            if u[a]!=0 and v[b_]!=0:
                w=br_sl(a,b_)
                for k in range(3): out[k]+=u[a]*v[b_]*w[k]
    return out
Es=[[F(1) if i==j else F(0) for j in range(3)] for i in range(3)]
def wedge(i,j,c=1):  # the 2-form c * e_i* ^ e_j* as a matrix
    T=[[F(0)]*3 for _ in range(3)]
    T[i][j]=F(c); T[j][i]=F(-c)
    return T
def plus(A_,B_): return [[x+y for x,y in zip(r_,q_)] for r_,q_ in zip(A_,B_)]
b_par=1
S1=plus(wedge(2,1),wedge(0,1,b_par))   # e3* ^ e2* + b e1* ^ e2*
S2=wedge(0,1)                          # e1* ^ e2*
acc_forms=[S1,S2]
a_coc,a_iso,a_rank=k_symplectic_tests(3,brs,Es,[0,2],acc_forms)
print("CONTROL: the same three tests (2-cocycle, vanishing on h, joint kernel {0}) on sl(2,R) with the forms and the subalgebra span{e1,e3} of the paper's Example 2 (b = 1), a 2-symplectic structure by the paper's own statement")
if not (a_coc and a_iso and a_rank==3):
    print("CONTROL FAILED: on the paper's Example 2 the tests gave cocycles =",a_coc,", isotropic on h =",a_iso,", stacked rank =",a_rank,"(needed: both true, and rank 3)")
    raise SystemExit(1)
print("CONTROL RESULT: statement holds on the control (both forms are 2-cocycles:",a_coc,"; both vanish on span{e1,e3}:",a_iso,"; stacked rank",a_rank,"= 3, so the joint kernel is {0})")
base_ok=jac and closed and all(met(br(E[a],E[b]),E[c])+met(E[b],br(E[a],E[c]))==0 for a,b,c in itertools.product(range(6),repeat=3))
print("VERDICT: COUNTEREXAMPLE HOLDS" if witness_ok and base_ok else "VERDICT: DOES NOT HOLD")

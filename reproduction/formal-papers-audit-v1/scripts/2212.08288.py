# Independent check of Proposition 3.1 of arXiv:2212.08288v1 on T = [[0,0,64],[1,0,0],[0,4,0]], alpha=1/16, beta=64.
# Paper's definition (p.3): 0 <= alpha <= 1 <= beta and alpha^2 |T|^2 <= |T*|^2 <= beta^2 |T|^2.
# Claim: (|T|+|T*|)/2 <= min{alpha^(-1/2), beta^(1/2)} (|T| # |T*|).   Exact rational arithmetic; all matrices come out diagonal.
# WEAKEST STEP: only this one instance is checked (3x3, T*T and TT* diagonal with perfect-square entries); the geometric mean A # B = A^(1/2) (A^(-1/2) B A^(-1/2))^(1/2) A^(1/2) is computed from that definition by exact matrix products and exact positive square roots of diagonal matrices, and X = A # B is then confirmed to satisfy X A^(-1) X = B.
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
import math
def analyse(T,a,b,say):
    """Run the whole check on T with parameters a=alpha, b=beta.  Returns (hypotheses hold, LHS<=RHS in every diagonal entry, LHS diagonal, RHS diagonal)."""
    def mm(A,B): return [[sum(F(A[i][k])*F(B[k][j]) for k in range(3)) for j in range(3)] for i in range(3)]
    Tt=[[T[j][i] for j in range(3)] for i in range(3)]
    TsT=mm(Tt,T); TTs=mm(T,Tt)
    diag=lambda M: all(M[i][j]==0 for i in range(3) for j in range(3) if i!=j)
    say("T*T =",[int(TsT[i][i]) for i in range(3)],"diagonal:",diag(TsT)," TT* =",[int(TTs[i][i]) for i in range(3)],"diagonal:",diag(TTs))
    assert diag(TsT) and diag(TTs)
    absT=[math.isqrt(int(TsT[i][i])) for i in range(3)]; absTs=[math.isqrt(int(TTs[i][i])) for i in range(3)]
    assert all(x*x==TsT[i][i] for i,x in enumerate(absT)) and all(x*x==TTs[i][i] for i,x in enumerate(absTs))
    say("|T| =",absT," |T*| =",absTs)
    hyp=all(a*a*TsT[i][i]<=TTs[i][i]<=b*b*TsT[i][i] for i in range(3)) and 0<=a<=1<=b
    say("alpha^2|T|^2 <= |T*|^2 <= beta^2|T|^2:",all(a*a*TsT[i][i]<=TTs[i][i]<=b*b*TsT[i][i] for i in range(3)), " 0<=alpha<=1<=beta:",0<=a<=1<=b)
    def dsqrt(D):
        """Positive square root of a diagonal matrix whose entries are squares of rationals, or None if D is not of that form."""
        if not diag(D): return None
        r=[F(math.isqrt(D[i][i].numerator),math.isqrt(D[i][i].denominator)) if D[i][i]>0 else None for i in range(3)]
        if any(x is None or x*x!=D[i][i] for i,x in enumerate(r)): return None
        return [[r[i] if i==j else F(0) for j in range(3)] for i in range(3)]
    def dinv(D): return [[1/D[i][j] if i==j else F(0) for j in range(3)] for i in range(3)]
    A=[[F(absT[i]) if i==j else F(0) for j in range(3)] for i in range(3)]; B=[[F(absTs[i]) if i==j else F(0) for j in range(3)] for i in range(3)]
    Ah=dsqrt(A); Aih=dinv(Ah)
    Mid=mm(mm(Aih,B),Aih); Midh=dsqrt(Mid)          # A^(-1/2) B A^(-1/2) and its positive square root
    assert Midh is not None
    X=mm(mm(Ah,Midh),Ah)                            # A # B from the definition
    assert mm(mm(X,dinv(A)),X)==B and diag(X) and all(X[i][i]>0 for i in range(3))   # X A^(-1) X = B with X positive definite
    gm=[int(X[i][i]) for i in range(3)]
    say("|T| # |T*| computed as |T|^(1/2) (|T|^(-1/2) |T*| |T|^(-1/2))^(1/2) |T|^(1/2), and X A^(-1) X = |T*| checked =",gm)
    ra=math.isqrt(int(1/a)); rb=math.isqrt(int(b))   # alpha^(-1/2) and beta^(1/2)
    assert ra*ra==1/a and rb*rb==b
    c=min(ra,rb)   # alpha^(-1/2)=4, beta^(1/2)=8 for the instance
    lhs=[F(absT[i]+absTs[i],2) for i in range(3)]; rhs=[c*g for g in gm]
    say("LHS diag =",[str(x) for x in lhs]," RHS diag =",rhs," LHS<=RHS entrywise:",[l<=r for l,r in zip(lhs,rhs)])
    say("T normal?",TsT==TTs)
    return hyp, all(l<=r for l,r in zip(lhs,rhs)), lhs, rhs
T=[[0,0,64],[1,0,0],[0,4,0]]
hyp,inequality_holds,_,_=analyse(T,F(1,16),F(64),print)
# CONTROL: the same function on a case where the proposition is true: T = diag(1,4,9) is normal, alpha = beta = 1.
Tc=[[1,0,0],[0,4,0],[0,0,9]]
quiet=lambda *x,**k: None
c_hyp,c_holds,c_lhs,c_rhs=analyse(Tc,F(1),F(1),quiet)
print("CONTROL: same check on the normal matrix T = diag(1,4,9) with alpha = beta = 1, where Proposition 3.1 is true")
if not (c_hyp and c_holds):
    print("CONTROL FAILED: on the control case the hypotheses check gave", c_hyp, "and the inequality check gave", c_holds, "with lhs", c_lhs, "and rhs", c_rhs)
    raise SystemExit(1)
print("CONTROL RESULT: statement holds on the control (hypotheses hold, LHS diag =",[str(x) for x in c_lhs],", RHS diag =",c_rhs,", LHS<=RHS in every entry)")
print("VERDICT: COUNTEREXAMPLE HOLDS" if hyp and not inequality_holds else "VERDICT: DOES NOT HOLD")

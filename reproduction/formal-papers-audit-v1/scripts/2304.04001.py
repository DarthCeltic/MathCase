# Independent check of Theorem 10(b) of arXiv:2304.04001v1 (Aliev, Rozikov).
# f(x) = (x+a)/(bx+c) over C_p with b != 0, c != ab (4.1); alpha = beta = (1+c)/2 when (c-1)^2+4ab = 0;
# K_q = sum alpha^(q-j-1) beta^j; the theorem needs K_q != 0 for all q >= 2.
# Claim (b): if (c-1)^2+4ab = 0 then f^n(x) -> x1 = (1-c)/(2b) p-adically for every x outside Fix(f) and the pole orbit P_p.
# Test: a=-1, b=1, c=3, x=0 (rational, so the same numbers serve every prime p). Exact fractions.
# WEAKEST STEP: only the starting point x = 0 over the primes 2, 3, 5, 7, 11, 13 is tested, and the p-adic valuation is read off exact rationals for n <= 20000; the statement is "for every x", which one orbit cannot exhaust.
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
def vp(q,p):     # p-adic valuation of a nonzero rational
    n,d,v=q.numerator,q.denominator,0
    while n%p==0: n//=p; v+=1
    while d%p==0: d//=p; v-=1
    return v
def track(a,b,c,x0,N,primes,x_lim):
    """Iterate f(x)=(x+a)/(bx+c) from x0 for N steps.  Returns (hit_pole, orbit points, largest valuation of f^n(x0)-x_lim for each prime)."""
    f=lambda x:(x+a)/(b*x+c)
    pole=-c/b
    x=x0; hit=False; xs=[]
    maxval={p:None for p in primes}
    for n in range(1,N+1):
        if x==pole: hit=True; break
        x=f(x); xs.append(x)
        d=x-x_lim
        assert d!=0
        for p in maxval:
            v=vp(d,p); maxval[p]=v if maxval[p] is None else max(maxval[p],v)
    return hit,xs,maxval
a,b,c=F(-1),F(1),F(3)
assert b!=0 and c!=a*b and (c-1)**2+4*a*b==0
alpha=(1+c)/2
assert all(q*alpha**(q-1)!=0 for q in range(2,200))      # K_q = q*alpha^(q-1) when alpha = beta
x1=(1-c)/(2*b); pole=-c/b
f=lambda x:(x+a)/(b*x+c)
assert f(x1)==x1
N=20000
hit_pole,xs,maxval=track(a,b,c,F(0),N,(2,3,5,7,11,13),x1)
ok_closed=all(x==F(-n,n+2) for n,x in enumerate(xs,1))
print("x1 =",x1," pole =",pole," orbit of 0 hits pole or fixed point within",N,"steps:",hit_pole)
print("closed form f^n(0) = -n/(n+2) holds for n = 1 ..",N,":",ok_closed)
print("largest p-adic valuation of f^n(0) - x1 over those n (convergence to x1 would need this to grow without bound):",maxval)
# along n = p^m the orbit returns p-adically to the START point 0, not to x1:
for p in (3,5):
    print("p =",p,": valuation of f^(p^m)(0) - 0 for m=1..6:",[vp(F(-(p**m),p**m+2),p) for m in range(1,7)])
# the closed form for EVERY n: with n symbolic, f(-n/(n+2)) = -(n+1)/(n+3) is the identity (-n+a(n+2))(n+3) = -(n+1)(-b n + c(n+2)) between polynomials of degree <= 2 in n; it is checked at 7 values of n, which decides it
ident=lambda n: (-n+a*(n+2))*(n+3)==-(n+1)*(-b*n+c*(n+2))
print("closed-form step for every n: the polynomial identity of degree <= 2 behind f(-n/(n+2)) = -(n+1)/(n+3) holds at 7 values of n:",all(ident(F(n)) for n in range(0,7)),"; start point 0 = -0/(0+2):",F(0)==F(-0,0+2))
print("ARGUED: f^n(0) - x1 = 2/(n+2) for every n (closed-form identity above), so for every prime p its valuation is v_p(2) - v_p(n+2) <= v_p(2) <= 1: bounded for every p and every n, not only for the primes 2 to 13 and n <= 20000 tested above")
# CONTROL: the same tracker on a Mobius map where the orbit does converge p-adically.  f(x)=x/(x+3) (a=0,b=1,c=3) has the fixed point
# -2 with f'(-2)=3/(1)^2=3, which is attracting for p=3, so f^n(1) -> -2 3-adically and the valuation of f^n(1)+2 must grow without bound.
Nc=200
c_hit,c_xs,c_max=track(F(0),F(1),F(3),F(1),Nc,(3,),F(-2))
print("CONTROL: same tracker on f(x)=x/(x+3), start 1, limit -2, p = 3, n <= %d, where the orbit does converge 3-adically"%Nc)
if c_hit or c_max[3]<Nc//2:
    print("CONTROL FAILED: the tracker gave hit =",c_hit,"and a largest 3-adic valuation of",c_max[3],"for n <=",Nc,"(needed: no hit, and a valuation of at least",Nc//2,")")
    raise SystemExit(1)
print("CONTROL RESULT: statement holds on the control (largest 3-adic valuation of f^n(1)+2 over n <= %d is %d, growing with n)"%(Nc,c_max[3]))
holds=(not hit_pole) and ok_closed and all(v<Nc//2 for v in maxval.values())
print("VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE" if holds else "VERDICT: DOES NOT HOLD")

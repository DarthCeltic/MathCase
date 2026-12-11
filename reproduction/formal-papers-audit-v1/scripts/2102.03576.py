# WEAKEST STEP: this script computes only the numeric inequality prod((n_i/|n|)^n_i) < N^(-N) (with the maxima of a^2*b and a*b located on a grid of 3000 steps in exact integers and matched to 4/27 and 1/4); the operator argument that turns it into a failure of Theorem 1 is the corpus note's and is not checked here.
from fractions import Fraction as F
from functools import reduce

M = 3000  # grid resolution; a = i/M, b = j/M, i + j <= M

best1 = None
arg1 = []
best2 = None
arg2 = []
# Integer arithmetic: a^2*b = i*i*j / M^3 and a*b = i*j / M^2 = i*j*M / M^3
for i in range(M + 1):
    for j in range(M + 1 - i):
        v1 = i * i * j
        v2 = i * j * M
        if best1 is None or v1 > best1:
            best1, arg1 = v1, [(i, j)]
        elif v1 == best1:
            arg1.append((i, j))
        if best2 is None or v2 > best2:
            best2, arg2 = v2, [(i, j)]
        elif v2 == best2:
            arg2.append((i, j))

max1 = F(best1, M ** 3)
max2 = F(best2, M ** 3)
print("COMPUTED: grid max of a^2*b =", max1, " attained at (a,b) =",
      [(F(i, M), F(j, M)) for (i, j) in arg1])
print("COMPUTED: grid max of a*b =", max2, " attained at (a,b) =",
      [(F(i, M), F(j, M)) for (i, j) in arg2])
ok_attain1 = arg1 == [(2000, 1000)] and max1 == F(4, 27)
ok_attain2 = arg2 == [(1500, 1500)] and max2 == F(1, 4)
print("COMPUTED: max a^2*b is 4/27 at a=2/3,b=1/3 only:", ok_attain1)
print("COMPUTED: max a*b is 1/4 at a=b=1/2 only:", ok_attain2)
print("COMPUTED: 4/27 < 1/4:", F(4, 27) < F(1, 4))

def compare(n):
    """The script's comparison on a multi-index n: prod((n_i/|n|)^n_i) against N^(-N); returns (first, second, first < second)."""
    total = sum(n)
    N = len(n)
    first = reduce(lambda acc, x: acc * x, [F(ni, total) ** ni for ni in n], F(1))
    second = F(1, N ** N)
    return first, second, first < second


cases = [(2, 1), (3, 1), (2, 2), (1, 2, 1), (2, 2, 2)]
all_strict = True
for n in cases:
    total = sum(n)
    N = len(n)
    first, second, strict = compare(n)
    all_strict = all_strict and strict
    print("COMPUTED: n =", n, " |n| =", total, " N =", N,
          " prod((n_i/|n|)^n_i) =", first, " N^(-N) =", second,
          " first < second:", strict)

all_strict = all_strict and F(4, 27) < F(1, 4)
print("COMPUTED: all comparisons strict:", all_strict)
holds = all_strict and ok_attain1 and ok_attain2
print("ARGUED: the step from these inequalities to the failure of Theorem 1 (the operator-norm bound R_n = prod (n_i/|n|)^(n_i/2) < N^(-N/2) = R_1, together with an eigenvalue / point-evaluation argument, witness n = (2,1)) is the corpus note's argument and is not computed here; no operator, space or intertwiner is built in this script")
# CONTROL: the same comparison on n = (1,1), where the two products are equal (1/2 * 1/2 = 1/4 = 2^-2): it must say "not strict".
c_first, c_second, c_strict = compare((1, 1))
print("CONTROL: same comparison on n = (1, 1), where prod((n_i/|n|)^n_i) = N^(-N) = 1/4 and the inequality is not strict")
if not (c_first == c_second and not c_strict):
    print("CONTROL FAILED: on n = (1, 1) the comparison gave", c_first, "against", c_second, "with first < second =", c_strict, "(needed: equal, and not strict)")
    raise SystemExit(1)
print("CONTROL RESULT: statement holds on the control (prod =", c_first, "= N^(-N) =", c_second, ", first < second:", c_strict, ")")
print("VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE" if holds else "VERDICT: DOES NOT HOLD")

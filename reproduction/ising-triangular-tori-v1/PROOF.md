# Low-cut formulas on three- and four-row triangular tori

## Graph and statement under review

Take vertices $(r,c)$ with row arithmetic modulo $h$ and column arithmetic
modulo $C$. Each vertex has edges to its right, down and down-right
neighbors, with edges undirected. Here $h=3$ or $h=4$ and $C$ is even
with $C\ge 6$. Mark exactly $hC/2$ vertices. Let $B_d(C)$ be the number
of labeled boards with exactly $d$ marked-to-unmarked edges. The graph is
6-regular, so $d=6(hC/2)-2e(S)$ is even, where $e(S)$ counts edges internal
to the marked set.

The proposed three-row formulas for every even $C\ge6$ are
$B_{12}=C$, $B_{16}=24C$, $B_{18}=12C$, and
$B_{20}=18C^2+15C$. All other even bins through $20$ vanish.

The four-row formulas in the table are proposed for even $C\ge12$.

| Cut $d$ | $B_d(C)$ |
| ---: | ---: |
| 16 | $C$ |
| 20 | $64C$ |
| 22 | $112C$ |
| 24 | $32C^2+292C$ |
| 26 | $160C^2+576C$ |
| 28 | $4C^3+576C^2+504C$ |
| 30 | $32C^3+2188C^2-3928C$ |
| 32 | $(3201C^3+23740C^2-59644C)/8$ |

All other even bins through $32$ vanish in that range. The finite transfer
gives the following counts for the three smaller even widths.

| $C$ | $B_{16}$ | $B_{20}$ | $B_{22}$ | $B_{24}$ | $B_{26}$ | $B_{28}$ | $B_{30}$ | $B_{32}$ |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 6 | 384 | 672 | 3,064 | 12,480 | 35,928 | 86,688 | 185,268 |
| 8 | 8 | 512 | 896 | 4,384 | 14,848 | 42,944 | 125,504 | 350,388 |
| 10 | 10 | 640 | 1,120 | 6,120 | 21,760 | 66,640 | 211,520 | 622,320 |

The three-row margin $B_{16}B_{20}-B_{18}^2$ is
$216C^2(2C+1)$. For the four-row formulas,
$B_{20}B_{24}-B_{22}^2=2048C^2(C+3)$ in the polynomial range and
the three smaller widths also have positive margins. Each strict positive
margin is a failure of log-concavity at three consecutive positive even bins.

## Counting argument

Encode a column as a binary mask $a$. Let $R$ send the bit at row
$r+1$ to row $r$ and let $H$ be Hamming distance. The contribution of
consecutive columns $a,b$ to the cut is
$$
w(a,b)=H(a,Ra)+H(a,b)+H(a,Rb).
$$

The cyclic sum counts the vertical, horizontal and down-right edges once
each. Write $0$ and $F=2^h-1$ for a uniform empty and full column. Every
outgoing transition from a mixed column costs at least 4. The vertical
term is at least 2 and the horizontal and diagonal terms have the same
parity. If both were zero, $a=b=Rb$ would be uniform. The only zero-cost
transitions are uniform self-loops. An empty-to-mixed transition costs at
least 2.

### Both uniform masks occur

Suppose a half-filled board has no full column. Each mixed column then
has at most $h-1$ marks. There are at least
$\lceil hC/(2(h-1))\rceil$ mixed columns. If the board contains an empty
column, some empty-to-mixed transition contributes an extra 2 outside the
mixed-column bound. If every column is mixed the cut is at least $4C$.

For three rows at $C\ge8$, at least six mixed columns cost at least 24.
At $C=6$, five mixed columns followed cyclically from an empty column cost
at least 22 including that incoming transition, and six mixed columns cost
at least 24. Thus at cut at most 20 a full column occurs. For four rows at
$C\ge12$, at least eight mixed columns with an empty column cost at least
34, and the all-mixed bound is at least 48. Thus a full column occurs at
cut at most 32. Complementation gives an empty column in both cases.

### Compress and expand uniform runs

Collapse each cyclic uniform run to a single column. The retained uniform
columns are separated by gaps consisting of mixed columns, or by a direct
step between opposite uniforms. Each gap costs at least 6. A nonempty gap
with $p$ mixed columns costs at least $2+4p$, and a direct opposite
step costs $2h$.

A rooted template starts at an empty run and records the successive
uniform columns and their mixed gaps in cyclic order. Let $z,o$ be the
numbers of empty and full runs, and $p,u$ be the number and total marks of
the mixed columns. Balance requires that $u$ be a multiple of $h$, and
the numbers of columns in the two uniform types are
$$
Z=C/2-p+u/h,\qquad O=C/2-u/h.
$$

The number of expansions at a fixed anchor is
$$
\binom{Z-1}{z-1}\binom{O-1}{o-1}.
$$

To count labeled boards, multiply by $C/z$. Count a board with a
distinguished empty-run start. Each board has $z$ choices for the start
and translation gives equally many pairs for each of the $C$ possible
start columns. The argument also counts boards with rotational symmetry.

### Exhaustive finite step

The [certificate](compressed-template-receipt.json) lists the rooted
templates grouped by $(d,z,o,p,u)$ with multiplicities. The checker
computes the group counts by convolving the possible gap profiles along
each uniform skeleton. Independently it computes them by appending masks
in order of positive accumulated transition cost and closing back to the
root. The cost bounds make both enumerations finite.

The three-row table has 9 groups and 178 rooted templates with
multiplicity. The four-row table through cut 24 has 11 groups and 693
rooted templates. Extending the cap to 32 gives 90 groups and 91,642
rooted templates. Taking the maximum required run lengths over the groups
gives $C\ge6$ and $C\ge12$, respectively, for all binomial factors at
the stated caps to count positive run lengths. Summing the products as
polynomials over the rationals gives the formulas above.

The [direct transfer](finite-transfer-receipt.json) counts without
compression. It fixes the first column, tracks the last mask, number of
marks and cut, then adds the closing transition. Its finite checks and
the template enumeration are author-run evidence. Specialist review of
the edge mapping and completeness argument, and a priority comparison
against published work, are open.

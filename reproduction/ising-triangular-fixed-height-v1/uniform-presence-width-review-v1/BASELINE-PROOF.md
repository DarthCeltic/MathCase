# Eventual failure of boundary-count log-concavity on fixed-height triangular tori

**Proof draft for independent review · Ryan (DarthCeltic) · MathCase**

## Statement

Fix an integer height $h\ge3$. Let $C$ be even and let $G$ be the
labeled undirected graph on $\mathbb Z/h\mathbb Z\times\mathbb Z/C\mathbb Z$
with right, down, and down-right bonds. For a choice of exactly $hC/2$
marked vertices, count the edges from a marked to an unmarked vertex.
Write $B_d(C)$ for the number of such choices with $d$ crossing edges.

For every even $C\ge2h+2$, there are integers $A_h,D_h>0$ and $E_h\ge0$,
depending on $h$ alone, such that
$$
\begin{aligned}
B_{4h+4}(C)&=A_h C,\\
B_{4h+6}(C)&=D_h C,\\
B_{4h+8}(C)&=2h^2 C(C-4)+E_h C.
\end{aligned}
$$
In particular these three consecutive even bins are positive and
$B_{4h+4}B_{4h+8}>B_{4h+6}^2$ for every sufficiently large even $C$.
The graph is 6-regular, so all cuts are even.

With $q=\lfloor(h-1)/2\rfloor$, the first coefficient is
$$
A_h=h^2(h-1)+2h q(h-q-1).
$$
A sufficient cutoff, independent of any finite transfer experiment, is
$$
C\ \ge\
\max\left(2h+2,\;5+\left\lfloor
\frac{U_h^2}{2h^2 A_h}\right\rfloor\right),\qquad
U_h=3h(Q+2R)+4hQ^2,\quad
Q=h(h-1),\quad R=2\binom{h}{4}.
$$
The cutoff is sufficient and may be far above the first actual failure.

## Column weights and uniform presence

Encode a column as an $h$-bit mask. Let $F$ be the full mask,
$S a$ the cyclic shift with $(S a)_r=a_{r+1}$, and $H$ the Hamming
distance. The edges from column $a$, including its vertical edges,
contribute
$$
w(a,b)=H(a,S a)+H(a,b)+H(a,S b)
$$
when the next column is $b$. Summing over the cyclic column sequence
counts each edge exactly once. The only zero-weight transitions are
$0\to0$ and $F\to F$. When $a$ is mixed, $H(a,S a)\ge2$.
The other two terms have the same parity. If both vanished, we
would have $a=b=S b$ and hence a uniform mask. Every outgoing
transition from a mixed column therefore has weight at least $4$.

If $F$ is absent, half filling requires at least
$\lceil hC/(2(h-1))\rceil$ mixed columns. For $C\ge2h+2$, this is
at least $h+3$, since $h(h+1)/(h-1)>h+2$. Their outgoing transitions
alone give cut at least $4h+12$. Complementation gives the same lower
bound if $0$ is absent. Thus every board counted by the three target
bins contains both uniform types.

## Gap bounds

Collapse each maximal cyclic uniform run to a single column. This removes
only zero-weight transitions. Between successive uniform columns is a
gap with $p$ mixed columns. An opposite-type gap has cost at least
$2h+2p$. Indeed, the horizontal Hamming distances sum to at least
$h$ between opposite uniform endpoints. Write the masks in the gap
as $a_0,a_1,\ldots,a_{p+1}$, with uniform masks at indices $0$ and
$p+1$. For each $i=0,\ldots,p$, rotate both masks in the diagonal term
by $S^i$ to obtain
$$
H(a_i,S a_{i+1})=H(S^i a_i,S^{i+1}a_{i+1}).
$$
The sum over $i=0,\ldots,p$ is at least
$H(a_0,S^{p+1}a_{p+1})=h$ by the triangle inequality. Rotation
fixes the uniform endpoint. The mixed-column vertical
distances supply at least $2p$ more. A direct opposite step costs
$2h$. An opposite gap with one mixed mask $a$ costs exactly
$2h+H(a,S a)$.

An equal-type gap is nonempty after compression. Its cost is at least
$2+4p$, from the first uniform-to-mixed step and the mixed outgoing
steps. For a single mixed column $a$ between empty endpoints the
cost is $H(a,S a)+4|a|$, where $|a|$ is its number of marks. Hence
the only equal-type gaps of cost at most $8$ are the cost-$6$
singletons at empty endpoints and the cost-$6$ masks with one hole
at full endpoints.

A cyclic skeleton containing both uniform types has an even positive
number of opposite gaps. Four or more would already cost at least
$8h>4h+8$. With two opposite gaps there can be at most one equal gap,
since two equal gaps would add at least $12$. This proves completeness
of the two- and three-run cases at the three target cuts.

The direct opposite steps give $B_{4h}=C$. Any board at $4h+2$ would
have only one mixed column, which cannot balance, and every cut below
$4h$ is excluded by the two opposite gaps.

## The two-run counts

The three-run case costs at least $4h+6$. Equality at $4h+6$ would
require two direct opposite gaps and a cost-$6$ equal gap. Its only
mixed column would have one mark or one hole. The total mixed marks
must be divisible by $h$, since $C$ is even and the marked count
is $hC/2$. Thus both lower target bins have exactly two uniform runs.

When there is one empty and one full run, the cut excess over $4h$
is at least $2p$, with $p$ the total number of mixed columns in
both gaps. For cuts through $4h+8$ we have $p\le4$. For fixed $h$,
let $\mathcal{T}_j(h)$ be the set of ordered pairs of gaps, one from
$0$ to $F$ and one from $F$ to $0$, having combined cost $4h+j$.
Each gap specifies its sequence of mixed masks. Require the total
number $u$ of mixed marks in the pair to be divisible by $h$.
These are finite sets for $j=4,6,8$, and their cardinalities are
$A_h,D_h,E_h$, respectively.

The full and empty run lengths determined by a template are
$$
O=C/2-u/h,\qquad Z=C/2-p+u/h.
$$
For a balanced template these are integers. If $p>0$, then
$1\le u/h\le p-1$. Both lengths are at least
$C/2-3\ge h-2\ge1$ by $C\ge2h+2$ and $h\ge3$. If $p=0$,
both lengths are $C/2$. Given a template and a start column, place
the $Z$ empty columns at that start, then the outgoing gap, the $O$
full columns, and the return gap. This is a labeled board. Its empty
run has a unique start, which recovers the chosen label and the
ordered pair of gaps. This bijection gives $C$ boards per template.

For excess $4$, a single mixed column cannot balance. The two mixed
columns must each have vertical cost $2$. Thus each is a contiguous
nonempty proper interval on the row cycle and the two lengths sum to
$h$. With one mask in each opposite gap there are $h^2(h-1)$
possibilities.

When both occur in the empty-to-full gap in order $a,b$, the
horizontal and diagonal costs must attain their lower bound $h$
each. Equality in the Hamming path from the empty to the full mask
means that no bit changes from $1$ back to $0$; applied to the
horizontal and rotated diagonal paths, this is equivalent to
$a\subseteq b\cap S b$. If $a$ has length $s$, then $b$ has
length $h-s$ and $b\cap S b$ is an interval of length $h-s-1$.
For a given length $s$ there are $h$ choices for $b$ and
$\max(h-2s,0)$ choices for $a$ in that intersection. The
full-to-empty case has the same number by complementation. Summing
$h-2s$ from $s=1$ to $q=\lfloor(h-1)/2\rfloor$ gives
$q(h-q-1)$. This proves the stated formula for $A_h$.

For $h\ge4$, a middle-bin template uses one mixed mask in each opposite
gap. In the first gap take the mask on rows $0,2$, which has four
vertical changes. In the second take a contiguous interval of $h-2$
marks with two vertical changes. Thus the cut is $4h+6$ and $u=h$.
For $h=3$, take the empty-to-full gap
$000,001,110,111$ with bit zero marking row zero, and a direct return.
The transition costs are $2,6,4,6$, totaling $18=4h+6$, with three
mixed marks. Hence $D_h>0$ for all stated heights.

## The three-run contribution

A three-run template contributing at $4h+8$ must have an equal gap of
cost at most $8$, so it has cost exactly $6$. Precisely one opposite
gap then has excess $2$, and it must contain one mixed mask with two
vertical changes. The other opposite gap is direct. For the skeleton
with one empty and two full runs, the equal gap has a mask with one
hole and balance forces a singleton in the opposite gap. There are
two choices of that opposite gap, $h$ choices of the hole and $h$
choices of the singleton. The $C/2-1$ full columns can be split between
the two full runs in $C/2-2$ ways. The unique empty-run start gives
$C$ choices of labeling. Hence these boards contribute
$2h^2 C(C/2-2)=h^2 C(C-4)$. Complementation is a bijection onto the
distinct case with two empty and one full run. The unique full-run
start in that case corresponds to the empty-run start before
complementation. Both cases together
supply exactly $2h^2 C(C-4)$.

## Sufficient circumference

There are $Q=h(h-1)$ masks with two vertical changes and
$R=2\binom{h}{4}$ masks with four. These formulas count choices of
change positions on the row cycle and the two values of its first bit.
At the middle target cut the two opposite gaps have combined vertical
cost at most $6$. Balance requires at least two mixed columns, and
there can be at most three.

- With two mixed columns, they can be split between the ordered gaps
  in three ways. Their vertical costs are either both two, or two and
  four in some order. In each case the total mixed population is $h$.
  After picking one mask, the other contiguous mask has the required
  complementary size and at most $h$ choices. This bounds the number
  of templates by $3h(Q+2R)$.
- With three mixed columns, every mask has vertical cost two. There
  are four splits between the gaps, at most $Q^2$ choices for the
  first two masks, and at most $h$ choices for the third. Its size is
  uniquely determined in $1,\ldots,h-1$ if the required size modulo
  $h$ is nonzero. This gives at most $4hQ^2$ templates.

Thus $D_h\le U_h$. Dropping the nonnegative two-run contribution at
$4h+8$ gives
$$
B_{4h+4}B_{4h+8}-B_{4h+6}^2
 \ \ge\ C^2(2h^2 A_h(C-4)-U_h^2).
$$
The explicit cutoff makes the right side positive. Since $U_h=O(h^5)$
and $A_h$ grows on the order of $h^3$, the sufficient circumference
is $O(h^5)$. For a given height where $D_h,E_h$ are known, the exact
margin on the stated range is positive precisely when
$$
C>4+\frac{D_h^2-A_hE_h}{2h^2 A_h}.
$$

## Scope for review

The proof concerns each fixed height and provides a sufficient
circumference depending on that height. The [transfer receipt](../receipt.json) records finite arithmetic checks at named boards.
External mathematical review and priority review are open.

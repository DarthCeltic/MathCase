# A finite-sum formula for the middle coefficient

This appendix gives a second count of the coefficient $D_h$ in
[the fixed-height proof](PROOF.md). Use the row shift $S$ and vertical
change count $v(a)=H(a,Sa)$ from that proof. Put
$$
q=\lfloor(h-1)/2\rfloor,\qquad R=2\binom h4,\qquad
M_h=h\sum_{s=2}^{\lfloor(h-2)/2\rfloor}(s-1)\binom{h-2s}{2}.
$$
With empty sums equal to zero, the count is
$$
\begin{split}
D_h={}&2hR+4h\lfloor h/2\rfloor+4M_h\\
&+2h^2\bigl(\tbinom h3-q(h-q-1)\bigr)\\
&+2h\!\!\!\!\sum_{\substack{1\le s<t<u\le h-1\\
                     s+t+u\in\{h,2h\}}}\!\!(t-s)(u-t).
\end{split}
$$

## Cost accounting

Along an empty-to-full gap, each horizontal or rotated diagonal bit
path ends at one and starts at zero. The number of changes in each
family is $h$ plus twice the number of changes from one to zero.
Subtracting $2h$ from the gap cost therefore leaves the sum of its
mixed vertical changes plus twice the combined one-to-zero losses.
For consecutive mixed masks $a,b$, those losses are
$\lvert a\setminus b\rvert+\lvert a\setminus S b\rvert$.
Complementation gives the corresponding count for a full-to-empty gap.
The middle bin has excess six. It has precisely two uniform runs and
either two or three mixed masks.

## Two mixed masks

With one mixed mask in each gap, the vertical costs must be two and
four. The four-change mask has $R$ choices, the other has the required
complementary size with $h$ interval placements, and either gap can
contain the four-change mask. This gives $2hR$.

When both mixed masks lie in the same gap, first count the empty-to-full
direction. If both are intervals, their costs are two apiece, so there
is exactly one one-to-zero loss. For fixed size $s$ of the first mask,
the second has length $t=h-s$ and $h$ choices. The first interval
must lie in one of $b,Sb$ and miss exactly one site of the other.
That puts it against one of the two exposed endpoints, with one
placement per endpoint whenever $s\le t$. Both gap directions together
give $4h\lfloor h/2\rfloor$.

The remaining two-mask case in a single gap has one interval and one
two-interval mask, with zero losses. Suppose the interval $a$ of
length $s$ comes first. The condition is $a\subseteq b\cap S b$.
Write the lengths of the two marked intervals of $b$ as $t_1,t_2$
and its unmarked gaps as $g_1,g_2$. Their respective totals are
$h-s$ and $s$. The number of placements of $a$ is
$\max(t_1-s,0)+\max(t_2-s,0)$.
Rooting $b$ at one chosen marked-run start gives $h$ label choices,
with two roots per $b$. The two symmetric summands cancel the factor
of two in this rooting count. There are $s-1$ ordered gap splits,
and the first marked length ranges from 1 to $h-s-1$. Summing
$\max(t_1-s,0)$ gives $\binom{h-2s}{2}$ when $h-2s\ge2$, and zero
otherwise. The result is $M_h$.

Reversing mask order, complementing, and reflecting the row cycle maps
$(a,b)$ with $a\subseteq b\cap Sb$ to
$(\rho b^c,\rho a^c)$ with the same containment rule. Reflection
conjugates $S^{-1}$ to $S$. Thus the order with the four-change
mask first also contributes $M_h$. The other gap direction contributes
the same count by complementation. Together these cases give $4M_h$.

## Three mixed masks

All three masks must have vertical cost two and every one-to-zero loss
must vanish. For a gap containing successive intervals of lengths
$s<t$, a fixed larger interval allows $t-s$ placements for the smaller
one.

If two masks are in one gap and one lies in the other, choosing the
larger interval and the interval in the other gap gives a factor $h^2$.
The third size is uniquely determined modulo $h$ and is admissible
exactly when $s+t\ne h$. The sum of $t-s$ over all pairs is
$\binom h3$, by counting the intermediate choices
$s\le j<t$. The pairs with $s+t=h$ contribute $q(h-q-1)$.
There are two choices for the gap containing two masks.

If all three lie in one gap, their lengths satisfy $s<t<u$.
There are $h$ choices for the largest and $(u-t)(t-s)$ placements
of the other two. Balance requires $s+t+u\in\{h,2h\}$. Both gap
directions give the last term in the formula.

The [coefficient check](check_middle_coefficient.py) compares the sum
against the loss-based mask enumeration for heights three through eight.

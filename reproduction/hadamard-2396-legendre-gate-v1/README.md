# Hadamard order 2396: Legendre-pair arithmetic gate

Order 2396 is (4\cdot599).  A two-circulant-core construction would follow
from a Legendre pair of length 1197 on an abelian group of order
(1197=9\cdot7\cdot19), with both normalized row sums +1.  The cited
obstruction route assumes a common multiplier containing an involution and
reduces its Fourier values to the Gaussian norm equation (x^2+y^2=599),
impossible because 599 is prime and (599\equiv3\pmod4).

`check_gate.py` independently checks those exact arithmetic premises and the
finite integer equation; `verify.py` is fail-closed and rejects altered
metadata.  This packet does **not** re-prove the cyclotomic norm theorem, does
not rule out odd-order or unrestricted constructions, and does not produce an
order-2396 matrix.  It is a construction-family gate, not a solution.

Replay:

```text
python -I -B check_gate.py
python -I -B verify.py
python -I -B -O verify.py
```

`check_gate.py` is read-only by default. Pass `--output <new-receipt>.json`
only when you want a fresh receipt; it creates the path exclusively and never
overwrites the committed `result.json`.

Primary context: [Hadamard order 2396 partial proof](https://itsdavis.com/solved-conjectures/results/hadamard-2396/proof/), especially the length-1197 Legendre-pair hypotheses and even-multiplier argument. It explicitly labels unrestricted existence open and the arguments unrefereed. A recent order-4792 Goethals–Seidel construction is a distinct four-function route and does not settle 2396.

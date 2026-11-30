# Finite 14-of-23 residue arithmetic control

This package checks every residue class modulo `2^23` for the bounded
Collatz filter “at most 14 odd inputs in the first 23 accelerated steps.”
Residues 0, 1, and 2 use positive representatives. Each residue is checked
at `r`, `r+2^23`, and `r+2*2^23`.

The run found 7,507,638 qualifying residues, exactly matching the binomial
count `sum(comb(23,h) for h=0..14)`. For each qualifying representative it
checked the ordinary endpoint at exactly `23+h` steps; no endpoint failed.
It also checked that the accelerated parity word is invariant under the
modulus shifts.

This is finite exact arithmetic evidence only. It is not a Lean proof, does
not prove every member of a progression, does not establish convergence or
priority, and is not a claim that 85.686% of the Collatz conjecture is solved.
The producer uses NumPy; the saved-receipt verifier is dependency-free.

Run the producer with Python and NumPy:

```powershell
python -I -B check_all_residues.py
python -I -B -O check_all_residues.py
```

Then check the saved binding:

```powershell
python -I -B verify_receipt.py receipt.json
python -I -B -O verify_receipt.py damaged-receipt.json
python -I -B sample_crosscheck.py
python -I -B -O sample_crosscheck.py
```

The authentic receipt verifier prints `PASS_SAVED_RECEIPT_BINDING`; the
damaged receipt must exit 1. The scalar sample checker independently tests
8,423 residues and 25,269 representatives.

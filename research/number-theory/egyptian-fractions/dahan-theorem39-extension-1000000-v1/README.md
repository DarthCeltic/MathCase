# Dahan Theorem 3.9 finite replay — 1,000,000 primes

**Plain result:** an exact integer-arithmetic replay of Dahan's Theorem 3.9
succeeded on the first **1,000,000** eligible primes with `n ≡ 1 (mod 24)`.
Every generated row passed a separately run divisor, congruence,
reconstruction, and Egyptian-fraction identity audit.

This is a finite replay of a published criterion. It is not an asymptotic
bound, a proof of the Erdős–Straus conjecture, or a novelty or priority claim.

[Download the saved data and replay the audit](https://github.com/DarthCeltic/MathCase/releases/tag/dahan-theorem39-million-v1).
Share your replay result or first failing step in the
[independent verification issue](https://github.com/DarthCeltic/MathCase/issues/70).

## Primary source and model boundary

The criterion being replayed is Benjamin Dahan, “Sieve dimension and search
depth for the Erdős–Straus conjecture, `n ≡ 1 (mod 24)`,”
[arXiv:2608.24035](https://arxiv.org/abs/2608.24035), Theorem 3.9. MathCase
recomputes that published integer criterion and checks the reconstructed
Egyptian-fraction identity row by row. It does not reprove Dahan’s theorem,
establish the paper’s asymptotic questions, or claim that this finite sample
changes the known status of Erdős–Straus.

## Receipt

- eligible rows: `1,000,000 / 1,000,000`
- failures: `0`
- first `n`: `73`
- last `n`: `141,724,897`
- coprime pair bound: `u,a <= 40`
- maximum minimal depth: `14`
- mean minimal depth: `1.487999`
- depth distribution: `557,697` at depth 1; `402,235` at depth 2;
  `35,736` at depth 3; `3,162` at depth 4; `1,089` at depth 5;
  `56` at depth 6; `18` at depth 7; `4` at depth 8; `1` at depth 9;
  `2` at depth 14
- elapsed time: `489.853 s` generation; `232.876 s` independent audit
- generated-result JSON SHA-256: `ca484fbbd44d597fb45e24f6703cab3b3309ce475f53bcdc3c18bcc562c4badb`
- generator's embedded pre-field digest: `a710dda9ae1f5ee6885c0aacdf936056990afca8eec9dcde814ecdc16489c0c3`
- compact `receipt.json` SHA-256: `f679a14992cdcaea140eaaff3fcd389fffaf408a2692c8dffa6c8a175a96d4f7`
- external calls and spend: `0` and `$0`

The 15.1 MB release download restores the byte-identical 133,933,602-byte
JSON. The release gives both file digests. The compact receipt binds the
original JSON digest, counts, depth distribution, source commit, and audit
result.

The independent auditor checks the observed record count and the first and last
`n` values before checking each row. A header that claims one million successes
with truncated or empty `records` is rejected. The focused control is:

```powershell
python -B research/number-theory/egyptian-fractions/dahan-theorem39-extension-1000000-v1/test_audit_extended.py
```

It accepts a generated ten-row control and rejects a deliberately truncated
copy; the control uses explicit failures rather than Python `assert`, so the
same rejection remains active under `python -O`. It does not replace the full
million-row replay.

## Replay the saved dataset

Use the [release instructions](https://github.com/DarthCeltic/MathCase/releases/tag/dahan-theorem39-million-v1)
to download and extract the original JSON. Place it at the root of the checkout.
The exact sieve checks every eligible prime and the corresponding witness:

```powershell
python -I -B research/number-theory/egyptian-fractions/dahan-theorem39-extension-1000000-v1/audit_exact_sieve.py dahan-million-result.json
python -B research/number-theory/egyptian-fractions/dahan-theorem39-extension-1000000-v1/test_audit_exact_sieve.py
```

Expect `status: PASS` for 1,000,000 witnesses through `n = 141724897`. The focused
controls accept the known prefix and reject a damaged witness.
MathCase's earlier exact-sieve replay took 8.960384 seconds. The older four-base
fast-primality helper is not the release checker:
it accepts the composite `3215031751` outside this archive's range, so it is
kept only as historical optimization evidence.

## Regenerate the dataset

From a MathCase checkout:

```powershell
python -B research/number-theory/egyptian-fractions/dahan-theorem39-extension-1000000-v1/check_theorem39_extended.py --count 1000000 --pair-bound 40 --output full-result.json
python -B research/number-theory/egyptian-fractions/dahan-theorem39-extension-1000000-v1/audit_extended.py full-result.json
```

The first command should report `1000000` successes and `0` failures. The
second command independently rechecks every generated row and should report
`status: PASS`. The source, compact receipt, and audit summary hashes are
listed in `SHA256SUMS`.

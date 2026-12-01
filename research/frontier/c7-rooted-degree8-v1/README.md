# C7 rooted degree-eight search: root 0

This package is a narrowly bounded, independently replayable search against
the pinned 367-word Tang/Polak–Schrijver seed. It examines connected deleted
unions rooted at smallest deleted index **0**, with union cap **8**, and asks
whether eight pairwise compatible outsiders can fit while at least one chosen
outsider has an exact conflict mask of size **8**.

The run exhausts **334,029** rooted unions and **17** degree-eight pools, with
no candidate. The eligible outsider census is 16,178 words, with mask counts
1:8, 2:254, 3:1,505, 4:3,039, 5:3,712, 6:3,897, 7:2,842, and 8:921.

This is not an exhaustive C7 search and does not prove that a 368-word code
is impossible. Roots 1–366, other move classes, and other seeds remain out of
scope. The result is a finite bounded miss, not a global theorem.

## Replay

The package contains the exact base input and the pinned parameterized search
source. Python 3.10 or later is sufficient and no network, package install,
or private path is needed:

```text
python -I -B run_degree8.py --output replay.json
python -I -B -O run_degree8.py --output replay-optimized.json
python -I -B verify_degree8.py
python -I -B -O verify_degree8.py
```

`--output` uses exclusive creation; choose disposable paths. The default
replay prints deterministic UTF-8 JSON and does not modify the checkout.
The verifier binds the exact input/source hashes, root plan, census, status,
and counts. Changing a count or source/input byte must fail. To compare a
fresh replay with the sealed receipt, compare `replay.json` byte-for-byte with
`degree8_root0.json`.

## Attribution and license

`base_c7.json` is redistributed from
`github.com/spectra-research/shannon-capacity-lean`, commit
`aa21eeb12b75b0413d3fa9fb4208b5d0bf2c4d65`, as described in `NOTICE`.
The underlying 367-word independent set is attributed there to Polak and
Schrijver; this search is a MathCase finite reproduction. The bundled
`LICENSE` and `NOTICE` apply to the redistributed source data.

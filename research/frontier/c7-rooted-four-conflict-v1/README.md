# Four-conflict C7 exchange replay

The independent C++ program and the Python search agree at all 367
roots of the pinned 367-word code. Neither found eight pairwise
compatible outsiders with collective conflict neighborhoods contained
in a connected seven-word removal set, with every selected outsider
of degree at most four and at least one of degree exactly four.
The degree of an outsider is its number of conflicts with the
pinned code.

The C++ search counted 5,309,644 connected unions of seven qualifying
base-word indices. Of these, 2,593,288 contain a four-conflict
outsider's full neighbor set. The search examined the compatibility
subsets for the 370,360 such pools that can supply at least eight
outsiders. A clean recompilation repeated the run in 17.512 seconds
on the original host and reproduced every output byte.

The Python search originally had a five-second limit per root.
It completed 363 roots and hit that limit at roots 4, 5, 19 and 35.
A separate run with a 45-second limit completed those four roots.
Both original checkpoints are included. No timeout contributes
to the completed cross-comparison.

## Scope and reduction

Fix the base and write \(M(x)\) for the base words confusable with
an outside word \(x\). Two distinct words are confusable if each
coordinate differs by zero or a single step around the seven-cycle.
The native code rebuilds these neighbor sets from all 16,440
outsiders and all 367 base words. It verifies all base pairs and
checks that every outsider has a neighbor.

Each connected seven-word union can be formed by starting with a
neighbor set containing its least base index, then repeatedly
adjoining a neighbor set that overlaps the current union. The
native search uses packed sorted index sets. For each finished
union, it looks up every eligible neighborhood contained in it.
The compatibility search uses the first degree-four word in a
candidate as an anchor and keeps only compatible choices at each
step. A toy eight-word positive control exercises that search.
Removing the degree-four anchor from the toy must reject it.

The [earlier radius-six receipt](prior-radius-six.json) excludes a
gain with at most six deletions. If an eight-for-seven candidate
had disconnected neighbor components, at least one component
would gain using six or fewer old words. Therefore it is enough
to search the connected seven-word unions. The [earlier
three-conflict receipt](prior-three-conflict.json) covers the
class lacking a degree-four word. Together, the results exclude
a gain from this seed with at most seven deletions when every
selected outsider has at most four conflicts. A 368-word code
outside this finite neighborhood remains open.

## Replay on your machine

Use Python 3.10 or later and a GCC-compatible C++17 compiler. The
fixture, attribution notice and license are bundled. From this
directory run:

    python -I -B run_replay.py base_c7.json clean-replay
    python -I -B verify_summary.py base_c7.json clean-replay/all-roots.jsonl python-initial.json python-four-closure.json
    python -I -B -O verify_summary.py base_c7.json all-roots-final.jsonl python-initial.json python-four-closure.json
    python -I -B verify_summary.py base_c7.json all-roots-damaged.jsonl python-initial.json python-four-closure.json

The bundled [base_c7.json](base_c7.json) is the fixture called `data/base_c7.json` in the original attribution notice. The notice also describes tools in the upstream project. This packet supplies its own C++ and Python checks.

The first three commands must exit zero. The damaged copy changes
both the count at root zero and the headline total and must exit
one. The saved fresh native replay matches SHA-256
`2f4087b239e72125d5b00551267f5f614e5e65c15e42db941d362feceb87b7dd`.
The wrapper uses the compiler's own runtime directory in the child
process on Windows. An earlier invocation with mixed runtime
libraries failed before generating an authentic receipt.

For a full Python rerun use:

    python -I -B search_rooted_four.py base_c7.json --checkpoint new-python.json --seconds-per-root 45

All status and coverage claims refer to the stated pinned input.
This packet is a public, finite reproduction. It does not claim a global
368-word impossibility result, cover other seeds or move classes, or replace
specialist review of the reduction. The bundled `LICENSE` and `NOTICE` govern
the redistributed fixture and source.

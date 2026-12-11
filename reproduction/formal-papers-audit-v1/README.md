# Audit of formal-papers notes: independent checks, Lean replays, and a sort by how much each matters

The corpus contains Lean proofs of the negations of the statements its notes name. The project says its notes should not be read as claims of errors in the papers (formal-papers README at `b7acf701`). This folder checks a sample of those notes independently. Where we compared a formalization with the printed statement line by line, the comparison is recorded in `fidelity/`; the results are not a random sample. The rest is a sort of the sample by how much each discrepancy matters.

**Who did this.** The first readers, scripts, Lean replays and reruns in this folder were produced by AI models of one model family, directed by one person who is a software developer and not a mathematician. A separate model family performed the blind second reads. No mathematician has reviewed the classes.

## Derived view

This public view keeps the evidence and byte-level checks while withholding model and vendor names. The readers, scripts and reruns were produced by AI models of one model family, directed by one person who is not a mathematician. The original files remain private; the table below records their hashes so the mapping can be shown without putting those names in this view.

| file | original SHA-256 (pre-release audit commit, not published) | derived SHA-256 (before this table for README) |
|---|---|---|
| fidelity/1305.1022.md | 8890d76ef43e35e1b338ea65a679e905721cee02556d70c61d4a2e67f046b6a7 | 0941969b8f1d60ea46d983c0c3b03df740cb9e1d3b7adf4db4aa0de5b29049fd |
| fidelity/1502.01824.md | bfe8ab127f3c8d939977eff2ea82e14273481ea154402c8f7b7af95b39075a4a | f9b08d203547228df3567204ab9ba2971e7ebe590eaa656510e947dabaf69059 |
| fidelity/2102.03576.md | 1bdb6b16dda14659595611ecf3bb55ccbfac4c1a436c9c2a3379532f01febe27 | a9f84ffc6c0801a6faa81cf87dd0863d83b26e32ce92dad010f6966dd57fee68 |
| fidelity/2107.07912.md | 7fa3fb348ac09f38edc77769603c04d4b1d8cc94488d6e0016907bf7b6755a7b | 7075eb0c28df66db615a222955f23ba81655d8ffbd70bef1111f6379622619c5 |
| fidelity/2204.10489.md | 6ee038cdd480ed3c47ece57087c2db5f78be0b3f07a4cb8f74c45a4320cc3539 | 79cad2ee0dad499fd9882d7c8480019e667606a639d52854420c986ca52f5685 |
| fidelity/2205.13752.md | 62680c50db3dfa36126033038d5c60326f3b640488b5131c545b1e51186d5afc | 3c06c166388a6ed3fb0b5472d4e7b93e064bc9c8f8f8e14ce726d3c1dccccacd |
| fidelity/2208.03398.md | 968fef16956c8b1034411ccd0571889b80bc0d7f8c0f4f00e057d05a57bad0a9 | 3fc0d68501513b77a85b833c6918c3ca90ff7787b38c8b1b02699236252bb100 |
| fidelity/2209.12960.md | 846876b8c38c14d3d9dee96a411fe06fa42d237aa0d871b3dcc183a1a39e9903 | 940bf3d37fabcde470a15fcd4f82afa332e045e5fd43b90969c16f3c20039942 |
| fidelity/2212.08288.md | 6a3d8880b27416c3bbcfb999bc0840dbaa3f357a7582a6b22e909913b1002320 | ac63a366ec904d9fda03598fc5c2bb8f6b5ac87d77b517875ae8b5d5b29e59e6 |
| fidelity/2302.09660.md | 50549f29392bbaff5f3238998d6db8d7aab069b830d71afc590982ea5e81b2c1 | 829bde5bc88c28b559719b5c7084013a66d50678d77e8d81da12b6170d6348b4 |
| fidelity/2304.04001.md | 6b29dfdeb1b5c9d83eec37fcca4db77ea037be5eb7c35fd76633668090c57a51 | 2a9e5b249cc568d62512cb6f72fea9ce5932e291e72c5ac8e85cf32c780b2c68 |
| fidelity/2305.03690.md | 2833e12e422a3a12f6084b402bc534dd05325f6aad1052023c27f52b39e8cc97 | e3d8472c4a6106f2fc7d7b16bf92e5548b312ca9092890b739c86b481fad1389 |
| fidelity/2305.17466.md | d9acf031265e336852c98a0e42c0e661aeaabab380ef4892476d1c977e4e9eac | 1ecfa742b3097ea3bf1d4c601aecea0ebfb233b3c5fa88eccaa1e5f1226673ba |
| fidelity/2312.07566.md | ba1accf7a874fce56cc432f23ac45f3f192a7ae956f3cf191062359c034fdded | e708cd2a23e30e12d4a35807e4400201801638bab95a8bedf57f46258e5e1c28 |
| README.md | 815a0f4b1bf45f9168f007ee8289eb84de94ba65b478f4c37d4a014b8d23ce70 | e1fcb1e9e77f998800b6958dd24c9f0bb92c16b7737101f07df9b1dcd7c23fcf |
| rows/READER_BRIEF.md | ce9f1be9b4bb75c0cbddcba8f5c6c59b6d8fcabb83934b866ff5791628d1b609 | 692b5c2c0d27842d4a3d6a85bf49644cbd25e4c23d5b656a409a2b474623b2ee |
| rows/rows.csv | 9ee5be0a8d579c4f7c112ffa7d8e96e7e3ac7c93abd30285c2d2f41426d2ab08 | c011124f8cbd41fc02892aaf96a1aa45325000963a171b6f252c351bc46b3859 |
| rows/rows.jsonl | 38ea34c5e2962189af3e9a948b03846453a668e1a42b92e2ad2396caa4ef38eb | 4c91a9b387669140eabb3b7f871de1b0ab5768bbc4328b528eded515c8d17d35 |
| rows/second-reader.jsonl | 6aed2eebb408f2def25b205329a30f3c03f343385a4f3961ab29a09ccb0ba42e | 34a18151a678564ede5e037dd7d7e830142f612906fee6047a4919a3936dd936 |
| sample/first-draw-40.json | 252bb3085a440560977591a082aef24fc874d9637a86ae044f515b01e693de19 | fed73875fe965e741cb80ac830f08b63233e1bbc51b73f3639695431a822df93 |
| sample/second-draw-60.json | 87683c8df9175c6ce3ee923d7bc39bee23843c9d5fa3c365f268028ca61fabcb | c4d4a5ba66f5b533b8cca0b18d3c8dd9e1dc9035f3ac1980e65ef9bd3af31a67 |
## Credit and licence

No Lean file and no note is copied here. Short quotations appear in three places: the theorem statements (`#check` text) in `lean/LEDGER.md` and the Lean statement and definitions quoted in `fidelity/*.md`, and the note headings in `sample/note_signals.jsonl`, all from DeepMind's repositories under their Apache-2.0 licence.

## Run it

From the repository root, with any Python 3.10 or later and no network:

```
python -I -B reproduction/formal-papers-audit-v1/run_all.py --all
```

- `run_all.py --all` verifies `SHA256SUMS`, runs all 20 scripts, rebuilds both draws and the keyword rule, writes the 32-row Lean source list, and checks the 184 standard axiom lines. It prints one result per stage and exits 0 only when all stages pass.
- `reproduce_draw.py` rebuilds the sampling frame and both random draws as one stage of `--all`.
- `rows/check_pins.py --offline --repo-root formal-papers-2024=PATH ...` compares every blob under each sampled `arxiv/<id>/` directory between the 2026-12-07 snapshot, the pinned commit and today's main; omit `--offline` to use the public GitHub tree API. Add `--named` to rerun the issue-named-item check.

## What is here

| Path | What it holds |
| --- | --- |
| `include.json` | The rows this folder shows: arXiv id, script (or none), label, class, `handed_off`, and `checks`. It is generated from the audit table and is the only list the runner reads. `checks` has eight fields per row, one for each check in [`METHOD.md`](METHOD.md) in the same order: `lean_replay`, `independent_check`, `fidelity`, `journal`, `defence`, `later_correction`, `prior_notice_by_others`, `rerun`. They are copied from the audit table's columns (the defence and rerun fields from its Label, Lean and Script columns; "not recorded" where the table says nothing), with the working names of people replaced by roles. Example, row 2212.08288: `lean_replay` is "first replayer replay + second reviewer rerun (same method): standard 3 axioms" and `journal` is "stands in the journal version (Oper. Matrices 18(1), 2024, Proposition 3.1, same statement; read from the publisher's open PDF)". |
| `scripts/<arxiv-id>.py`, `expected/<arxiv-id>.txt` | One independent-check script per row that has one, and the output it printed when recorded. Scripts are byte copies of the originals; a script that arrived with CRLF line endings keeps them, and `.gitattributes` says so. |
| `run_all.py`, `SHA256SUMS` | The one-command replay and the hashes of every file here. |
| `sample/` | The frozen draws, the pool, the keyword rule that selects it as code, and `reproduce_draw.py`. |
| `rows/` | One row per paper of the first draw (`rows.jsonl`, `rows.csv`), the second readers' rows, the settled sort of each draw (`settled.jsonl`, `settled-second-draw.jsonl`), the two blind-family re-read files (`first-family-blind.jsonl`, `second-family.jsonl`), the rulings made afterwards (`rulings.jsonl`), the final class of all 100 (`final.jsonl`, generated), the 100 snapshot pins with read/pinned commits and byte comparison (`pins.csv`), the issue-named-item pin table (`named-items.csv`), the 47-row version-of-record lookup, the counts for the 100 with denominators and intervals (`figures.md`, generated from the settled and blind-family records by `build_figures.py`), and the reader brief. |
| `rows/check_pins.py` | A standard-library, read-only rerun of the sampled-pin and issue-named-item checks. |
| `lean/LEDGER.md` | Per replayed paper: theorem names, the Lean statement, toolchain, the axioms printed, and DeepMind's repository and commit as a link. |
| `lean/results/` and `lean/lean-sources.csv` | The 32 copied probe/output pairs and the source pins generated from the ledger. |
| `fidelity/<arxiv-id>.md` | The comparison of the Lean statement with the paper's printed sentence, for each replayed paper that has one. |
| `METHOD.md` | The eight checks, the verdict words, classes A to E, the sampling frame, what a pass does and does not show, and what is still open. |
| `VERSIONS.md` | The version notes for the lead rows. The complete 47-row lookup is [`rows/version-of-record.md`](rows/version-of-record.md), and its counts are generated into `rows/figures.md`. |
| `metadata-sweep/` | The pinned metadata and DOI sweep record; it is a read-only evidence snapshot, not a fresh network check. |

`rows/pins.csv` records the 2026-12-07 snapshot commit (DeepMind main's last commit at or before 23:59 UTC before reading began), the pinned commit, path, all-blob comparison, and any later commits touching the case for every sampled row. The snapshot column is a reproducible baseline, not a claim about which bytes a reader opened. Four fallback pins were corrected to their case README. Two sampled identifiers were removed upstream on 2026-12-09; they remain historical rows pinned to the snapshot, with the removing commit recorded. `rows/check_pins.py` reruns this comparison on posting day.

## What labels mean

Each row carries the label the audit table gives it today; every label says what is done and what is pending. As of the date of this release, no row had been sent to the paper's authors. The seven lead cases are put to the maintainers in the issue linked from the release notes; no author has been contacted. `handed_off` means sent to the paper's authors, and it is false for every row. Which checks are done for each row is in `checks`.

Each row also carries a class (A to E, as in [`METHOD.md`](METHOD.md)). For a row that is in the sample of 100, `class` is the final class word from `rows/final.jsonl` (for example `A-main` or `E-acknowledged`); for any other row it is the audit table's class. A question mark after a class, for example `A?`, means the statement's role has not been checked against the paper's own words. One row, 2312.07566, is shown only as an example of a note that did not survive comparison with the paper.

## What this does not show

- A script pass shows that the stated computation, on the stated instance, gives the printed result. It reads one arXiv version of each paper, the version the note names. A journal version, a later arXiv version or an erratum may differ; the journal check is recorded per row and is "unknown" until someone has read the version of record.
- A Lean replay shows that DeepMind's file elaborates with the standard three axioms on our machine. It does not show that the file's statement is the paper's sentence; that is the comparison in `fidelity/`. The fidelity files report which formalizations state the printed claim exactly and which differ; they are a shortlist, not a random sample.
- For the 47 rows in the headline, the published version was found for 20, the final text was read for 9, and two author copies were read (one accepted manuscript and one submitted CWI copy); two of the final texts read changed the statement. Rows whose published version was not read are false as printed in the latest arXiv version only. See [`rows/version-of-record.md`](rows/version-of-record.md).
- The sampling frame is ours: a keyword classification of the note text selects 674 of 2,007 notes. The first stage (note text to signals) was run by a script that was not kept; its output is recorded in `sample/note_signals.jsonl` and the second stage reproduces the 674 from it. A later re-implementation of the first step from the current READMEs, with wording rules fitted to the recorded output, marks 667 of the 674 as key and 24 others; three of the 674 notes are no longer in the repositories. 634 of those, after removing an earlier list of 40, are the pool both draws come from. **Every rate that can be computed from these draws is a rate among notes our rule selects**, from one random draw each, and nothing here states a rate for the corpus as a whole.
- Our rule can select a paper that has no refuted formalized statement behind it. Three such false matches of our rule are known: 2609.38417 (in the first draw of 40) and 2606.12462 and 2607.21276 (in the second draw of 60). Their settled words are in `rows/` and `rows/final.jsonl`. They are not notes of DeepMind's reporting a refutation, and they are not dropped from the draws.
- Both draws were read by two readers each, with a third read where they differed (`rows/`). Rulings made afterwards are in `rows/rulings.jsonl`, and the final class of every paper in `rows/final.jsonl`, which is generated from the readers' settled rows and the rulings.
- The keyword rule's first stage (note text to signals) was run by an earlier script whose source was not kept; `sample/key_rule.py` covers the second stage and the recorded signals are in `sample/note_signals.jsonl`.
- No figure is stated without its denominator. The counts for the 100 papers are in `rows/figures.md`.
- The two sampled notes `2606.27041` and `2610.16323` were removed upstream in formal-papers-2026 commit `b2d9128b4da902729bf0aec3df36784667cc8305` after the 2026-12-07 snapshot; both remain in the sample and are pinned to that snapshot, with the removal recorded.

<!-- GENERATED: reread-summary:start -->
The blind re-read has three scorecard readings: S1 46 of 100, S2 47 of 100, and S3 48 of 100 (all with intervals in `rows/figures.md`).
A family whose own blind reads of a row disagree has no class for that row, so the row is a split; this rule applies to both reader families and was added after the second family's results were seen. The most conservative reading, S1, is adopted.
Intervals are 95% Wilson score intervals for a proportion of 100 (z = 1.96).
On 4 rows, repeated blind reads by the same model family gave different classes.
A row the second family did not read is labelled pending second read and counts in neither A nor B.
<!-- GENERATED: reread-summary:end -->

Limits carried by individual rows:

- 2107.07912: independent check: computed, with the completeness of the search argued. The script ends `VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE`.

- 2205.13752: the Lean statement refutes the three-letter case only; the wording is "fails for three letters".
- 2304.08864: holds under the weighted reading only; the sort puts it in class B because Theorem 13 is not named as a main result.
- 2305.03690: part (i) only.
- 2204.10489: the converse, read literally as the paper's own proof reads it.
- 1502.01824: the comparison is exact for Theorem 2.6, Proposition 2.4 and Corollary 2.8; it cannot tell for the "greedy" claim in Definition 2.2.

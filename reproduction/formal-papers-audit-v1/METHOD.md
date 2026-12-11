# Method

## The eight checks

Each check is recorded separately for every row, in `checks` in `include.json`, so a reader can see which are done and which are missing. The eight, in order: Lean replay, independent check, fidelity, journal version, defence of the authors, later correction by the authors, prior notice by others, rerun. As of the date of this release, no row had been sent to the paper's authors. The seven lead cases are put to the maintainers in the issue linked from the release notes; no author has been contacted. `handed_off` means sent to the paper's authors. A handed-off row would be labelled "passes exhausted; handed off"; it is never labelled "confirmed".

The formal-papers README says the notes "should not be read as claims of errors in the papers" (formal-papers README at `b7acf701`). This audit preserves that boundary.

1. **Lean replay.** Every module in the import closure of DeepMind's Lean file is compiled from source on our machine (Lean 4.36.0, Mathlib and the corpus's own libraries at the pinned commits), then a probe file prints the refuting declaration with `#check` and its axioms with `#print axioms`. The replay passes the axiom test only if the printed list is exactly `propext`, `Classical.choice`, `Quot.sound`. The file's SHA-256 is recorded beside the SHA-256 of the file fetched from GitHub at the corpus commit. See `lean/LEDGER.md`.
2. **Independent check.** A short standard-library script that takes the example the Lean file uses (named, with its source in the Lean file, and fingerprinted in the script), and is written without the Lean proof. It computes what is finite and labels what is argued. This folder reruns all of them (`run_all.py`).
3. **Fidelity comparison.** The paper's printed sentence is quoted next to the Lean statement and the assumptions are searched for. The call is one of EXACT, NARROWER, DIFFERENT or CANNOT TELL. See `fidelity/`. The fidelity files are a shortlist, not a random subset; their calls record which formalizations state the printed claim exactly and which differ. For the 47 rows in the headline, the published version was looked up (found for 20, final text read for 9, author copies only for 2, corrected among those read for 2); these counts come from `rows/version-of-record.md`. Rows whose published version was not read are false as printed in the latest arXiv version only.
4. **Journal version.** The version of record is read and compared. The value is one of: same, changed, preprint-only, unknown. See `VERSIONS.md`.
5. **Defence of the authors.** A pass that reads the paper as its authors would and looks for a reading under which the counterexample no longer applies: an omitted hypothesis, a different object, or a reading the paper's own proof uses. A statement is counted only if the defence fails; the result is recorded per row.
6. **Later correction by the authors.** A search of the authors' later arXiv papers for a correction of the statement.
7. **Prior notice by others.** A search (Crossref, and a web search where it was done) for anyone who has already noticed the problem.
8. **Rerun.** A second, separate reviewer session (an AI model, working from a fresh clone) reruns the scripts and a sample of the Lean replays.

The word for a row is its `label` in `include.json`. It is copied from the audit table, which is the one source of every label, and `handed_off` is true only where the label says so.

## Readers' verdict words

Each paper in both draws (the first 40 and the second 60) was read by two readers, and where the two disagreed a third read settled it. The brief the readers were given is `rows/READER_BRIEF.md`. The record has three layers, each a file a reader can open. (a) What the readers said, settled by the rule above: `rows/settled.jsonl` for the first draw and `rows/settled-second-draw.jsonl` for the second. (b) Rulings made afterwards: `rows/rulings.jsonl`, one row per change, with the date, who ruled (named by role), a description of the evidence, and the reason; each is applied over (a). (c) The final class of every paper: `rows/final.jsonl`, which is generated from (a) and (b) and is never edited by hand; the test `test_final_record_is_generated_from_readers_settled_rows_and_rulings` rebuilds it from (a) and (b) and fails if one row differs. A reader can therefore see what the readers said before a ruling and why it changed. The verdict words are:

- **PUBLISHED-ERROR**: the statement as printed is false on a substantive case, and it is unchanged in the latest arXiv version.
- **FIXED-LATER**: a later arXiv version or the journal version corrects or removes it.
- **MINOR**: false only on a degenerate or boundary case a specialist would exclude without being told, or a typo whose intended reading is clear.
- **MISREAD**: the paper's statement, with its definitions and standing assumptions, is not what the corpus refuted.
- **CANNOT-TELL**: the reader could not decide.

The final classes in `rows/final.jsonl` are the historical settled record. The re-read headline is computed from the two blind-family files in `rows/`, not from a typed historical total.

<!-- GENERATED: reread-summary:start -->
The 26 rows were re-read blind on 2026-12-10 by two reader families. The earlier rulings moved the headline from 51 to 47. After the re-read it is 46 under S1. Of the 6 class-changing rulings, 2 did not survive, 4 are split between the families, and 0 are confirmed by both.
A family whose own blind reads of a row disagree has no class for that row, so the row is a split. This rule applies to both reader families and was added after the second family's results were seen. Of three readings (S1, S2, S3), this release adopts the most conservative, S1.
Intervals are 95% Wilson score intervals for a proportion of 100 (z = 1.96).
Under Amendment 1, S1 is 46 of 100 (95% interval 36.6% to 55.7%); S2 is 47 (37.5% to 56.7%); S3 is 48 (38.5% to 57.7%).
On 4 rows, repeated blind reads by the same model family gave different classes.
Rows pending a second-family read: 9; split rows: 5.
<!-- GENERATED: reread-summary:end -->

## Classes A to E

The sort by how much a statement matters:

- **A**: a main theorem, false as printed in the latest arXiv version, with no acknowledgement found in the sources searched.
- **B**: a supporting result.
- **C**: a real error, but small.
- **D**: depends on how the paper is read; needs another reader.
- **E**: the authors already acknowledge it.

A question mark after a class (for example `A?`) means the statement's role has not been checked against the paper's own words.

## Sampling frame

The frame is a keyword selection made by us, not a list DeepMind published. The 2,007 flagged notes are the recorded output of an earlier keyword pass over the notes; that pass's script and the corpus snapshot it read were not kept. Of 2,007 notes, `sample/key_rule.py` selects 674 (tier "key") from recorded signals; the first stage (note text to signals) was run by a script that was not kept; its output is recorded in `sample/note_signals.jsonl` and the second stage reproduces the 674 from it. A later re-implementation of the first step from the current READMEs, with wording rules fitted to the recorded output, marks 667 of the 674 as key and 24 others; three of the 674 notes are no longer in the repositories. An earlier list of 40 (`sample/top40_ids.txt`, ordered; the "rank" in `lean/LEDGER.md` and `include.json` is the position in it) is removed, leaving a pool of 634 (`sample/pool_ids.txt`). The first draw is `random.Random(20261209).sample(pool, 40)`; the second is `random.Random(20261210).sample(rest, 60)` where `rest` is the pool without the first draw (594 ids). Rows whose `rank` begins `A-r40` came from the first draw. In the frozen sample files, "top40" is that earlier list and "B1" names 31 of its rows; both are excluded together (40 ids). `sample/reproduce_draw.py` rebuilds both draws.

Every rate that could be computed from a draw is a rate among notes our rule selects. Three papers are false matches of the rule, with no refuted formalized statement behind the keyword hit: 2609.38417 (first draw), 2606.12462 and 2607.21276 (second draw).

## How the scripts are run and compared

The proof of each refutation is DeepMind's Lean proof, checked by the kernel, replayed and rerun by us with only the three standard axioms. Our script is not a second proof. It is an independent sanity check that the same example behaves as claimed, written without the Lean, computing what is finite and labelling what is argued. Its job is to catch a formalization that proves something other than the printed sentence, which is what the fidelity comparison and the defence pass also guard.

The first script for 2107.07912 modelled a code of length 8, while its comment described the length-36 object of the Lean file; a review caught it. Since then each script names the source of its object in the Lean file and asserts a fingerprint of it (length, dimension, multiplicities), or prints `FINGERPRINT FAILED:` and exits 1.

The sampled-pin check records DeepMind main's last commit at or before 2026-12-07 23:59 UTC as `snapshot_commit`, the exact commit used for the public link, and every blob below each sampled `arxiv/<id>/` directory. The snapshot is a reproducible baseline, not a claim about which bytes a reader opened. If current main differs, the row remains pinned to the snapshot and is labelled `changed upstream after 2026-12-07`; the touching commits are recorded. If a note was removed, the removal is recorded and the historical row remains pinned to the snapshot. The same check is rerun on posting day with `rows/check_pins.py`.

Every non-blank line a script prints starts with one of `COMPUTED:` (decided by exact computation in that run), `ARGUED:` (a step the script states but does not compute), `READING:` (which reading of the paper a verdict is for), `CONTROL:`, `CONTROL RESULT:`, `CONTROL FAILED:`, `VERDICT:`, `NOT CHECKED:` or `FINGERPRINT FAILED:`. The only exceptions are heading lines (rules of `=` or `-` characters and section titles), each written out exactly in a short list in the test `test_every_printed_line_of_every_script_is_labelled`, which runs every script in `scripts/` and fails on any other line. There is no exception for a line that merely looks like a heading or continues an earlier line. The scripts' print wrapper labels a line printed without a prefix `COMPUTED:`, so the test shows that every line carries a label, not that each `COMPUTED:` line is computed; that is shown only by reading the script. A verdict that depends only on `COMPUTED` lines ends `VERDICT: COUNTEREXAMPLE HOLDS`; one that needs an `ARGUED` step ends `VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE`. Each script also runs its own checking function on a case where the statement is true (`CONTROL:`), and if that control fails it prints `CONTROL FAILED:` with the values it observed and exits 1 with no verdict line.

`run_all.py` runs each script with the interpreter that runs it: `-B -s -X utf8`, an empty working directory, `PYTHONHASHSEED=0`, no network. The recorded outputs were produced on Python 3.12.12. Standard output is compared byte for byte after CRLF is turned into LF. A row passes only if the exit status is 0, the output is identical, and the last `VERDICT` line is the recorded one.

The scripts print exact values or `Fraction`s; where a float is printed it is the correctly rounded conversion of an exact `Fraction` or a `%`-formatted value, not the output of a library function, so it is the same on every platform. The output of every script was identical under hash seeds 0, 1, 2, 3 and a random seed, and on Python 3.12 and 3.14. If a future script prints a value from `math.sqrt`, `math.log` or a similar function, compare its `PASS` or `VERDICT` lines only and say so here.

## What a pass does and does not show

A pass shows that the stated computation, on the stated instance, gives the result its output records. It reads one arXiv version of each paper. It does not read any journal version, later arXiv version or erratum, and it does not show that the paper's claim is an error in the sense the authors meant; the fidelity comparison and the journal check are for that. The 2012.04420 copy was the submitted CWI open version, not the final text.

## Open checks, and the one control that has been run

Item 1 has been run and is reported as it stands. Items 2 to 5 are not done. Until they are, every rate here is a count among notes our rule selects, read by the readers described above.

1. **Reader accuracy.** Reader control (2026-12-10): this was a separate exercise with fresh readers, not the readers of the sample. Twelve statements the corpus proves true as printed, each given a planted false error note, and 12 real errors were read blind by two readers each, with the same brief as the sample.
   - False positives: 0 of 24 reads (95% Wilson interval 0-14%), 0 of 12 statements (0-24%).
   - Real errors caught: 20 of 20 reads where the note showed the error (84-100%); two further real-error items were cut short by our packet and are not counted.
   - Under the prespecified rule over all 24 positive reads: 21 caught, 1 caught as minor, 2 abstentions, 0 missed.
   - All readers are one model family; 12 items bound the rates only loosely.
2. **Selection rule.** The keyword rule may over-select dramatic notes or miss quiet ones. A spot-check of unselected notes that mention a Lean counterexample would bound the misses.
3. **Versions.** For each row: the arXiv version the corpus formalized, the latest arXiv version, and the journal version. `rows/version-of-record.md` lists the 47 headline rows: the published version was found for 20, final text was read for 9, author copies only for 2 (one accepted manuscript and one submitted CWI copy), and two of the final texts read changed the statement. Rows whose published version was not read are false as printed in the latest arXiv version only.
4. **Snapshot.** The corpus changed repeatedly between 2026-12-05 and 2026-12-09. Every number here is for the commits pinned in `lean/LEDGER.md`; it will not match a later state of the live repositories.
5. **Axioms.** A replayed refutation counts only if `#print axioms` shows `propext`, `Classical.choice` and `Quot.sound` and nothing else. That excludes the corpus's axiom-backed "megatheorem" encodings, so no replayed refutation depends on one.

## Line endings of one script

`scripts/2312.15096.py` reached this audit with CRLF (Windows) line endings, while the repository normally stores text with LF. The script is kept byte for byte so that its recorded checksum and its recorded output stay tied to the file as received. `.gitattributes` in this folder marks it `-text -eol` so Git does not rewrite it, and a test checks that every CRLF script is marked. `run_all.py` runs it as it is; Python accepts either line ending.

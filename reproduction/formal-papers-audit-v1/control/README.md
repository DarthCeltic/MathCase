# Reader control (public part)

Reader control (2026-12-10): 12 statements the corpus proves true as printed,
each given a planted false error note, and 12 real errors were read blind by two
readers each, with the same brief as the sample.

- False positives: 0 of 24 reads (95% interval 0-14%), 0 of 12 statements (0-24%).
- Real errors caught: 20 of 20 reads where the note showed the error (84-100%); two further real-error items were cut short by our packet and are not counted.
- Under the prespecified rule over all 24 positive reads: 21 caught, 1 caught as minor, 2 abstentions, 0 missed.
- All readers are AI model readers; 12 items bound the rates only loosely.

`SCORING.md` is the fixed rule and `score.txt` is the recorded output. The
neutral `verdicts.jsonl` lists item, arXiv id, positive/negative kind, reader
slot and verdict. The planted key and note text are intentionally not part of this package.

# Initial six-up width-scan attempt

Date: 2026-11-29 (EST)

Command (run from the packet directory):

```text
python -B scan_six_up_widths.py --output normal.json
```

The transfer scan itself is small, but the requested independent direct
control included `5x12`. That control enumerates `C(60,6) = 50,063,860`
six-site subsets and rescans the torus edge set for every subset. The attempt
was stopped after 8 minutes 45 seconds and about 522 CPU-seconds, before the
producer could write a receipt. No result from this attempt is used as
mathematical evidence; the stopped process is recorded so it is not mistaken
for a missing or failed theorem.

The corrected rerun removes `5x12` from the direct-control list while keeping
the full transfer scan through width 128 and the smaller direct controls. The
transfer results are therefore independently checked at feasible boundary
boards without claiming a direct enumeration that was not completed.

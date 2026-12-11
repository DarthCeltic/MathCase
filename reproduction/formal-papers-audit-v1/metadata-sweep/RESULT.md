# DeepMind formal-papers metadata sweep, 2026-12-10

**Scope:** 24,651 packages in the 25 non-empty `google-deepmind/formal-papers-*` repositories, pinned to main on 2026-12-10 (2022 `135d736e`, 2023 `d677a8a3`, 2024 `1e81b725`, 2025 `6ef9c759`, 2026 `c246d1e2`; the others are in `sweep.py`). For each package, `formalization.yaml` and the README banner were compared with the arXiv export API, and the URL/DOI fields were tested.

**How it was done:** the sweep script ran; every flagged item was then re-fetched by hand from the sources:
- the arXiv API and `/abs/<id>v2` for the version items;
- `gh api` for the yaml at the pinned commit and at the audit pin `d343daaa`;
- the doi.org handle API for each DOI.

## Faults confirmed

| Kind | Packages |
|---|---|
| Pinned version above arXiv's latest (yaml and banner say v2; arXiv has v1 only; `/abs/<id>v2` 404) | 2022: 2203.00659, 2208.03398, 2211.06645. 2211.06645 read "v1" at `d343daaa` and became "v2" in `5f521154` (2026-12-09). |
| Package pins a withdrawal version | 2024: 2410.19205. v5 (2026-02-18, 1 KB) is "withdrawn by" the author; the yaml and banner say v5; the package is still on main. |
| DOI field does not resolve | 15 packages; see the draft issue, section 3. Each DOI was confirmed with the handle API (responseCode 100). The two-value fields are malformed, but each value resolves on its own. 2403.07206 is a typo ("-21" for "_21"). |

## Not faults

- **yaml vs README banner:** 0 disagreements.
- **Wrong id or different paper:** 0 after a hand check of 49 title mismatches (TeX titles versus metadata titles).
- **A newer arXiv version than the pinned one:** 487 packages, listed in `newer_versions.tsv`. This is information only; formal-papers-2022#8 scopes each package to its pinned version.
- **2108.08753** pins v2, whose comment reads "Retraction of the previous version". The pinned version *is* the retraction text, so it is not a stale pin.
- **2203.10271:** an intermediate version was withdrawn; the pinned v5 is a live corrected version.

## Correction to the initial sweep report

The initial sweep counted 0 withdrawn papers, because its check looked for the word "withdraw" in arXiv comments. 2410.19205's comment does not use that word. A narrower re-screen of all comments for withdrawal and retraction wording found it, plus the two non-faults above. The abs pages confirmed which versions are withdrawn. `sweep.py` checks the version and DOI items, but not this withdrawal check.

## Not covered

- About 1,350 older DOIs (mostly 2022–2023) and all DOIs before 2022.
- Individual HEAD requests to `arxiv.org/abs` URLs.
- Whether a withdrawn version is detected anywhere except in the comment wording.
- Any check of the Lean content against arXiv.

The initial sweep also broke the 3-second arXiv spacing rule once and got 429s for about 6 minutes; the script backed off.

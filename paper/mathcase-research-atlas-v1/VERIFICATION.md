# Verification record

- Public MathCase commit: `fcbe089` (source and atlas); baseline evidence tree:
  `88349f2`.
- Source: `paper.tex`; compiled PDF SHA-256 is recorded in `SHA256SUMS`.
- Local compile: Tectonic completed successfully with no TeX errors.
- Repository checks: `python -B -m unittest tests.test_public_release_artifacts`
  passed 6/6 from a clean public-release worktree.
- The paper package manifest has four checked files (PDF, TeX, README, and
  bibliography) and the recorded hashes match the committed bytes.
- Public readback of the atlas, application matrix, source inventory, README,
  and manifest returned HTTP 200 from raw GitHub at `fcbe089`.

These are publication and provenance checks, not independent mathematical
proof review.  The package keeps that limitation explicit.

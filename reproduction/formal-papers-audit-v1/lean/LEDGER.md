# Lean replay ledger

DeepMind's formal-papers project wrote the Lean files named here and the refutations in them
(Apache-2.0). Nothing from those repositories is copied into this folder. Each block pins the
file by repository, corpus commit and path, and gives the SHA-256 of the file as fetched from
GitHub at that commit, so that a reader can fetch the same bytes.

Each block is one independent replay: every module in the target's import closure was compiled
from source, then a probe file printed the declaration with `#check` and its axioms with
`#print axioms`. A replay is one of the five checks in `../METHOD.md`; it does not by itself
make a row handed off.

Replay environment: Lean 4.36.0 (commit 611c117b), Mathlib fc4f59e5, PaperLib 73c76b4b,
TauCeti d91980bd, one shared source tree, `lean -o` per module with the package's own options.
A theorem passes the axiom test only when the printed list is exactly `propext`,
`Classical.choice`, `Quot.sound`. Many of the statements below are of the form `¬∀ ...` or
`∃ ...`: they are the counterexample itself, not a proof of the paper's claim.

Build and probe times are wall-clock seconds on one machine; they are not a claim about speed.

Corpus repositories pinned by these replays (the Lean files were read from a clone at these commits):

| Repository | Commit | Commit time (UTC) |
| --- | --- | --- |
| [google-deepmind/formal-papers-2013](https://github.com/google-deepmind/formal-papers-2013/tree/75d5e89d3d3b37feb1da59346fcfed71114c701d) | `75d5e89d3d3b37feb1da59346fcfed71114c701d` | 2026-12-07T18:15:34Z |
| [google-deepmind/formal-papers-2014](https://github.com/google-deepmind/formal-papers-2014/tree/4a734ab6b32d9fc5351b262f9f455f990c89465a) | `4a734ab6b32d9fc5351b262f9f455f990c89465a` | 2026-12-07T18:15:44Z |
| [google-deepmind/formal-papers-2015](https://github.com/google-deepmind/formal-papers-2015/tree/f11405880cc937c0656bb73eeb2af13a0a11acce) | `f11405880cc937c0656bb73eeb2af13a0a11acce` | 2026-12-07T18:14:47Z |
| [google-deepmind/formal-papers-2021](https://github.com/google-deepmind/formal-papers-2021/tree/004978f6b3c53f11d0c073f7d55999ab54f90b82) | `004978f6b3c53f11d0c073f7d55999ab54f90b82` | 2026-12-07T18:56:47Z |
| [google-deepmind/formal-papers-2022](https://github.com/google-deepmind/formal-papers-2022/tree/d343daaa9e0175b64d7e7866e28c54f56cff8470) | `d343daaa9e0175b64d7e7866e28c54f56cff8470` | 2026-12-07T18:56:56Z |
| [google-deepmind/formal-papers-2020](https://github.com/google-deepmind/formal-papers-2020/tree/836e7da9aa1f9c204f06f32fbd3ddaf62ebe5a42) | `836e7da9aa1f9c204f06f32fbd3ddaf62ebe5a42` | pinned replay commit |
| [google-deepmind/formal-papers-2023](https://github.com/google-deepmind/formal-papers-2023/tree/1e0b608323a5860a2ef6a01a9333cda5214e44a7) | `1e0b608323a5860a2ef6a01a9333cda5214e44a7` | 2026-12-07T18:31:05Z |
| [google-deepmind/formal-papers-2024](https://github.com/google-deepmind/formal-papers-2024/tree/8c34f76dd2f3b34eb1690de3e4c723a8941a48f1) | `8c34f76dd2f3b34eb1690de3e4c723a8941a48f1` | 2026-12-07T19:01:06Z |

---

## Rank 1. arXiv 2107.07912 (Ball and Dixon, code equivalence). First batch of replays.

- Corpus: [formal-papers-2021](https://github.com/google-deepmind/formal-papers-2021/tree/004978f6) at `004978f6`, `arxiv/2107.07912/`
- Closure: 37 modules, 0 failures.
- File: `Papers/arxiv_2107_07912/MainThmCounterexample.lean`, SHA-256 `63bcda70226e0dec8f44a6579cd1c83ea11b177b910ba87acb2ef6531e793e76`
  (second file `CodeEquivalence.lean` `207be896656bc8209322c09b2a5ce94361da39c9d91daf4fd20d894ef6601de8`).
- Theorem: `Papers.arxiv_2107_07912.not_mainthm`
  `¬∀ {F} [Field F] [Fintype F] [DecidableEq F] {ι} [Fintype ι] (A B : TauCeti.LinearCode F ι), IsCodeEquivalent ↑A ↑B ↔ TauCeti.IsSemilinearEquivalent A B`
  Axioms: `[propext, Classical.choice, Quot.sound]`. Probe time 10 s.
- Second theorem: `not_additivelemma` (Lemma 2: `¬∀ ... shiftPerm (σ i) additive` under the stated hypotheses). Same three axioms.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).


## Rank 40. arXiv 1310.5351. Topological entropy and stability of linear switched systems. Group C or B1 row; journal status not looked up.

- Corpus: formal-papers-2013 at `75d5e89d`, `arxiv/1310.5351/`
- `Papers/arxiv_1310_5351/Counterexample.lean` SHA-256 `0fb7b4f95b75c90d8d9eb1fc376d756df9b0446eff7709513b866c0046ac66ba`; gh SHA `0fb7b4f95b75c90d8d9eb1fc376d756df9b0446eff7709513b866c0046ac66ba` (match).
- `Papers/arxiv_1310_5351/MainRefutation.lean` SHA-256 `e03f7925e6655d5e27998a3986581a2f57fb2a09634006e4e36ba9a05ee60e34`; gh SHA `e03f7925e6655d5e27998a3986581a2f57fb2a09634006e4e36ba9a05ee60e34` (match).
- Closure: 434 modules, 0 failures. Build 1463 s, probe 36 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_1310_5351.not_isGUES_ceA`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_1310_5351.not_isGUES_ceA : ¬Papers.arxiv_1310_5351.IsGUES Papers.arxiv_1310_5351.ceA`
  - `Papers.arxiv_1310_5351.not_proposition1_forall_switching`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_1310_5351.not_proposition1_forall_switching : ¬∀ (P ι : Type) [Finite P] [Nonempty P] [inst : Fintype ι] [inst_1 : DecidableEq ι] [inst_2 : Nonempty ι] (A A_m A_h : P → Matrix ι ι ℝ) (X K : Set (EuclideanSpace ℝ ι)) [inst_3 : ChartedSpace (EuclideanHalfSpace (Fintype.card ι)) ↑X], (∃ p q, A p ≠ A q) → (∀ (p : P), (A p).IsHurwitzStable) → Papers.arxiv_1310_5351.IsLeviMalcevDecomp A A_m A_h → Nontrivial ↥(LieAlgebra.radical ℝ ↥(Papers.arxiv_1310_5351.generatedLieAlgebra A)) → (∃ h, LieAlgebra.IsSemisimple ℝ ↥h ∧ Nontrivial ↥h ∧ IsCompl (↑(LieAlgebra.radical ℝ ↥(Papers.arxiv_1310_5351.generatedLieAlgebra A))) h.toSubmodule ∧ ∀ (p : P), ∃ y, ↑↑y = A_h p) → IsManifold (modelWithCornersEuclideanHalfSpace (Fintype.card ι)) ↑⊤ ↑X → ContMDiff (modelWithCornersEuclideanHalfSpace (Fintype.card ι)) (modelWithCornersSelf ℝ (EuclideanSpace ℝ ι)) (↑⊤) Subtype.val → IsCompact X → IsConnecte ...`
  - `Papers.arxiv_1310_5351.not_proposition1_literal`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_1310_5351.not_proposition1_literal : ¬∀ (P ι : Type) [Finite P] [Nonempty P] [inst : Fintype ι] [inst_1 : DecidableEq ι] [inst_2 : Nonempty ι] (A A_m A_h : P → Matrix ι ι ℝ) (X K : Set (EuclideanSpace ℝ ι)) [inst_3 : ChartedSpace (EuclideanHalfSpace (Fintype.card ι)) ↑X] (σ : ℝ → P), (∃ p q, A p ≠ A q) → (∀ (p : P), (A p).IsHurwitzStable) → Papers.arxiv_1310_5351.IsLeviMalcevDecomp A A_m A_h → Nontrivial ↥(LieAlgebra.radical ℝ ↥(Papers.arxiv_1310_5351.generatedLieAlgebra A)) → (∃ h, LieAlgebra.IsSemisimple ℝ ↥h ∧ Nontrivial ↥h ∧ IsCompl (↑(LieAlgebra.radical ℝ ↥(Papers.arxiv_1310_5351.generatedLieAlgebra A))) h.toSubmodule ∧ ∀ (p : P), ∃ y, ↑↑y = A_h p) → IsManifold (modelWithCornersEuclideanHalfSpace (Fintype.card ι)) ↑⊤ ↑X → ContMDiff (modelWithCornersEuclideanHalfSpace (Fintype.card ι)) (modelWithCornersSelf ℝ (EuclideanSpace ℝ ι)) (↑⊤) Subtype.val → IsCompact X → IsConne ...`
- Fidelity, standing-assumption search, journal version, prior notice, second-method script, replay rerun: not done.

---

## Rank 15. arXiv 2010.05548. arXiv 2010.05548 (title not in the README). Group C or B1 row; journal status not looked up.

- Corpus: formal-papers-2020 at `836e7da9`, `arxiv/2010.05548/`
- `Papers/arxiv_2010_05548/Hypersurfaces.lean` SHA-256 `60d2712799ac831594414e5a08ed28967dc8ae5fcb96a53bd904be4ba5702e3f`; gh SHA `60d2712799ac831594414e5a08ed28967dc8ae5fcb96a53bd904be4ba5702e3f` (match).
- Closure: 552 modules, 0 failures. Build 2849 s, probe 17 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2010_05548.not_isSemiParallelHypersurface_of_covDeriv_xi`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2010_05548.not_isSemiParallelHypersurface_of_covDeriv_xi : ∀ {E_M : Type u_1} {H_M : Type u_2} {M : Type u_3} {E_N : Type u_4} {H_N : Type u_5} {N : Type u_6} [inst : NormedAddCommGroup E_M] [inst_1 : NormedSpace ℝ E_M] [inst_2 : FiniteDimensional ℝ E_M] [inst_3 : TopologicalSpace H_M] (I_M : ModelWithCorners ℝ E_M H_M) [inst_4 : TopologicalSpace M] [inst_5 : ChartedSpace H_M M] [I_M.Boundaryless] [T2Space M] [inst_8 : IsManifold I_M (↑⊤) M] [inst_9 : Bundle.RiemannianBundle fun x => TangentSpace I_M x] [inst_10 : IsContMDiffRiemannianBundle I_M (↑⊤) E_M fun x => TangentSpace I_M x] [inst_11 : NormedAddCommGroup E_N] [inst_12 : NormedSpace ℝ E_N] [inst_13 : FiniteDimensional ℝ E_N] [inst_14 : TopologicalSpace H_N] {I_N : ModelWithCorners ℝ E_N H_N} [inst_15 : TopologicalSpace N] [inst_16 : ChartedSpace H_N N] [inst_17 : T2Space N] [inst_18 : IsManifold I_N (↑⊤) N] [inst_19  ...`
- Fidelity, standing-assumption search, journal version, prior notice, second-method script, replay rerun: not done.

---

## Rank 31. arXiv 2212.02862. Locally product-like statistical manifolds and their hypersurfaces. Group C or B1 row; journal status not looked up.

- Corpus: formal-papers-2022 at `d343daaa`, `arxiv/2212.02862/`
- `Papers/arxiv_2212_02862/AmbientCurvature.lean` SHA-256 `668074282c2a845bd30fddb64a33731f6d7e00eea886d29f09cfab84fbe9f043`; gh SHA `668074282c2a845bd30fddb64a33731f6d7e00eea886d29f09cfab84fbe9f043` (match).
- Closure: 401 modules, 0 failures. Build 4330 s, probe 29 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2212_02862.not_lemma_3_literal_disconnected`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2212_02862.not_lemma_3_literal_disconnected : ∃ M x x_1, ∃ (x_2 : T2Space M) (x_3 : IsManifold (modelWithCornersSelf ℝ (EuclideanSpace ℝ (Fin 2))) (↑⊤) M), ∃ g cov, ∃ (x_4 : cov.ContMDiffCovariantDerivative ↑⊤), ∃ S c, Papers.arxiv_2212_02862.IsLocallyProductLike S cov ∧ S.IsNontrivial ∧ Papers.arxiv_2212_02862.IsConstantCurvature g cov c ∧ c ≠ 0`
- Fidelity, standing-assumption search, journal version, prior notice, second-method script, replay rerun: not done.

---

## Rank 8. arXiv 2305.17814. arXiv 2305.17814 (title not in the README). Group C or B1 row; journal status not looked up.

- Corpus: formal-papers-2023 at `1e0b6083`, `arxiv/2305.17814/`
- `Papers/arxiv_2305_17814/PlanarDisproof.lean` SHA-256 `a8590f64a1b825c9f37abf8fad5f8b6c931775588a675e9313e2a1568b27358a`; gh SHA `a8590f64a1b825c9f37abf8fad5f8b6c931775588a675e9313e2a1568b27358a` (match).
- Closure: 144 modules, 0 failures. Build 1334 s, probe 54 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2305_17814.counterexample14Graph_isBipartite`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2305_17814.counterexample14Graph_isBipartite : Papers.arxiv_2305_17814.counterexample14Graph.IsBipartite`
  - `Papers.arxiv_2305_17814.counterexample14Graph_isRegularOfDegree_three`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2305_17814.counterexample14Graph_isRegularOfDegree_three : Papers.arxiv_2305_17814.counterexample14Graph.IsRegularOfDegree 3`
  - `Papers.arxiv_2305_17814.counterexample14Graph_isVertexConnected_three`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2305_17814.counterexample14Graph_isVertexConnected_three : Papers.arxiv_2305_17814.counterexample14Graph.IsVertexConnected 3`
  - `Papers.arxiv_2305_17814.counterexample14Graph_isWagnerPlanar`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2305_17814.counterexample14Graph_isWagnerPlanar : Papers.arxiv_2305_17814.counterexample14Graph.IsWagnerPlanar`
  - `Papers.arxiv_2305_17814.not_isAlphaGraph_counterexample14Graph`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2305_17814.not_isAlphaGraph_counterexample14Graph : ¬Papers.arxiv_2305_17814.IsAlphaGraph Papers.arxiv_2305_17814.counterexample14Graph`
- Fidelity, standing-assumption search, journal version, prior notice, second-method script, replay rerun: not done.

---

## Rank 16. arXiv 2312.16651. The kernel-subdivision number of a digraph. Group C or B1 row; journal status not looked up.

- Corpus: formal-papers-2023 at `1e0b6083`, `arxiv/2312.16651/`
- `Papers/arxiv_2312_16651/MonochromaticCycles.lean` SHA-256 `87f3407859c51777940de3c27616b7c862c498ca759a6c926dbf99dff4d35f04`; gh SHA `87f3407859c51777940de3c27616b7c862c498ca759a6c926dbf99dff4d35f04` (match).
- `Papers/arxiv_2312_16651/MonochromaticUnicyclic.lean` SHA-256 `3b8eedadd72f20fc1546943e25cc21e76c1907822528cd9f50dbc7d377d13474`; gh SHA `3b8eedadd72f20fc1546943e25cc21e76c1907822528cd9f50dbc7d377d13474` (match).
- `Papers/arxiv_2312_16651/PithayaDigraphs.lean` SHA-256 `291778fc668f8a8fafbd4b3e55a9b63f0b9f6e29892d90c18ed8c2ef751dac8f`; gh SHA `291778fc668f8a8fafbd4b3e55a9b63f0b9f6e29892d90c18ed8c2ef751dac8f` (match).
- `Papers/arxiv_2312_16651/SplitRootProduct.lean` SHA-256 `92f4e6b519f7d1bbc8e6951e254a1bfa44f7f47aeb39eb34d8b52c8ccf3de8d7`; gh SHA `92f4e6b519f7d1bbc8e6951e254a1bfa44f7f47aeb39eb34d8b52c8ccf3de8d7` (match).
- `Papers/arxiv_2312_16651/Tournaments.lean` SHA-256 `c2fe51cbadfc406af98abf3a6400ac9cc4380c82e325701f833246f6250127c2`; gh SHA `c2fe51cbadfc406af98abf3a6400ac9cc4380c82e325701f833246f6250127c2` (match).
- `Papers/arxiv_2312_16651/TriangularGridTwo.lean` SHA-256 `69730aaeb33922c81f25963d45c2387bf521492c238860677977486bc03ae14b`; gh SHA `69730aaeb33922c81f25963d45c2387bf521492c238860677977486bc03ae14b` (match).
- Closure: 651 modules, 0 failures. Build 2445 s, probe 52 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2312_16651.not_forall_directedCycle_hasHKernel_of_not_isHeterochromatic`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_directedCycle_hasHKernel_of_not_isHeterochromatic : ¬∀ (n : ℕ) (C : Type) [Finite C] (Dc : Papers.arxiv_2312_16651.HColoredDigraph (Fin n) C), Nonempty (Fin n) → Dc.digraph.IsLoopless → Dc.digraph = Digraph.directedCycle n → ¬Papers.arxiv_2312_16651.IsHeterochromatic Dc → Papers.arxiv_2312_16651.HasHKernel (Papers.arxiv_2312_16651.monochromaticColorDigraph C) Dc`
  - `Papers.arxiv_2312_16651.not_forall_pithayaDigraph_kernelSubdivisionNumber_eq`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_pithayaDigraph_kernelSubdivisionNumber_eq : ¬∀ (n : ℕ) (p : Fin (n - 1) → ℕ), 2 ≤ n → (∀ (i : Fin (n - 1)), 2 < p i) → Papers.arxiv_2312_16651.kernelSubdivisionNumber (Papers.arxiv_2312_16651.pithayaDigraph p) = n`
  - `Papers.arxiv_2312_16651.not_forall_pithayaDisplayDigraph_kernelSubdivisionNumber_eq`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_pithayaDisplayDigraph_kernelSubdivisionNumber_eq : ¬∀ (n : ℕ) (p : Fin (n - 1) → ℕ), 2 ≤ n → (∀ (i : Fin (n - 1)), 2 < p i) → Papers.arxiv_2312_16651.kernelSubdivisionNumber (Papers.arxiv_2312_16651.pithayaDisplayDigraph p) = n`
  - `Papers.arxiv_2312_16651.not_forall_splitRootProduct_hKernelSubdivisionNumber_le_sum`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_splitRootProduct_hKernelSubdivisionNumber_le_sum : ¬∀ (m : ℕ) (VJ V VC : Type) [Finite VJ] [Nonempty VJ] [Finite V] [Nonempty V] [Finite VC] (VG : Fin m → Type) [∀ (i : Fin m), Finite (VG i)] [∀ (i : Fin m), Nonempty (VG i)] (T : Digraph VJ) (v : Fin m → VJ) (G : (i : Fin m) → Digraph (VG i)) (attach : (i : Fin m) → { w // T.Adj (v i) w } ⊕ { u // T.Adj u (v i) } → VG i) (Dc : Papers.arxiv_2312_16651.HColoredDigraph V VC) (e : Dc.digraph.Iso (Papers.arxiv_2312_16651.splitRootDigraph T v G attach)), 1 ≤ m → Function.Injective v → (∀ (i : Fin m), Function.Injective (attach i)) → T.IsRootedTree → T.IsOrientedTree → Dc.digraph.IsLoopless → (∀ (i : Fin m), (G i).IsLoopless ∧ (G i).IsStronglyConnected) → Papers.arxiv_2312_16651.hKernelSubdivisionNumber (Papers.arxiv_2312_16651.monochromaticColorDigraph VC) Dc ≤ ∑ i, Papers.arxiv_2312_16651.hKernelSubdivisionN ...`
  - `Papers.arxiv_2312_16651.not_forall_splitRootProduct_monochromaticSubdivisionNumber_le_sum`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_splitRootProduct_monochromaticSubdivisionNumber_le_sum : ¬∀ (m : ℕ) (VJ V VC : Type) [Finite VJ] [Nonempty VJ] [Finite V] [Nonempty V] [Finite VC] (VG : Fin m → Type) [∀ (i : Fin m), Finite (VG i)] [∀ (i : Fin m), Nonempty (VG i)] (T : Digraph VJ) (v : Fin m → VJ) (G : (i : Fin m) → Digraph (VG i)) (attach : (i : Fin m) → { w // T.Adj (v i) w } ⊕ { u // T.Adj u (v i) } → VG i) (Dc : Papers.arxiv_2312_16651.HColoredDigraph V VC) (e : Dc.digraph.Iso (Papers.arxiv_2312_16651.splitRootDigraph T v G attach)), 1 ≤ m → Function.Injective v → (∀ (i : Fin m), Function.Injective (attach i)) → T.IsRootedTree → T.IsOrientedTree → Dc.digraph.IsLoopless → (∀ (i : Fin m), (G i).IsLoopless ∧ (G i).IsStronglyConnected) → Papers.arxiv_2312_16651.monochromaticSubdivisionNumber Dc ≤ ∑ i, Papers.arxiv_2312_16651.monochromaticSubdivisionNumber { digraph := G i, color := fun  ...`
  - `Papers.arxiv_2312_16651.not_forall_tournament_kernelSubdivisionNumber_eq_choose_two`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_tournament_kernelSubdivisionNumber_eq_choose_two : ¬∀ (V : Type) [Finite V] [Nonempty V] (T : Digraph V), T.IsTournament → Papers.arxiv_2312_16651.kernelSubdivisionNumber T = T.absorbingNumber.choose 2`
  - `Papers.arxiv_2312_16651.not_forall_tournament_kernelSubdivisionNumber_eq_sum`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_tournament_kernelSubdivisionNumber_eq_sum : ¬∀ (V : Type) [Finite V] [Nonempty V] (T : Digraph V), T.IsTournament → Papers.arxiv_2312_16651.kernelSubdivisionNumber T = ∑ i ∈ Finset.Icc 1 (T.absorbingNumber - 1), i`
  - `Papers.arxiv_2312_16651.not_forall_triangularGrid_four_eq_ceil_half`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_triangularGrid_four_eq_ceil_half : ¬∀ (n : ℕ), 1 < n → Papers.arxiv_2312_16651.kernelSubdivisionNumber (Papers.arxiv_2312_16651.triangularGrid n 4) = (n + 1) / 2`
  - `Papers.arxiv_2312_16651.not_forall_triangularGrid_four_mul_add_two_eq`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_triangularGrid_four_mul_add_two_eq : ¬∀ (k n : ℕ), 1 ≤ k → 1 < n → Papers.arxiv_2312_16651.kernelSubdivisionNumber (Papers.arxiv_2312_16651.triangularGrid n (4 * k + 2)) = k + (n + 1) / 2`
  - `Papers.arxiv_2312_16651.not_forall_triangularGrid_four_mul_eq`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_triangularGrid_four_mul_eq : ¬∀ (k n : ℕ), 1 ≤ k → 1 < n → Papers.arxiv_2312_16651.kernelSubdivisionNumber (Papers.arxiv_2312_16651.triangularGrid n (4 * k)) = k + (n + 1) / 2`
  - `Papers.arxiv_2312_16651.not_forall_triangularGrid_two_eq_ceil_half`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_triangularGrid_two_eq_ceil_half : ¬∀ (n : ℕ), 1 < n → Papers.arxiv_2312_16651.kernelSubdivisionNumber (Papers.arxiv_2312_16651.triangularGrid n 2) = (n + 1) / 2`
  - `Papers.arxiv_2312_16651.not_forall_triangularGrid_two_four_eq_ceil_half`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_triangularGrid_two_four_eq_ceil_half : ¬∀ (n m : ℕ), 1 < n → m = 2 ∨ m = 4 → Papers.arxiv_2312_16651.kernelSubdivisionNumber (Papers.arxiv_2312_16651.triangularGrid n m) = (n + 1) / 2`
  - `Papers.arxiv_2312_16651.not_forall_uniciclo_of_even_nonhetero`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_uniciclo_of_even_nonhetero : ¬∀ (V C : Type) [inst : Fintype V] [Finite C] [Nonempty V] (Dc : Papers.arxiv_2312_16651.HColoredDigraph V C) (L : List V), Dc.digraph.IsLoopless → Dc.digraph.IsOriented → Dc.digraph.toSimpleGraphInclusive.Connected → (∃ a b, Dc.digraph.Adj a b ∧ (a, b) ∈ Papers.arxiv_2312_16651.cycleArcSet L ∧ (Dc.digraph.toSimpleGraphInclusive.deleteEdges {s(a, b)}).IsTree) → Dc.digraph.IsDirectedCycle L → (∀ (L' : List V), Dc.digraph.IsDirectedCycle L' → L' ~r L) → Even L.length → ¬Papers.arxiv_2312_16651.IsHeterochromatic Dc → (¬∀ v ∈ L, Dc.digraph.outDegree v = 1) → Papers.arxiv_2312_16651.HasHKernel (Papers.arxiv_2312_16651.monochromaticColorDigraph C) Dc`
  - `Papers.arxiv_2312_16651.not_forall_uniciclo_of_outDegree_ne_one`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_16651.not_forall_uniciclo_of_outDegree_ne_one : ¬∀ (V C : Type) [inst : Fintype V] [Finite C] [Nonempty V] (Dc : Papers.arxiv_2312_16651.HColoredDigraph V C) (L : List V), Dc.digraph.IsLoopless → Dc.digraph.IsOriented → Dc.digraph.toSimpleGraphInclusive.Connected → (∃ a b, Dc.digraph.Adj a b ∧ (a, b) ∈ Papers.arxiv_2312_16651.cycleArcSet L ∧ (Dc.digraph.toSimpleGraphInclusive.deleteEdges {s(a, b)}).IsTree) → Dc.digraph.IsDirectedCycle L → (∀ (L' : List V), Dc.digraph.IsDirectedCycle L' → L' ~r L) → (¬∀ v ∈ L, Dc.digraph.outDegree v = 1) → Papers.arxiv_2312_16651.HasHKernel (Papers.arxiv_2312_16651.monochromaticColorDigraph C) Dc`
- Fidelity, standing-assumption search, journal version, prior notice, second-method script, replay rerun: not done.
---

## Finished rows not replayed in this package

These rows are recorded in the audit materials but were not completed in the
Lean replay lane: 1810.09359, 2209.07966, 2402.16758, 2403.16360 (stopped at
710 of 1,072 modules), 2407.10455, 2408.12085, 2502.00690 and 2502.13688.
- Label in `../include.json`: pending.

---

## Rank 6. arXiv 2302.09660 (Ait Brik and Boucetta, k-symplectic). First batch of replays.

- Corpus: [formal-papers-2023](https://github.com/google-deepmind/formal-papers-2023/tree/1e0b6083) at `1e0b6083`, `arxiv/2302.09660/`
- Closure: 493 modules, 0 failures.
- File: `Papers/arxiv_2302_09660/CotangentSl2.lean`, SHA-256 `d165cabaf900d030c36d5c6c7af0f94a554480f4bffc8ace95696ccc71ba7868`.
- Theorem: `Papers.arxiv_2302_09660.not_forall_isEmpty_kSymplecticStructure_cotangentSl2`
  `¬∀ (k : ℕ), IsEmpty (KSymplecticStructure k (CotangentLieAlgebra ℝ ↥(LieAlgebra.SpecialLinear.sl (Fin 2) ℝ)))`.
  Axioms standard three. Probe time 17 s.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).
- Label in `../include.json`: defence failed.

---

## Rank 7. arXiv 2304.04001 (Aliev and Rozikov, Möbius, p-adic). First batch of replays.

- Corpus: [formal-papers-2023](https://github.com/google-deepmind/formal-papers-2023/tree/1e0b6083) at `1e0b6083`, `arxiv/2304.04001/`
- Closure: 12 modules, 0 failures.
- File: `Papers/arxiv_2304_04001/Errata.lean`, SHA-256 `a6ddb0d932c5ef74dca3e7c83b44a6535cc73ba241b91c400be256195f32d484`.
- Theorem: `Papers.arxiv_2304_04001.refuted_theorem10b`
  `¬∀ (p) [Fact p.Prime] (a b c x : ℂ_[p]), b ≠ 0 → c ≠ a*b → (a,b,c) ∈ mobiusPadicSetK p → (c-1)^2 + 4*a*b = 0 → x ∉ mobiusFixedPts a b c ∪ mobiusBadSet a b c → Tendsto (fun n => (mobiusFun a b c)^[n] x) atTop (𝓝 ((1-c)/(2*b)))`.
  Axioms standard three. Probe time 51 s (the first probe on this file, includes cache warm-up).
- Witness theorem: `erratum_theorem10b_counterexample`, over ℂ_[3] with a=0, b=1, c=1, x=3: the orbit stays at
  distance at least 3⁻¹ from (1-c)/(2b) = 0. Standard three axioms.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).
- Label in `../include.json`: pending.

---

## Rank 10. arXiv 2212.08288 (Moradi, Gumus, Sababheh, PPT). First batch of replays.

- Corpus: [formal-papers-2022](https://github.com/google-deepmind/formal-papers-2022/tree/d343daaa) at `d343daaa`, `arxiv/2212.08288/`
- Closure: 315 modules, 0 failures.
- File: `Papers/arxiv_2212_08288/AlphaBetaBounds.lean`, SHA-256 `1a4575caa5b07ed2ad9d792bc18d94046eae52d13ad119a3c1ddc36caa62b71b`.
- Theorem: `Papers.arxiv_2212_08288.proposition_l776_disproof`
  `¬∀ (n) (α β : ℝ) (T : Matrix (Fin n) (Fin n) ℂ), 0 < α → IsAlphaBetaNormal α β T → (1/2) • (CFC.sqrt (Tᴴ*T) + CFC.sqrt (T*Tᴴ)) ≤ min (√α)⁻¹ √β • (CFC.sqrt (Tᴴ*T)).posSemidefGeometricMean (CFC.sqrt (T*Tᴴ))`.
  Axioms standard three. Probe time 28 s.
- Witness: `proposition_l776_fin3_counterexample`: T = !![0,0,64; 1,0,0; 0,4,0], α = 1/16, β = 64, with the inequality
  failing.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).
- Label in `../include.json`: pending.

---

## Rank 23. arXiv 2205.13752 (Teimoori Faal, Lyndon-word representable graphs). First batch of replays.

- Corpus: [formal-papers-2022](https://github.com/google-deepmind/formal-papers-2022/tree/d343daaa) at `d343daaa`, `arxiv/2205.13752/`
- Closure: 46 modules, 0 failures.
- File: `Papers/arxiv_2205_13752/CharacterizationAndErrata.lean`, SHA-256 `6b552e4656ec5f04da727d03c1806d3da15810915ad2b9e1bdf090e6bf7c9b57`.
- Theorem: `Papers.arxiv_2205_13752.not_lemma2_ternary`
  `¬∀ (w : List (Fin 3)), 3 ≤ w.length → (∀ a, a ∈ w) → (lyndonGraph w).Connected → ∃ u v, Adj u v ∧ degree u + degree v = w.length`.
  Axioms standard three. Probe time 12 s.
- Also `not_lemma2_ternary_graph` (graph form, N vertices, `IsLyndonRepresentable (Fin 3) G`). Standard three axioms.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).
- Label in `../include.json`: pending.

---

## Rank 35. arXiv 2312.07566 v1 (Ehimwenma et al., red-black double-black removal). Journal reference seen in an arXiv listing: Educational Dimension 59 (2022 layout). Finite case.

- Corpus: [formal-papers-2023](https://github.com/google-deepmind/formal-papers-2023/tree/1e0b6083) at `1e0b6083`, `arxiv/2312.07566/Papers/arxiv_2312_07566/Refutations.lean`
- File SHA-256: `1e7dec324c01cc19f0c85526ff0aa8aabf6e9bb67f2b0bc124275fcff0de74ef`; gh SHA: same (match).
- Closure: 12 modules (5 paper files, 7 small `Cslib` / `CslibFrontier` modules added to the shared tree), 0 failures. Build 159 s, probe 7 s.
- Theorem 1: `Papers.arxiv_2312_07566.RBTree.refuted_symbolicDelete_preserves_isRedBlackTree`
  `¬∀ (t : RBTree ℕ) (x : ℕ), t.IsRedBlackTree → x ∈ t.elements → (symbolicDelete x t).IsRedBlackTree`
  Axioms: `[propext, Classical.choice, Quot.sound]`.
- Theorem 2: `...refuted_symbolicDelete_preserves_blackBalanced`
  `¬∀ t x, t.IsRedBlackTree → x ∈ t.elements → (symbolicDelete x t).BlackBalanced`. Standard three axioms.
- Supporting: `no_rotationFree_recoloring_cexRedNephew` and `..._cexRedSibling` (any tree of the same shape as the plain BST deletion is not a red-black tree). Standard three axioms.
- Witnesses (in the file): a 5-node tree `B(10, B(5), R(20, B(15), B(25)))` (red sibling, Eq. (6)), and a red-nephew tree; deleting key 5.
- Fidelity: see `../fidelity/` where a comparison exists.

- Label in `../include.json`: did not survive comparison.

---

## Rank 29. arXiv 2209.12960 v2 (Ideal spaces). Journal reference seen in an arXiv listing: Comm. Algebra 51(4), 2023. Finite-ish case (hand check in an earlier sort: non-zero-divisor X + a).

- Corpus: [formal-papers-2022](https://github.com/google-deepmind/formal-papers-2022/tree/d343daaa) at `d343daaa`, `arxiv/2209.12960/Papers/arxiv_2209_12960/RegularIdealExamples.lean`
- File SHA-256: `40dd6411a77702be06b61972fff806e0fa5aa2b04cffd872a4f7ec73a3a8474c`; gh SHA: same (match).
- Closure: 12 modules, 0 failures. Build 188 s, probe 12 s.
- Theorem: `Papers.arxiv_2209_12960.not_forall_example2_not_compactSpace_regSet`
  `¬∀ (D : Type) [CommRing D] [IsDomain D], ringKrullDim D = 1 → ∀ (m : Ideal D) [m.IsMaximal], ¬NoetherianSpace (PrimeSpectrum D) → (∀ I : Ideal D, I.FG → I.radical ≠ m) → ¬CompactSpace ↑(regSet (Polynomial D ⧸ example2QuotIdeal D m))`
  Axioms: `[propext, Classical.choice, Quot.sound]`.
- Supporting: `compactSpace_regSet_quot_X_mul : ∀ (m : Ideal D) [m.IsMaximal], CompactSpace ↑(regSet (Polynomial D ⧸ example2QuotIdeal D m))` (so the claimed non-compactness never holds), `refute_example2_not_compactSpace_regSet`. Standard three axioms each. The universal statement also uses `exists_example2_hypotheses` to show the hypotheses are satisfiable (non-vacuous).
- Fidelity: see `../fidelity/` where a comparison exists.

---

## Rank 33. arXiv 1305.1022. Decoding of rational irreducible Goppa codes. No journal reference seen in an arXiv listing. Finite case (GF(8)).

- Corpus: [formal-papers-2013](https://github.com/google-deepmind/formal-papers-2013/tree/75d5e89d) at `75d5e89d`, `arxiv/1305.1022/Papers/arxiv_1305_1022/DecodingRefutation.lean`
- File SHA-256: `18815da5d6b63a23fee226b83e4f51ad8dd2364ab0e345e293d2d6b19ca56d0a`; gh SHA: `18815da5d6b63a23fee226b83e4f51ad8dd2364ab0e345e293d2d6b19ca56d0a` (match).
- Closure: 40 modules, 0 failures. Build 170 s, probe 14 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_1305_1022.gf8_sectionVI_splitting_refuted`: axioms `[propext, Classical.choice, Quot.sound]`
    `gf8_sectionVI_splitting_refuted : ∃ α b L g e, IsPrimitiveRoot α 7 ∧ (∀ (j : Fin 3), b j = α ^ ↑j) ∧ Function.Injective L ∧ (∀ (i : Fin 7), L i ≠ 0) ∧ g.natDegree = 2 ∧ Irreducible g ∧ (∀ (i : Fin 7), Polynomial.eval (L i) g ≠ 0) ∧ hammingNorm e = 1 ∧ ¬∀ (lam : Fin 3), ((Matrix.of fun i j => L j ^ ↑i).mulVec fun j => (algebraMap (ZMod 2) (GaloisField 2 3)) (basisCoordSplit b (fun l => (algebraMap (ZMod 2) (GaloisField 2 3)) (e l) * (Polynomial.eval (L l) g)⁻¹) lam j)) = fun i => (algebraMap (ZMod 2) (GaloisField 2 3)) (basisCoordSplit b ((Matrix.of fun i j => L j ^ ↑i).mulVec fun l => (algebraMap (ZMod 2) (GaloisField 2 3)) (e l) * (Polynomial.eval (L l) g)⁻¹) lam i)`
  - `Papers.arxiv_1305_1022.sectionVI_vandermonde_splitting_refuted`: axioms `[propext, Classical.choice, Quot.sound]`
    `@sectionVI_vandermonde_splitting_refuted : ∀ {E : Type u_1} [inst : Field E] [inst_1 : Algebra (ZMod 2) E] {m r n : ℕ}, 1 ≤ m → 2 ≤ r → 3 ≤ n → ∀ (b : Module.Basis (Fin m) (ZMod 2) E) {L : Fin n → E}, Function.Injective L → ¬∀ (v : Fin n → E) (lam : Fin m), ((Matrix.of fun i j => L j ^ ↑i).mulVec fun j => (algebraMap (ZMod 2) E) (basisCoordSplit b v lam j)) = fun i => (algebraMap (ZMod 2) E) (basisCoordSplit b ((Matrix.of fun i j => L j ^ ↑i).mulVec v) lam i)`
  - `Papers.arxiv_1305_1022.gf8_sectionVIII_decoding_algorithm_refuted`: axioms `[propext, Classical.choice, Quot.sound]`
    `gf8_sectionVIII_decoding_algorithm_refuted : ∃ α b L g e, IsPrimitiveRoot α 7 ∧ (∀ (j : Fin 3), b j = α ^ ↑j) ∧ Function.Injective L ∧ (∀ (i : Fin 7), L i ≠ 0) ∧ g.natDegree = 2 ∧ (1 ≤ g.natDegree ∧ g.natDegree ≤ 7 - 1) ∧ Irreducible g ∧ (∀ (i : Fin 7), Polynomial.eval (L i) g ≠ 0) ∧ hammingNorm e = 1 ∧ hammingNorm e ≤ g.natDegree / 2 ∧ (paperDecodingAlgorithm b L fun j => extendedSyndrome L g e ↑j) ≠ e`
  - `Papers.arxiv_1305_1022.gf8_goppa_standing_hypotheses_nonvacuous`: axioms `[propext, Classical.choice, Quot.sound]`
    `gf8_goppa_standing_hypotheses_nonvacuous : ∃ α b L g, IsPrimitiveRoot α 7 ∧ (∀ (j : Fin 3), b j = α ^ ↑j) ∧ (∀ (i : Fin 7), L i = α ^ ↑i) ∧ Function.Injective L ∧ (∀ (i : Fin 7), L i ≠ 0) ∧ g.natDegree = 2 ∧ (1 ≤ g.natDegree ∧ g.natDegree ≤ 7 - 1) ∧ Irreducible g ∧ (∀ (i : Fin 7), Polynomial.eval (L i) g ≠ 0) ∧ rationalGoppaCode L g ≠ ⊥ ∧ 5 ≤ (↑(rationalGoppaCode L g)).hammingMinDist`
- Notes: Two paper claims refuted in the file: Section VI coordinate splitting (A v^lam = s^lam for the Vandermonde syndrome matrix) and Section VIII decoding algorithm; the file's own non-vacuity theorem shows the Goppa hypotheses are satisfiable over GF(8) with Gamma(GF(8)^x, X^2+X+1).
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).
- Label in `../include.json`: holds, low weight.

---

## Rank 12. arXiv 2102.03576. On quasi-similarity of the multiplication operator on the weighted Bergman space of the unit ball. No journal reference seen in an arXiv listing. Not a small finite check (operator theory).

- Corpus: [formal-papers-2021](https://github.com/google-deepmind/formal-papers-2021/tree/004978f6) at `004978f6`, `arxiv/2102.03576/Papers/arxiv_2102_03576/Disproof.lean`
- File SHA-256: `a88668b31a72e14c8c8c581b3adfa8f2ad0ca6af675838e038997c2e08493688`; gh SHA: `a88668b31a72e14c8c8c581b3adfa8f2ad0ca6af675838e038997c2e08493688` (match).
- Closure: 30 modules, 0 failures. Build 464 s, probe 20 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2102_03576.not_quasiSimilar_mulMonomialOp_directSumMulZOp`: axioms `[propext, Classical.choice, Quot.sound]`
    `@not_quasiSimilar_mulMonomialOp_directSumMulZOp : ∀ {N : ℕ}, 2 ≤ N → ∀ {α : ℝ}, -1 < α → ∀ {n : Fin N → ℕ}, (∀ (i : Fin N), 1 ≤ n i) → (∃ i, 2 ≤ n i) → ¬QuasiSimilar (mulMonomialOp n) (directSumMulZOp α n)`
  - `Papers.arxiv_2102_03576.no_denseRange_intertwiner_mulMonomialOp_to_directSumMulZOp`: axioms `[propext, Classical.choice, Quot.sound]`
    `@no_denseRange_intertwiner_mulMonomialOp_to_directSumMulZOp : ∀ {N : ℕ}, 2 ≤ N → ∀ {α : ℝ}, -1 < α → ∀ {n : Fin N → ℕ}, (∀ (i : Fin N), 1 ≤ n i) → (∃ i, 2 ≤ n i) → ∀ (X : ↥(PaperLib.Complex.WeightedBallBergmanSpace N α) →L[ℂ] DirectSumBergmanSpace α n), DenseRange ⇑X → X ∘SL mulMonomialOp n ≠ directSumMulZOp α n ∘SL X`
  - `Papers.arxiv_2102_03576.not_exists_leftInverse_intertwinerOp`: axioms `[propext, Classical.choice, Quot.sound]`
    `@not_exists_leftInverse_intertwinerOp : ∀ {N : ℕ} (hN : 2 ≤ N) {α : ℝ} (hα : -1 < α) {n : Fin N → ℕ} (hn_pos : ∀ (i : Fin N), 1 ≤ n i) (hn_two : ∃ i, 2 ≤ n i) (j : RemainderIndex n), ¬∃ Z, Z ∘SL intertwinerOp ⋯ hα hn_pos j = ContinuousLinearMap.id ℂ ↥(PaperLib.Complex.WeightedBallBergmanSpace N α)`
  - `Papers.arxiv_2102_03576.not_exists_bounded_reverseIntertwiner`: axioms `[propext, Classical.choice, Quot.sound]`
    `@not_exists_bounded_reverseIntertwiner : ∀ {N : ℕ}, 2 ≤ N → ∀ {α : ℝ} (hα : -1 < α) {n : Fin N → ℕ}, (∀ (i : Fin N), 1 ≤ n i) → (∃ i, 2 ≤ n i) → ∀ (j : RemainderIndex n), ¬∃ Y, ∀ (k : Fin N → ℕ), Y (residueBasisVec hα n j k) = (↑(intertwinerCoeff α n (↑j) k))⁻¹ • monomialBasisVec hα k`
- Notes: Probe imports Disproof.lean and Intertwiner.lean; the SHA shown is for Disproof.lean only (Intertwiner.lean not hashed here). Main theorem: not_quasiSimilar_mulMonomialOp_directSumMulZOp.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

- Second file in the probe: `Intertwiner.lean` SHA-256 `0ae5ffce1c99eb792436ccd8297b9e74e71e6e2a7f82415633c30d03841b54e4` (gh SHA: match).
- Label in `../include.json`: replay and reading.

---

## Rank 3. arXiv 2305.17466. Semiring identities in the semigroup B_0. No journal reference seen in an arXiv listing. Finite case (4-element semiring countermodel).

- Corpus: [formal-papers-2023](https://github.com/google-deepmind/formal-papers-2023/tree/1e0b6083) at `1e0b6083`, `arxiv/2305.17466/Papers/arxiv_2305_17466/Counterexample.lean`
- File SHA-256: `46d8a4c25a16fccaabc09106bc5616f3181c1f88e834189b487a4fe3a1c0a626`; gh SHA: `46d8a4c25a16fccaabc09106bc5616f3181c1f88e834189b487a4fe3a1c0a626` (match).
- Closure: 40 modules, 0 failures. Build 579 s, probe 10 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2305_17466.theorem1_disproof_not_derives`: axioms `[propext, Classical.choice, Quot.sound]`
    `theorem1_disproof_not_derives : ∃ p q, FirstOrder.Language.SatisfiesEquation BrandtB0 p q ∧ ¬FirstOrder.Language.Derives baseAxioms p q`
  - `Papers.arxiv_2305_17466.theorem1_disproof_not_isBasisFor`: axioms `[propext, Classical.choice, Quot.sound]`
    `theorem1_disproof_not_isBasisFor : ¬FirstOrder.Language.IsBasisFor baseAxioms (FirstOrder.Language.addIdempSemiring.finEqTheory BrandtB0)`
  - `Papers.arxiv_2305_17466.theorem1_disproof_model_separating`: axioms `[propext, Classical.choice, Quot.sound]`
    `theorem1_disproof_model_separating : CategoryTheory.Bundled.of CounterexampleSemiring ∈ FirstOrder.Language.modelsFinEquations baseAxioms ∧ CategoryTheory.Bundled.of CounterexampleSemiring ∉ AddIdempSemiring.variety BrandtB0`
  - `Papers.arxiv_2305_17466.theorem1_standing_hypotheses_nonvacuous`: axioms `[propext, Classical.choice, Quot.sound]`
    `theorem1_standing_hypotheses_nonvacuous : Nontrivial BrandtB0 ∧ Fintype.card BrandtB0 = 4 ∧ IsFlatSemiring BrandtB0 ∧ (∀ e ∈ baseAxioms, FirstOrder.Language.SatisfiesEquation BrandtB0 e.snd.1 e.snd.2) ∧ Nontrivial CounterexampleSemiring ∧ Fintype.card CounterexampleSemiring = 4 ∧ (∀ e ∈ baseAxioms, FirstOrder.Language.SatisfiesEquation CounterexampleSemiring e.snd.1 e.snd.2) ∧ (∃ p, ¬IsDegenerate p ∧ IsChain (fun a b => a ≤ b) Set.univ) ∧ ∃ p q, FirstOrder.Language.SatisfiesEquation BrandtB0 p q ∧ ¬IsDegenerate p ∧ ¬IsChain (fun a b => a ≤ b) Set.univ`
  - `Papers.arxiv_2305_17466.lemma6_part3_disproof`: axioms `[propext, Classical.choice, Quot.sound]`
    `lemma6_part3_disproof : ∃ p q, FirstOrder.Language.SatisfiesEquation BrandtB0 p q ∧ ¬IsDegenerate p ∧ ¬IsDegenerate q ∧ p.varFinset = q.varFinset ∧ rareLetters p = rareLetters q ∧ (∃ x ∈ p.varFinset, ∃ y ∈ p.varFinset, Precedes p x y ∧ ¬Precedes q x y) ∧ Precedes p ≠ Precedes q`
- Notes: Covers Theorem 1 (the claimed basis for B_0's identities) and Lemma 6(3). Lemma 5 (separate, an earlier sort calls it MINOR) is a different file (PosetIntersection.lean, lemma5_counterexample_degenerate) and was not replayed here.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank 24. arXiv 1502.01824. Competition graphs of Jaco graphs and the grog number. No journal reference seen in an arXiv listing. Finite case (K3, 48 cases).

- Corpus: [formal-papers-2015](https://github.com/google-deepmind/formal-papers-2015/tree/f1140588) at `f1140588`, `arxiv/1502.01824/`
- `Papers/arxiv_1502_01824/ExamplesAndRefutations.lean` SHA-256 `2fedef5d63afb5d4f74bcd0e7e9cfb1a48e5d5621edde0623074824e47a2e619`; gh SHA `2fedef5d63afb5d4f74bcd0e7e9cfb1a48e5d5621edde0623074824e47a2e619` (match).
- `Papers/arxiv_1502_01824/GrogAlgorithm.lean` SHA-256 `4e6bc0b6fc4a5c60e2a4c8d39550cc8332a212e70decbf986f45459942601acc`; gh SHA `4e6bc0b6fc4a5c60e2a4c8d39550cc8332a212e70decbf986f45459942601acc` (match).
- `Papers/arxiv_1502_01824/PathsAndCycles.lean` SHA-256 `36325e69fcffc95bb0a531e6b100fe694db8ba69e21ac4ce81a26ae8947dcb9d`; gh SHA `36325e69fcffc95bb0a531e6b100fe694db8ba69e21ac4ce81a26ae8947dcb9d` (match).
- Closure: 38 modules, 0 failures. Build 501 s, probe 10 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_1502_01824.not_theorem_2_6`: axioms `[propext, Classical.choice, Quot.sound]`
    `not_theorem_2_6 : ¬∀ (V : Type) [inst : Fintype V] (G : SimpleGraph V), G.Connected → 3 ≤ Fintype.card V → ∃ ι₁ ι₂ D₁ D₂, D₁.IsOrientationOf G ∧ D₂.IsOrientationOf G ∧ (D₁ ≠ D₂ ∨ ι₁ ≠ ι₂) ∧ orientedGrogNumber D₁ ι₁ ≠ orientedGrogNumber D₂ ι₂`
  - `Papers.arxiv_1502_01824.not_theorem_2_6_on_cycleGraph`: axioms `[propext, Classical.choice, Quot.sound]`
    `@not_theorem_2_6_on_cycleGraph : ∀ {n : ℕ}, 3 ≤ n → ∀ (ι₁ ι₂ : Fin n ≃ Fin (Fintype.card (Fin n))) (D₁ D₂ : Digraph (Fin n)), D₁.IsOrientationOf (SimpleGraph.cycleGraph n) → D₂.IsOrientationOf (SimpleGraph.cycleGraph n) → orientedGrogNumber D₁ ι₁ = orientedGrogNumber D₂ ι₂`
  - `Papers.arxiv_1502_01824.not_path_squeeze_plus_n`: axioms `[propext, Classical.choice, Quot.sound]`
    `not_path_squeeze_plus_n : ¬∀ (n : ℕ) (hn : 3 ≤ n) (D : Digraph (Fin n)) (ι : Fin n ≃ Fin (Fintype.card (Fin n))) (strat : List (Fin n × Finset (Fin n))) (D' : Digraph (Fin (n + 1))) (ι' : Fin (n + 1) ≃ Fin (Fintype.card (Fin (n + 1)))) (e : Fin n ↪ Fin (n + 1)) (v_p v_q : Fin n), D.IsOrientationOf (SimpleGraph.pathGraph n) → IsValidStrategy D ι strat → D'.IsOrientationOf (SimpleGraph.pathGraph (n + 1)) → (SimpleGraph.pathGraph n).Adj v_p v_q → ¬isPathEndpoint (ι'.symm ⟨n, ⋯⟩) → (SimpleGraph.pathGraph (n + 1)).Adj (ι'.symm ⟨n, ⋯⟩) (e v_p) → (SimpleGraph.pathGraph (n + 1)).Adj (ι'.symm ⟨n, ⋯⟩) (e v_q) → (∀ (u : Fin n), e u ≠ ι'.symm ⟨n, ⋯⟩) → (∀ (u v : Fin n), (SimpleGraph.pathGraph n).Adj u v → s(u, v) ≠ s(v_p, v_q) → (SimpleGraph.pathGraph (n + 1)).Adj (e u) (e v)) → (∀ (u v : Fin n), s(u, v) ≠ s(v_p, v_q) → (D'.Adj (e u) (e v) ↔ D.Adj u v)) → (∀ (u : Fin n), ↑(ι' (e u)) = ↑(ι u)) → ∃ st ...`
  - `Papers.arxiv_1502_01824.not_path_squeeze_plus_n_three`: axioms `[propext, Classical.choice, Quot.sound]`
    `not_path_squeeze_plus_n_three : ∃ D ι strat D' ι' strat' e v_p v_q, D.IsOrientationOf (SimpleGraph.pathGraph 3) ∧ IsValidStrategy D ι strat ∧ D'.IsOrientationOf (SimpleGraph.pathGraph 4) ∧ IsValidStrategy D' ι' strat' ∧ (SimpleGraph.pathGraph 3).Adj v_p v_q ∧ ¬isPathEndpoint (ι'.symm ⟨3, not_path_squeeze_plus_n_three._proof_2⟩) ∧ (SimpleGraph.pathGraph 4).Adj (ι'.symm ⟨3, not_path_squeeze_plus_n_three._proof_2⟩) (e v_p) ∧ (SimpleGraph.pathGraph 4).Adj (ι'.symm ⟨3, not_path_squeeze_plus_n_three._proof_2⟩) (e v_q) ∧ (∀ (u : Fin 3), e u ≠ ι'.symm ⟨3, not_path_squeeze_plus_n_three._proof_2⟩) ∧ (∀ (u v : Fin 3), (SimpleGraph.pathGraph 3).Adj u v → s(u, v) ≠ s(v_p, v_q) → (SimpleGraph.pathGraph 4).Adj (e u) (e v)) ∧ (∀ (u v : Fin 3), s(u, v) ≠ s(v_p, v_q) → (D'.Adj (e u) (e v) ↔ D.Adj u v)) ∧ (∀ (u : Fin 3), ↑(ι' (e u)) = ↑(ι u)) ∧ v_p = ι.symm ⟨0, not_path_squeeze_plus_n_three._proof_4⟩ ∧ res ...`
  - `Papers.arxiv_1502_01824.not_greedyGrogNumber_eq_orientedGrogNumber`: axioms `[propext, Classical.choice, Quot.sound]`
    `not_greedyGrogNumber_eq_orientedGrogNumber : ¬∀ (V : Type) [inst : Fintype V] (G : SimpleGraph V) (D : Digraph V) (ι : V ≃ Fin (Fintype.card V)), G.Connected → 2 ≤ Fintype.card V → D.IsOrientationOf G → greedyGrogNumber D ι = orientedGrogNumber D ι`
  - `Papers.arxiv_1502_01824.not_cycle_from_path_minus_two`: axioms `[propext, Classical.choice, Quot.sound]`
    `not_cycle_from_path_minus_two : ¬∀ (n : ℕ), 3 ≤ n → ∀ (D_P D_C : Digraph (Fin n)) (ι : Fin n ≃ Fin (Fintype.card (Fin n))) (strat_P : List (Fin n × Finset (Fin n))), D_P.IsOrientationOf (SimpleGraph.pathGraph n) → D_C.IsOrientationOf (SimpleGraph.cycleGraph n) → D_P ≤ D_C → IsValidStrategy D_P ι strat_P → ∃ strat_C, IsValidStrategy D_C ι strat_C ∧ residualPop D_C ι strat_C = residualPop D_P ι strat_P - 2`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).
- Label in `../include.json`: strong via Prop 2.4 (was weak); Def 2.2 cannot tell.

---

## Rank 28. arXiv 2205.06515. Information-theoretic method for collaborative distributed learning. No journal reference seen in an arXiv listing. Finite case (2x2).

- Corpus: [formal-papers-2022](https://github.com/google-deepmind/formal-papers-2022/tree/d343daaa) at `d343daaa`, `arxiv/2205.06515/`
- `Papers/arxiv_2205_06515/ScalarSpectral.lean` SHA-256 `02f3a6babe7033ce8fb0e9ba043ff575252af0581a8ad2d68c213eea02bc8413`; gh SHA `02f3a6babe7033ce8fb0e9ba043ff575252af0581a8ad2d68c213eea02bc8413` (match).
- `Papers/arxiv_2205_06515/VectorPartitions.lean` SHA-256 `2547f4c29e5de18a2c035f4f31a88fa1de208dca6dbca420bb4b61f2a246156f`; gh SHA `2547f4c29e5de18a2c035f4f31a88fa1de208dca6dbca420bb4b61f2a246156f` (match).
- Closure: 77 modules, 0 failures. Build 444 s, probe 15 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2205_06515.refute_theorem3_eigenvector_optimality`: axioms `[propext, Classical.choice, Quot.sound]`
    `refute_theorem3_eigenvector_optimality : ¬∀ (P : Fin 3 → ℝ) (l : Fin 3 → (Fin 2 → ℝ) → ℝ) (θStar : Fin 2 → ℝ) (lam : Fin 3 → ℝ) (v : Fin 3 → Fin 3 → ℝ) (n₀ : ℕ) (n : Fin 2 → ℕ), IsPosDistribution P → (∀ (x : Fin 3), ContDiff ℝ 2 (l x)) → (∀ (x : Fin 3), ∃ K, LipschitzWith K (l x)) → (∀ (θ : Fin 2 → ℝ), θ ≠ θStar → popRisk P l θStar < popRisk P l θ) → (expectedHessian P fun x => lossHess l x θStar).PosDef → IsOrthonormalEigenbasis (lossEPRNormMatrix P l θStar) lam v → StrictAnti lam → (∀ (j : Fin 3), 0 ≤ lam j) → 0 < n₀ → (∀ (i : Fin 2), 0 < n i) → n 0 ≠ n 1 → n₀ ≠ n 0 → n₀ ≠ n 1 → ∀ (μStar : Fin 2 → Fin 3 → ℝ), (∀ (i : Fin 2), μStar i ⬝ᵥ μStar i = 1) → (∀ (μ : Fin 2 → Fin 3 → ℝ), (∀ (i : Fin 2), μ i ⬝ᵥ μ i = 1) → (lossEPRNormMatrix P l θStar * (unitScalarPrecisionMatrix (↑n₀) (fun i => ↑(n i)) μStar)⁻¹).trace ≤ (lossEPRNormMatrix P l θStar * (unitScalarPrecisionMatrix (↑n₀) (fun i => ↑(n ...`
  - `Papers.arxiv_2205_06515.refute_corollary7_vector_eigenvector_optimality`: axioms `[propext, Classical.choice, Quot.sound]`
    `refute_corollary7_vector_eigenvector_optimality : ¬∀ (P : Fin 4 → ℝ) (l : Fin 4 → (Fin 3 → ℝ) → ℝ) (θStar : Fin 3 → ℝ) (lam : Fin 4 → ℝ) (v : Fin 4 → Fin 4 → ℝ) (n₀ : ℕ) (n : Fin 2 → ℕ), IsPosDistribution P → (∀ (x : Fin 4), ContDiff ℝ 2 (l x)) → (∀ (x : Fin 4), ∃ K, LipschitzWith K (l x)) → (∀ (θ : Fin 3 → ℝ), θ ≠ θStar → popRisk P l θStar < popRisk P l θ) → (expectedHessian P fun x => lossHess l x θStar).PosDef → IsOrthonormalEigenbasis (lossEPRNormMatrix P l θStar) lam v → StrictAnti lam → (∀ (j : Fin 4), 0 ≤ lam j) → 0 < n₀ → (∀ (i : Fin 2), 0 < n i) → n 0 ≠ n 1 → n₀ ≠ n 0 → n₀ ≠ n 1 → ∀ (μStar : Fin 2 → Fin 2 → Fin 4 → ℝ), (∀ (i j₁ j₂ : Fin 2), μStar i j₁ ⬝ᵥ μStar i j₂ = if j₁ = j₂ then 1 else 0) → (∀ (μ : Fin 2 → Fin 2 → Fin 4 → ℝ), (∀ (i j₁ j₂ : Fin 2), μ i j₁ ⬝ᵥ μ i j₂ = if j₁ = j₂ then 1 else 0) → (lossEPRNormMatrix P l θStar * (orthonormalVectorPrecisionMatrix (↑n₀) (fun i => ↑ ...`
  - `Papers.arxiv_2205_06515.not_exists_isMthPartition_two_fin_one`: axioms `[propext, Classical.choice, Quot.sound]`
    `not_exists_isMthPartition_two_fin_one : ¬∃ 𝒯, IsMthPartition 2 𝒯`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).
- Label in `../include.json`: strong, pending.

---

## Rank 34. arXiv 2102.10836. Distributed GANs for mmWave channel modeling in UAV networks. No journal reference seen in an arXiv listing. Finite case (4-vertex digraph).

- Corpus: [formal-papers-2021](https://github.com/google-deepmind/formal-papers-2021/tree/004978f6) at `004978f6`, `arxiv/2102.10836/`
- `Papers/arxiv_2102_10836/ConvergenceTime.lean` SHA-256 `22b311acc3dd4a9d9b3dace4146a3c353cf4d3bb97728ed6eb5c494912704bd5`; gh SHA `22b311acc3dd4a9d9b3dace4146a3c353cf4d3bb97728ed6eb5c494912704bd5` (match).
- `Papers/arxiv_2102_10836/NetworkStructure.lean` SHA-256 `98a70c02837f6db7166d44ea7c72bda39f7c32472cccbb089cad252bdc72d792`; gh SHA `98a70c02837f6db7166d44ea7c72bda39f7c32472cccbb089cad252bdc72d792` (match).
- `Papers/arxiv_2102_10836/RingEquilibrium.lean` SHA-256 `6aeb0c48ad1cd2d3284e459ad8a2156878994f428ac296a3e0a635bbff85e2a1`; gh SHA `6aeb0c48ad1cd2d3284e459ad8a2156878994f428ac296a3e0a635bbff85e2a1` (match).
- Closure: 105 modules, 0 failures. Build 932 s, probe 17 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2102_10836.counterexample_algorithm1_step4_disconnects_fin4`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2102_10836.counterexample_algorithm1_step4_disconnects_fin4 : have G₀ := { Adj := fun u v => u = 0 ∧ v = 1 ∨ u = 1 ∧ v = 0 ∨ u = 1 ∧ v = 2 ∨ u = 2 ∧ v = 3 ∨ u = 3 ∧ v = 2 ∨ u = 3 ∧ v = 0 }; have G₁ := { Adj := fun u v => G₀.Adj u v ∧ ¬(u = 1 ∧ v = 2) }; have G₂ := { Adj := fun u v => G₁.Adj u v ∧ ¬(u = 3 ∧ v = 0) }; (G₀.IsLoopless ∧ G₀.HasDirectedHamiltonCycle) ∧ (G₀.Adj 1 2 ∧ 1 < G₀.outDegree 1 ∧ ⋃ u, G₁.outNeighborSet u = Set.univ) ∧ (G₁.Adj 3 0 ∧ 1 < G₁.outDegree 3 ∧ ⋃ u, G₂.outNeighborSet u = Set.univ) ∧ (∀ (u : Fin 4), G₂.outDegree u = 1) ∧ ¬G₂.IsStronglyConnected ∧ ¬G₂.HasDirectedHamiltonCycle`
  - `Papers.arxiv_2102_10836.counterexample_eq7Formula_gt_one_fourUAV`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2102_10836.counterexample_eq7Formula_gt_one_fourUAV : Papers.arxiv_2102_10836.eq7Formula 3 3 1 3 = 27 / 16 ∧ 1 < Papers.arxiv_2102_10836.eq7Formula 3 3 1 3 ∧ Papers.arxiv_2102_10836.eq7Formula 3 3 1 4 < Papers.arxiv_2102_10836.eq7Formula 3 3 1 3`
  - `Papers.arxiv_2102_10836.counterexample_eq7Formula_gt_one_twoUAV`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2102_10836.counterexample_eq7Formula_gt_one_twoUAV : Papers.arxiv_2102_10836.eq7Formula 1 (7 / 5) 1 1 = 7 / 5 ∧ 1 < Papers.arxiv_2102_10836.eq7Formula 1 (7 / 5) 1 1`
  - `Papers.arxiv_2102_10836.counterexample_eq8_unsolvable_fourUAV`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2102_10836.counterexample_eq8_unsolvable_fourUAV : ∀ {pTau : ℝ}, 1 / 2 ≤ pTau → ¬∃ TG, 1 ≤ TG ∧ Papers.arxiv_2102_10836.eq7Formula 3 1 1 (TG - 1) < pTau ∧ pTau ≤ Papers.arxiv_2102_10836.eq7Formula 3 1 1 TG`
  - `Papers.arxiv_2102_10836.counterexample_eq8_unsolvable_fourUAV_nine_tenths`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2102_10836.counterexample_eq8_unsolvable_fourUAV_nine_tenths : ¬∃ TG, 1 ≤ TG ∧ Papers.arxiv_2102_10836.eq7Formula 3 1 1 (TG - 1) < 9 / 10 ∧ 9 / 10 ≤ Papers.arxiv_2102_10836.eq7Formula 3 1 1 TG`
  - `Papers.arxiv_2102_10836.counterexample_existence_from_union_and_nonempty_fin4`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2102_10836.counterexample_existence_from_union_and_nonempty_fin4 : have P := fun x x_1 => 1; have S := fun x => 1; have J := Papers.arxiv_2102_10836.feasibleNeighborSet P Papers.arxiv_2102_10836.twoCycleChannelGain S 1 1 1 1 1 1; ⋃ i, J i = Set.univ ∧ (∀ (i : Fin 4), (J i).Nonempty) ∧ ¬∃ G, Papers.arxiv_2102_10836.IsFeasibleA2ANetwork G P Papers.arxiv_2102_10836.twoCycleChannelGain S 1 1 1 1 1 1`
  - `Papers.arxiv_2102_10836.counterexample_ringEquilibriumDist_ne_globalChannelDist_fin4`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2102_10836.counterexample_ringEquilibriumDist_ne_globalChannelDist_fin4 : ∃ f, (∀ (k x : ZMod 4), 0 ≤ f k x) ∧ (∀ (k : ZMod 4), MeasureTheory.Integrable (f k) MeasureTheory.Measure.count) ∧ (∀ (k : ZMod 4), ∫ (x : ZMod 4), f k x ∂MeasureTheory.Measure.count = 1) ∧ (∀ (k l : ZMod 4), k ≠ l → ∀ (x : ZMod 4), f k x * f l x = 0) ∧ (∀ {eta : ℝ}, 0 < eta → Papers.arxiv_2102_10836.globalChannelDist 4 f 0 < Papers.arxiv_2102_10836.ringEquilibriumDist 4 eta f 0 0 ∧ Papers.arxiv_2102_10836.ringEquilibriumDist 4 eta f 0 0 ≠ Papers.arxiv_2102_10836.globalChannelDist 4 f 0) ∧ Papers.arxiv_2102_10836.ringEquilibriumDist 4 1 f 0 0 = 8 / 15 ∧ Papers.arxiv_2102_10836.globalChannelDist 4 f 0 = 1 / 4`
  - `Papers.arxiv_2102_10836.counterexample_ringEquilibriumDist_ne_globalChannelDist_pos_fin4`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2102_10836.counterexample_ringEquilibriumDist_ne_globalChannelDist_pos_fin4 : ∃ f, (∀ (k x : ZMod 4), 0 < f k x) ∧ (∀ (k : ZMod 4), MeasureTheory.Integrable (f k) MeasureTheory.Measure.count) ∧ (∀ (k : ZMod 4), ∫ (x : ZMod 4), f k x ∂MeasureTheory.Measure.count = 1) ∧ (∀ {eta : ℝ}, 0 < eta → Papers.arxiv_2102_10836.globalChannelDist 4 f 0 < Papers.arxiv_2102_10836.ringEquilibriumDist 4 eta f 0 0 ∧ Papers.arxiv_2102_10836.ringEquilibriumDist 4 eta f 0 0 ≠ Papers.arxiv_2102_10836.globalChannelDist 4 f 0) ∧ Papers.arxiv_2102_10836.ringEquilibriumDist 4 1 f 0 0 = 47 / 120 ∧ Papers.arxiv_2102_10836.globalChannelDist 4 f 0 = 1 / 4`
  - `Papers.arxiv_2102_10836.not_adj_of_snr_lt_threshold`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2102_10836.not_adj_of_snr_lt_threshold : ∀ {ι : Type u_1} [inst : Fintype ι] {G : Digraph ι} {P h : ι → ι → ℝ} {S : ι → ℝ} {Pmax sigmaSq tau eta wb tTau : ℝ}, Papers.arxiv_2102_10836.IsFeasibleA2ANetwork G P h S Pmax sigmaSq tau eta wb tTau → ∀ {i j : ι}, P i j * h i j / sigmaSq < tau → ¬G.Adj i j`
- Notes: Nine counterexample theorems listed (several claims of the paper).
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).
- Label in `../include.json`: weak.

---

## Rank 9. arXiv 2406.07878. Three-gambler ruin game. No journal reference seen in an arXiv listing. Finite case (512 profiles at K = 4).

- Corpus: [formal-papers-2024](https://github.com/google-deepmind/formal-papers-2024/tree/8c34f76d) at `8c34f76d`, `arxiv/2406.07878/`
- `Papers/arxiv_2406_07878/CaseK3.lean` SHA-256 `7e37f8cc8592a87a42229b3388e1c8c558d7638b33f8e87d13aae8d376f9e05a`; gh SHA `7e37f8cc8592a87a42229b3388e1c8c558d7638b33f8e87d13aae8d376f9e05a` (match).
- `Papers/arxiv_2406_07878/CounterexampleK4.lean` SHA-256 `6e2bb607cdaeebf1da26df9a49e07d7bc4966edb347f3c1c55f4291bd11876c3`; gh SHA `6e2bb607cdaeebf1da26df9a49e07d7bc4966edb347f3c1c55f4291bd11876c3` (match).
- Closure: 184 modules, 0 failures. Build 2240 s, probe 54 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2406_07878.not_exists_deterministic_discountedStationaryNE_k4`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2406_07878.not_exists_deterministic_discountedStationaryNE_k4 : ∃ G γ, G.K = 4 ∧ 0 < γ ∧ γ < 1 ∧ ¬∃ x, Papers.arxiv_2406_07878.IsDeterministicStrategy x.toStrategyProfile ∧ Papers.arxiv_2406_07878.IsDiscountedStationaryNE G γ x`
  - `Papers.arxiv_2406_07878.not_exists_deterministic_stationaryNE_k4`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2406_07878.not_exists_deterministic_stationaryNE_k4 : ∃ G, G.K = 4 ∧ ¬∃ x, Papers.arxiv_2406_07878.IsDeterministicStrategy x.toStrategyProfile ∧ Papers.arxiv_2406_07878.IsStationaryNE G x`
  - `Papers.arxiv_2406_07878.not_unique_stationaryNE_k3_symm`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2406_07878.not_unique_stationaryNE_k3_symm : ∀ (G : Papers.arxiv_2406_07878.GameParams) (hK3 : G.K = 3), G.p₁ = 1 / 2 → G.p₂ = 1 / 2 → G.p₃ = 1 / 2 → (∀ (x : Papers.arxiv_2406_07878.StationaryProfile G.K), Papers.arxiv_2406_07878.IsStationaryNE G x ∧ ∀ (n : Fin 3), Papers.arxiv_2406_07878.stationaryPayoff G x n (⋯ ▸ ↑Papers.arxiv_2406_07878.state3_111) = 1 / 3) ∧ ∃ x x', Papers.arxiv_2406_07878.IsStationaryNE G x ∧ Papers.arxiv_2406_07878.IsStationaryNE G x' ∧ x ≠ x'`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).
- Label in `../include.json`: strong, wording limit.

---

## Rank 2. arXiv 2312.15096. Optimal in-place compaction of sliding cubes. No journal reference seen in an arXiv listing.

- Corpus: [formal-papers-2023](https://github.com/google-deepmind/formal-papers-2023/tree/1e0b6083) at `1e0b6083`, `arxiv/2312.15096/`
- `Papers/arxiv_2312_15096/Refutations.lean` SHA-256 `e4006c4612e2bb91ec97a9a18e355410bb939ddd19c47c2a677d6d7684c56aed`; gh SHA `e4006c4612e2bb91ec97a9a18e355410bb939ddd19c47c2a677d6d7684c56aed` (match).
- `Papers/arxiv_2312_15096/RefuteLemma12.lean` SHA-256 `792970db4ddd952bf0a6932f07090168efd3f6c3788ac15c1c7bb839567af019`; gh SHA `792970db4ddd952bf0a6932f07090168efd3f6c3788ac15c1c7bb839567af019` (match).
- `Papers/arxiv_2312_15096/OperationH.lean` SHA-256 `3330450b72e6c44ca4590ca9371cb9ae9a88cc7f8286cdcbf0afa1197e17a74a`; gh SHA `3330450b72e6c44ca4590ca9371cb9ae9a88cc7f8286cdcbf0afa1197e17a74a` (match).
- `Papers/arxiv_2312_15096/LocalMoves.lean` SHA-256 `789cb12683a4cdb46d7bc461385a1728d5942f4e153114872aa736745476ff43`; gh SHA `789cb12683a4cdb46d7bc461385a1728d5942f4e153114872aa736745476ff43` (match).
- Closure: 9 modules, 0 failures. Build 217 s, probe 16 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2312_15096.counterexample_operationH_literal_increases_potential`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_15096.counterexample_operationH_literal_increases_potential : have C := Papers.arxiv_2312_15096.opHStrictCounterexample; have P := { x := 5, y := 0, zb := 1, zt := 1, hle := ⋯ }; Papers.arxiv_2312_15096.IsValidConfig C ∧ (0, 0, 0) ∈ C ∧ ¬Papers.arxiv_2312_15096.IsFinished C ∧ ¬Papers.arxiv_2312_15096.AdmitsAtoE C ∧ ¬Papers.arxiv_2312_15096.AppliesF C ∧ ¬Papers.arxiv_2312_15096.AppliesFWith Papers.arxiv_2312_15096.repairedConfigPotential C ∧ (∃ R L, Papers.arxiv_2312_15096.IsRoot C R ∧ Papers.arxiv_2312_15096.IsLocallyFurthest C R (Sum.inl L) ∧ (Papers.arxiv_2312_15096.lowHighGraph C).dist (Sum.inl R) (Sum.inl L) = 2 ∧ Papers.arxiv_2312_15096.IsClearLow C R L ∧ Papers.arxiv_2312_15096.IsClearingSubpillar C L P ∧ (5, 0, 0) ∈ Papers.arxiv_2312_15096.lowCompCubes C L ∧ ¬Papers.arxiv_2312_15096.AppliesG C (Papers.arxiv_2312_15096.lowCompCubes C L) ∧ ¬Papers.arxiv_2312_15096. ...`
  - `Papers.arxiv_2312_15096.counterexample_unlock_potential_unchanged`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_15096.counterexample_unlock_potential_unchanged : ∃ C C₁ C' P P', Papers.arxiv_2312_15096.IsValidConfig C ∧ C.card = 3 ∧ ¬Papers.arxiv_2312_15096.IsFinished C ∧ Papers.arxiv_2312_15096.IsMaxSubpillar C P ∧ Papers.arxiv_2312_15096.IsNonCutSet C P.cubes ∧ Papers.arxiv_2312_15096.IsLocked C P ∧ ¬Papers.arxiv_2312_15096.AppliesA C P ∧ ¬Papers.arxiv_2312_15096.AppliesB C P ∧ ¬Papers.arxiv_2312_15096.AppliesC C P ∧ Papers.arxiv_2312_15096.AppliesD C P ∧ Papers.arxiv_2312_15096.IsBottommostAdjSubpillar C P P' ∧ P.zb = P'.zb ∧ 0 < P.zb ∧ Papers.arxiv_2312_15096.IsMove C (P.x, P.y, P.zt) (P'.x, P'.y, P.zt) ∧ C₁ = Papers.arxiv_2312_15096.applyMove C (P.x, P.y, P.zt) (P'.x, P'.y, P.zt) ∧ Papers.arxiv_2312_15096.IsMove C₁ (P.x, P.y, P.zb) (P'.x, P'.y, P'.zb - 1) ∧ C' = Papers.arxiv_2312_15096.applyMove C₁ (P.x, P.y, P.zb) (P'.x, P'.y, P'.zb - 1) ∧ Papers.arxiv_2312_15096.IsMoveSeq  ...`
  - `Papers.arxiv_2312_15096.disproof_lemma_j_sum_of_coords`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_15096.disproof_lemma_j_sum_of_coords : ∀ (K : ℕ), ∃ C R L P, Papers.arxiv_2312_15096.IsValidConfig C ∧ ¬Papers.arxiv_2312_15096.IsFinished C ∧ ¬Papers.arxiv_2312_15096.AdmitsAtoE C ∧ (∀ (pot : Finset Papers.arxiv_2312_15096.Coord → ℤ), ¬Papers.arxiv_2312_15096.AppliesFWith pot C) ∧ Papers.arxiv_2312_15096.IsRoot C R ∧ Papers.arxiv_2312_15096.IsLocallyFurthest C R (Sum.inl L) ∧ (Papers.arxiv_2312_15096.lowHighGraph C).dist (Sum.inl R) (Sum.inl L) = 2 ∧ Papers.arxiv_2312_15096.IsClearLow C R L ∧ Papers.arxiv_2312_15096.IsClearingSubpillar C L P ∧ 4 ≤ P.cubes.card ∧ ¬Papers.arxiv_2312_15096.AppliesG C (Papers.arxiv_2312_15096.lowCompCubes C L) ∧ ¬Papers.arxiv_2312_15096.AppliesGWith Papers.arxiv_2312_15096.repairedConfigPotential C (Papers.arxiv_2312_15096.lowCompCubes C L) ∧ (∀ (q : Papers.arxiv_2312_15096.Coord), Papers.arxiv_2312_15096.InClearingNeighborhood C P q → q ∉ ...`
  - `Papers.arxiv_2312_15096.disproof_lemma_pillar_surrounded`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_15096.disproof_lemma_pillar_surrounded : have C := Papers.arxiv_2312_15096.counterexample12; Papers.arxiv_2312_15096.IsValidConfig C ∧ ¬Papers.arxiv_2312_15096.IsFinished C ∧ ¬Papers.arxiv_2312_15096.AdmitsAtoE C ∧ (∀ (pot : Finset Papers.arxiv_2312_15096.Coord → ℤ), ¬Papers.arxiv_2312_15096.AppliesFWith pot C) ∧ ∃ R L P, Papers.arxiv_2312_15096.IsRoot C R ∧ Papers.arxiv_2312_15096.IsLocallyFurthest C R (Sum.inl L) ∧ (Papers.arxiv_2312_15096.lowHighGraph C).dist (Sum.inl R) (Sum.inl L) = 2 ∧ Papers.arxiv_2312_15096.IsClearLow C R L ∧ Papers.arxiv_2312_15096.IsClearingSubpillar C L P ∧ ¬Papers.arxiv_2312_15096.AppliesG C (Papers.arxiv_2312_15096.lowCompCubes C L) ∧ ¬Papers.arxiv_2312_15096.AppliesGWith Papers.arxiv_2312_15096.repairedConfigPotential C (Papers.arxiv_2312_15096.lowCompCubes C L) ∧ (∃ c₁ ∈ C, Papers.arxiv_2312_15096.InClearingNeighborhood C P c₁) ∧ ∃ c₂ ∉ C ...`
  - `Papers.arxiv_2312_15096.disproof_low_component_size_bound`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2312_15096.disproof_low_component_size_bound : ∀ (K : ℕ), ∃ C R L P, Papers.arxiv_2312_15096.IsValidConfig C ∧ ¬Papers.arxiv_2312_15096.IsFinished C ∧ ¬Papers.arxiv_2312_15096.AdmitsAtoE C ∧ (∀ (pot : Finset Papers.arxiv_2312_15096.Coord → ℤ), ¬Papers.arxiv_2312_15096.AppliesFWith pot C) ∧ Papers.arxiv_2312_15096.IsRoot C R ∧ Papers.arxiv_2312_15096.IsClearLow C R L ∧ Papers.arxiv_2312_15096.IsClearingSubpillar C L P ∧ ¬Papers.arxiv_2312_15096.AppliesG C (Papers.arxiv_2312_15096.lowCompCubes C L) ∧ ¬Papers.arxiv_2312_15096.AppliesGWith Papers.arxiv_2312_15096.repairedConfigPotential C (Papers.arxiv_2312_15096.lowCompCubes C L) ∧ (∀ (q : Papers.arxiv_2312_15096.Coord), Papers.arxiv_2312_15096.InClearingNeighborhood C P q → q ∉ C) ∧ ↑K * (P.x + P.y + P.zt) < ↑(Papers.arxiv_2312_15096.lowCompCubes C L).card`
- Notes: Lemma 11, Lemma 12 and the low-component size bound; plus two counterexamples to operation claims.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).
- Label in `../include.json`: holds, figure check needed; wording: "Lemma 11 as printed fails on this configuration" only.

---

## Rank 14. arXiv 2309.05415. Schur multipliers of Lie superalgebras of maximal class. No journal reference seen in an arXiv listing. Finite case (dimension at most 5).

- Corpus: [formal-papers-2023](https://github.com/google-deepmind/formal-papers-2023/tree/1e0b6083) at `1e0b6083`, `arxiv/2309.05415/`
- `Papers/arxiv_2309_05415/Refutations.lean` SHA-256 `628b732e8c846c2d8a29d469a07a67ee88a55dca9ce9ba9337bca03173f501ba`; gh SHA `628b732e8c846c2d8a29d469a07a67ee88a55dca9ce9ba9337bca03173f501ba` (match).
- Closure: 39 modules, 0 failures. Build 642 s, probe 10 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2309_05415.refute_final_proposition`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_final_proposition : ¬∀ (L : Type) [inst : AddCommGroup L] [inst_1 : Module ℝ L] [FiniteDimensional ℝ L] (ℒ : ZMod 2 → Submodule ℝ L) [inst_3 : DirectSum.Decomposition ℒ] [inst_4 : LieSuperalgebra ℝ ℒ], Papers.arxiv_2309_05415.IsNilpotent ℒ → LieSuperalgebra.derivedSubmodule ℒ ≠ ⊥ → Papers.arxiv_2309_05415.IsMaximalClass ℒ → Papers.arxiv_2309_05415.IsStrictMaximalClass ℒ → 3 ≤ Module.finrank ℝ ↥(ℒ 0) + Module.finrank ℝ ↥(ℒ 1) → Module.finrank ℝ ↥(ℒ 0) + Module.finrank ℝ ↥(ℒ 1) ≤ 5 → 1 ≤ Module.finrank ℝ ↥(ℒ 1) → Papers.arxiv_2309_05415.schurDim ℒ = Module.finrank ℝ ↥(LieSuperalgebra.derivedSubmodule ℒ) → LieSuperalgebra.IsCapable ℒ`
  - `Papers.arxiv_2309_05415.refute_p1`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_p1 : ¬∀ (L : Type) [inst : AddCommGroup L] [inst_1 : Module ℝ L] [FiniteDimensional ℝ L] (ℒ : ZMod 2 → Submodule ℝ L) [inst_3 : DirectSum.Decomposition ℒ] [inst_4 : LieSuperalgebra ℝ ℒ], Papers.arxiv_2309_05415.IsNilpotent ℒ → LieSuperalgebra.derivedSubmodule ℒ ≠ ⊥ → Papers.arxiv_2309_05415.IsMaximalClass ℒ → Papers.arxiv_2309_05415.IsStrictMaximalClass ℒ → 3 ≤ Module.finrank ℝ ↥(ℒ 0) + Module.finrank ℝ ↥(ℒ 1) → Module.finrank ℝ ↥(ℒ 0) + Module.finrank ℝ ↥(ℒ 1) ≤ 5 → 1 ≤ Module.finrank ℝ ↥(ℒ 1) → Module.finrank ℝ ↥(LieSuperalgebra.derivedSubmodule ℒ) = Papers.arxiv_2309_05415.schurDim ℒ → Papers.arxiv_2309_05415.IsInPropP1List ℒ`
  - `Papers.arxiv_2309_05415.refute_p1_listed_fail`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_p1_listed_fail : (have x := Papers.arxiv_2309_05415.l22_9Lie; Module.finrank ℝ ↥(LieSuperalgebra.derivedSubmodule (LieSuperalgebra.abelianGrading ℝ 2 2)) ≠ Papers.arxiv_2309_05415.schurDim (LieSuperalgebra.abelianGrading ℝ 2 2)) ∧ (have x := Papers.arxiv_2309_05415.threeA11Lie; Module.finrank ℝ ↥(LieSuperalgebra.derivedSubmodule (LieSuperalgebra.abelianGrading ℝ 3 2)) ≠ Papers.arxiv_2309_05415.schurDim (LieSuperalgebra.abelianGrading ℝ 3 2)) ∧ have x := Papers.arxiv_2309_05415.d15_3Lie; Module.finrank ℝ ↥(LieSuperalgebra.derivedSubmodule (LieSuperalgebra.abelianGrading ℝ 2 3)) ≠ Papers.arxiv_2309_05415.schurDim (LieSuperalgebra.abelianGrading ℝ 2 3)`
  - `Papers.arxiv_2309_05415.refute_t1_14`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_t1_14 : ¬∀ (L : Type) [inst : AddCommGroup L] [inst_1 : Module ℝ L] [FiniteDimensional ℝ L] (ℒ : ZMod 2 → Submodule ℝ L) [inst_3 : DirectSum.Decomposition ℒ] [inst_4 : LieSuperalgebra ℝ ℒ], Papers.arxiv_2309_05415.IsNilpotent ℒ → LieSuperalgebra.derivedSubmodule ℒ ≠ ⊥ → Papers.arxiv_2309_05415.HasNilpotencyClass ℒ 2 → 1 < Module.finrank ℝ ↥(ℒ 0) + Module.finrank ℝ ↥(ℒ 1) → 1 ≤ Module.finrank ℝ ↥(ℒ 1) → Papers.arxiv_2309_05415.SchurMultiplier ℝ ℒ ≠ ⊥`
  - `Papers.arxiv_2309_05415.refute_t3_table8`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_t3_table8 : ¬∀ (L : Type) [inst : AddCommGroup L] [inst_1 : Module ℝ L] [FiniteDimensional ℝ L] (ℒ : ZMod 2 → Submodule ℝ L) [inst_3 : DirectSum.Decomposition ℒ] [inst_4 : LieSuperalgebra ℝ ℒ], Papers.arxiv_2309_05415.IsNilpotent ℒ → LieSuperalgebra.derivedSubmodule ℒ ≠ ⊥ → Papers.arxiv_2309_05415.IsMaximalClass ℒ → Papers.arxiv_2309_05415.IsStrictMaximalClass ℒ → 3 ≤ Module.finrank ℝ ↥(ℒ 0) + Module.finrank ℝ ↥(ℒ 1) → Module.finrank ℝ ↥(ℒ 0) + Module.finrank ℝ ↥(ℒ 1) ≤ 5 → 1 ≤ Module.finrank ℝ ↥(ℒ 1) → 1 ≤ Papers.arxiv_2309_05415.sInvariant ℒ → Papers.arxiv_2309_05415.sInvariant ℒ ≤ 10 → Papers.arxiv_2309_05415.IsInTable8List ℒ`
  - `Papers.arxiv_2309_05415.refute_t3_table8_s_entries`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_t3_table8_s_entries : (have x := Papers.arxiv_2309_05415.l22_9Lie; Papers.arxiv_2309_05415.sInvariant (LieSuperalgebra.abelianGrading ℝ 2 2) = 5 ∧ Papers.arxiv_2309_05415.sInvariant (LieSuperalgebra.abelianGrading ℝ 2 2) ≠ 4) ∧ (0 < 1 / 2 ∧ have x := Papers.arxiv_2309_05415.l22_11Lie (1 / 2); Papers.arxiv_2309_05415.sInvariant (LieSuperalgebra.abelianGrading ℝ 2 2) = 4 ∧ Papers.arxiv_2309_05415.sInvariant (LieSuperalgebra.abelianGrading ℝ 2 2) ≠ 5) ∧ (have x := Papers.arxiv_2309_05415.e22Lie; Papers.arxiv_2309_05415.sInvariant (LieSuperalgebra.abelianGrading ℝ 1 4) = 8 ∧ Papers.arxiv_2309_05415.sInvariant (LieSuperalgebra.abelianGrading ℝ 1 4) ≠ 5) ∧ (have x := Papers.arxiv_2309_05415.threeA11Lie; Papers.arxiv_2309_05415.sInvariant (LieSuperalgebra.abelianGrading ℝ 3 2) = 7 ∧ Papers.arxiv_2309_05415.sInvariant (LieSuperalgebra.abelianGrading ℝ 3 2) ≠ 6) ∧ ( ...`
  - `Papers.arxiv_2309_05415.refute_t_table7`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_t_table7 : (have x := Papers.arxiv_2309_05415.l22_9Lie; let x_1 := Papers.arxiv_2309_05415.decompositionSchurMultiplier (LieSuperalgebra.abelianGrading ℝ 2 2); have x_2 := Papers.arxiv_2309_05415.schurMultiplierLieSuperalgebra (LieSuperalgebra.abelianGrading ℝ 2 2); have x_3 := LieSuperalgebra.abelianModel ℝ 1 1; ¬Nonempty (LieSuperalgebra.Equiv ℝ (Papers.arxiv_2309_05415.schurMultiplierGrading ℝ (LieSuperalgebra.abelianGrading ℝ 2 2)) (LieSuperalgebra.abelianGrading ℝ 1 1))) ∧ (∃ p, 0 < p ∧ have x := Papers.arxiv_2309_05415.l22_11Lie p; let x_1 := Papers.arxiv_2309_05415.decompositionSchurMultiplier (LieSuperalgebra.abelianGrading ℝ 2 2); have x_2 := Papers.arxiv_2309_05415.schurMultiplierLieSuperalgebra (LieSuperalgebra.abelianGrading ℝ 2 2); have x_3 := LieSuperalgebra.abelianModel ℝ 1 0; ¬Nonempty (LieSuperalgebra.Equiv ℝ (Papers.arxiv_2309_05415.schurM ...`
  - `Papers.arxiv_2309_05415.refute_table7_d15_1`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_table7_d15_1 : have x := Papers.arxiv_2309_05415.d15_1Lie; let x_1 := Papers.arxiv_2309_05415.decompositionSchurMultiplier (LieSuperalgebra.abelianGrading ℝ 2 3); have x_2 := Papers.arxiv_2309_05415.schurMultiplierLieSuperalgebra (LieSuperalgebra.abelianGrading ℝ 2 3); have x_3 := LieSuperalgebra.abelianModel ℝ 0 1; Papers.arxiv_2309_05415.schurSuperDim (LieSuperalgebra.abelianGrading ℝ 2 3) ≠ (0, 1) ∧ Papers.arxiv_2309_05415.schurDim (LieSuperalgebra.abelianGrading ℝ 2 3) ≠ 1 ∧ ¬Nonempty (LieSuperalgebra.Equiv ℝ (Papers.arxiv_2309_05415.schurMultiplierGrading ℝ (LieSuperalgebra.abelianGrading ℝ 2 3)) (LieSuperalgebra.abelianGrading ℝ 0 1))`
  - `Papers.arxiv_2309_05415.refute_table7_d15_3`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_table7_d15_3 : have x := Papers.arxiv_2309_05415.d15_3Lie; let x_1 := Papers.arxiv_2309_05415.decompositionSchurMultiplier (LieSuperalgebra.abelianGrading ℝ 2 3); have x_2 := Papers.arxiv_2309_05415.schurMultiplierLieSuperalgebra (LieSuperalgebra.abelianGrading ℝ 2 3); have x_3 := LieSuperalgebra.abelianModel ℝ 2 1; Papers.arxiv_2309_05415.schurSuperDim (LieSuperalgebra.abelianGrading ℝ 2 3) ≠ (2, 1) ∧ Papers.arxiv_2309_05415.schurDim (LieSuperalgebra.abelianGrading ℝ 2 3) ≠ 3 ∧ ¬Nonempty (LieSuperalgebra.Equiv ℝ (Papers.arxiv_2309_05415.schurMultiplierGrading ℝ (LieSuperalgebra.abelianGrading ℝ 2 3)) (LieSuperalgebra.abelianGrading ℝ 2 1))`
  - `Papers.arxiv_2309_05415.refute_table7_e22`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_table7_e22 : have x := Papers.arxiv_2309_05415.e22Lie; let x_1 := Papers.arxiv_2309_05415.decompositionSchurMultiplier (LieSuperalgebra.abelianGrading ℝ 1 4); have x_2 := Papers.arxiv_2309_05415.schurMultiplierLieSuperalgebra (LieSuperalgebra.abelianGrading ℝ 1 4); have x_3 := LieSuperalgebra.abelianModel ℝ 5 1; Papers.arxiv_2309_05415.schurSuperDim (LieSuperalgebra.abelianGrading ℝ 1 4) ≠ (5, 1) ∧ Papers.arxiv_2309_05415.schurDim (LieSuperalgebra.abelianGrading ℝ 1 4) ≠ 6 ∧ ¬Nonempty (LieSuperalgebra.Equiv ℝ (Papers.arxiv_2309_05415.schurMultiplierGrading ℝ (LieSuperalgebra.abelianGrading ℝ 1 4)) (LieSuperalgebra.abelianGrading ℝ 5 1))`
  - `Papers.arxiv_2309_05415.refute_table7_l22_11_half`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_table7_l22_11_half : 0 < 1 / 2 ∧ have x := Papers.arxiv_2309_05415.l22_11Lie (1 / 2); let x_1 := Papers.arxiv_2309_05415.decompositionSchurMultiplier (LieSuperalgebra.abelianGrading ℝ 2 2); have x_2 := Papers.arxiv_2309_05415.schurMultiplierLieSuperalgebra (LieSuperalgebra.abelianGrading ℝ 2 2); have x_3 := LieSuperalgebra.abelianModel ℝ 1 0; Papers.arxiv_2309_05415.schurSuperDim (LieSuperalgebra.abelianGrading ℝ 2 2) ≠ (1, 0) ∧ Papers.arxiv_2309_05415.schurDim (LieSuperalgebra.abelianGrading ℝ 2 2) ≠ 1 ∧ ¬Nonempty (LieSuperalgebra.Equiv ℝ (Papers.arxiv_2309_05415.schurMultiplierGrading ℝ (LieSuperalgebra.abelianGrading ℝ 2 2)) (LieSuperalgebra.abelianGrading ℝ 1 0))`
  - `Papers.arxiv_2309_05415.refute_table7_l22_9`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_table7_l22_9 : have x := Papers.arxiv_2309_05415.l22_9Lie; let x_1 := Papers.arxiv_2309_05415.decompositionSchurMultiplier (LieSuperalgebra.abelianGrading ℝ 2 2); have x_2 := Papers.arxiv_2309_05415.schurMultiplierLieSuperalgebra (LieSuperalgebra.abelianGrading ℝ 2 2); have x_3 := LieSuperalgebra.abelianModel ℝ 1 1; Papers.arxiv_2309_05415.schurSuperDim (LieSuperalgebra.abelianGrading ℝ 2 2) ≠ (1, 1) ∧ Papers.arxiv_2309_05415.schurDim (LieSuperalgebra.abelianGrading ℝ 2 2) ≠ 2 ∧ ¬Nonempty (LieSuperalgebra.Equiv ℝ (Papers.arxiv_2309_05415.schurMultiplierGrading ℝ (LieSuperalgebra.abelianGrading ℝ 2 2)) (LieSuperalgebra.abelianGrading ℝ 1 1))`
  - `Papers.arxiv_2309_05415.refute_table7_threeA11`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2309_05415.refute_table7_threeA11 : have x := Papers.arxiv_2309_05415.threeA11Lie; let x_1 := Papers.arxiv_2309_05415.decompositionSchurMultiplier (LieSuperalgebra.abelianGrading ℝ 3 2); have x_2 := Papers.arxiv_2309_05415.schurMultiplierLieSuperalgebra (LieSuperalgebra.abelianGrading ℝ 3 2); have x_3 := LieSuperalgebra.abelianModel ℝ 1 2; Papers.arxiv_2309_05415.schurSuperDim (LieSuperalgebra.abelianGrading ℝ 3 2) ≠ (1, 2) ∧ Papers.arxiv_2309_05415.schurDim (LieSuperalgebra.abelianGrading ℝ 3 2) ≠ 3 ∧ ¬Nonempty (LieSuperalgebra.Equiv ℝ (Papers.arxiv_2309_05415.schurMultiplierGrading ℝ (LieSuperalgebra.abelianGrading ℝ 3 2)) (LieSuperalgebra.abelianGrading ℝ 1 2))`
- Notes: Thirteen refute_* theorems (tables and propositions).
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank class A (random 40). arXiv 2304.08864. Weighted fair division (LIKE and Balanced LIKE). Main theorem false as printed (Theorem 13). Journal status not looked up.

- Corpus: [formal-papers-2023](https://github.com/google-deepmind/formal-papers-2023/tree/1e0b6083) at `1e0b6083`, `arxiv/2304.08864/`
- `Papers/arxiv_2304_08864/EnvyFree.lean` SHA-256 `94c2f88ca53c86b718faf4bea097945af6f11c87f95bdcd2231fbc5d5eb8beab`; gh SHA `94c2f88ca53c86b718faf4bea097945af6f11c87f95bdcd2231fbc5d5eb8beab` (match).
- Closure: 3 modules, 1 failures. Build 5 s, probe 1 s, exit 1.
- BUILD FAILURE, not a refutation failure: first attempt stopped at `Papers.arxiv_2304_08864.Defs` because the compiled module `Cslib.Probability.PMF` did not exist.
  Cause: the shared source tree held only part of the pinned dependencies (`leanprover/cslib` at `22b39634` and `cslib-community/cslib-frontier` at `3edaa3eb`, both from the paper's lake-manifest); the modules these files import had not been fetched. Row stays replay pending until the rerun below.
- Theorems: none recorded (nothing elaborated).
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank class A (random 40). arXiv 2408.07073. Couniform dimension and skew Ore modules (Lemma 4.3, 4.6, Theorem 4.7, Corollary 4.8 and others). Main theorem false as printed. Journal status not looked up.

- Corpus: [formal-papers-2024](https://github.com/google-deepmind/formal-papers-2024/tree/8c34f76d) at `8c34f76d`, `arxiv/2408.07073/`
- `Papers/arxiv_2408_07073/DualAndErrata.lean` SHA-256 `e213d84297bbb0c498b4e8cfa0b2c757956103098e9f788631decc714018fbc8`; gh SHA `e213d84297bbb0c498b4e8cfa0b2c757956103098e9f788631decc714018fbc8` (match).
- Closure: 13 modules, 0 failures. Build 221 s, probe 9 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2408_07073.erratum_associativity_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2408_07073.erratum_associativity_counterexample : ∃ (hδ : Papers.arxiv_2408_07073.IsLocallyNilpotent ⇑Papers.arxiv_2408_07073.ut2InnerSkewDeriv), ¬Papers.arxiv_2408_07073.IsSkewOreCompatible Papers.arxiv_2408_07073.ut2SwapAut Papers.arxiv_2408_07073.ut2InnerSkewDeriv ∧ ∃ r s, Papers.arxiv_2408_07073.SkewOrePoly.mul hδ Papers.arxiv_2408_07073.SkewOrePoly.X (Papers.arxiv_2408_07073.SkewOrePoly.mul hδ (Papers.arxiv_2408_07073.SkewOrePoly.C r) (Papers.arxiv_2408_07073.SkewOrePoly.C s)) ≠ Papers.arxiv_2408_07073.SkewOrePoly.mul hδ (Papers.arxiv_2408_07073.SkewOrePoly.mul hδ Papers.arxiv_2408_07073.SkewOrePoly.X (Papers.arxiv_2408_07073.SkewOrePoly.C r)) (Papers.arxiv_2408_07073.SkewOrePoly.C s)`
  - `Papers.arxiv_2408_07073.erratum_corollary4_8_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2408_07073.erratum_corollary4_8_counterexample : ¬∀ (R : Type) [inst : Ring R] (M : Type) [inst_1 : AddCommGroup M] [inst_2 : Module Rᵐᵒᵖ M] (σ : R ≃+* R) (δ : TauCeti.SigmaDerivation σ.toRingHom.toIntAlgHom) (hδ : Papers.arxiv_2408_07073.IsLocallyNilpotent ⇑δ) (hcompat : Papers.arxiv_2408_07073.IsSkewOreCompatible σ δ), Papers.arxiv_2408_07073.IsRightPerfectRing R → let x := Papers.arxiv_2408_07073.SkewOrePoly.ringInstance hδ hcompat; have x_1 := Papers.arxiv_2408_07073.InversePolyModule.moduleOpSkewOre σ δ hδ hcompat; Papers.arxiv_2408_07073.couniformDim (Papers.arxiv_2408_07073.SkewOrePoly R σ δ) (Papers.arxiv_2408_07073.InversePolyModule R M) = Papers.arxiv_2408_07073.couniformDim R M`
  - `Papers.arxiv_2408_07073.erratum_lemma4_3_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2408_07073.erratum_lemma4_3_counterexample : ¬∀ (R : Type) [inst : Ring R] (M : Type) [inst_1 : AddCommGroup M] [inst_2 : Module Rᵐᵒᵖ M] (σ : R ≃+* R) (δ : TauCeti.SigmaDerivation σ.toRingHom.toIntAlgHom) (hδ : Papers.arxiv_2408_07073.IsLocallyNilpotent ⇑δ) (hcompat : Papers.arxiv_2408_07073.IsSkewOreCompatible σ δ) (N : Submodule Rᵐᵒᵖ M), (have x := Papers.arxiv_2408_07073.InversePolyModule.moduleOpR σ δ hcompat; Papers.arxiv_2408_07073.IsBassModule R (Papers.arxiv_2408_07073.InversePolyModule R M)) → have x := Papers.arxiv_2408_07073.SkewOrePoly.ringInstance hδ hcompat; have x := Papers.arxiv_2408_07073.InversePolyModule.moduleOpSkewOre σ δ hδ hcompat; TauCeti.IsSuperfluous N ↔ TauCeti.IsSuperfluous (Papers.arxiv_2408_07073.InversePolyModule.inversePolySubmodule σ δ hδ hcompat N)`
  - `Papers.arxiv_2408_07073.erratum_lemma4_3_proof_step_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2408_07073.erratum_lemma4_3_proof_step_counterexample : have σ := RingEquiv.refl (ZMod 2); let δ := 0; have hcomp := ⋯; let x := Papers.arxiv_2408_07073.InversePolyModule.moduleOpR σ δ hcomp; have N := (ZMod 2)ᵐᵒᵖ ∙ (0, 1); ∃ P, N ≠ ⊤ ∧ IsCoatom P ∧ P ⊔ Papers.arxiv_2408_07073.InversePolyModule.inversePolySubmoduleR σ δ hcomp N = ⊤ ∧ have P₀ := {m | Papers.arxiv_2408_07073.InversePolyModule.monomial 0 m ∈ P}; Submodule.span (ZMod 2)ᵐᵒᵖ P₀ ⊔ N ≠ ⊤`
  - `Papers.arxiv_2408_07073.erratum_lemma4_6_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2408_07073.erratum_lemma4_6_counterexample : ¬∀ (R : Type) [inst : Ring R] (M : Type) [inst_1 : AddCommGroup M] [inst_2 : Module Rᵐᵒᵖ M] (σ : R ≃+* R) (δ : TauCeti.SigmaDerivation σ.toRingHom.toIntAlgHom) (hδ : Papers.arxiv_2408_07073.IsLocallyNilpotent ⇑δ) (hcompat : Papers.arxiv_2408_07073.IsSkewOreCompatible σ δ), (have x := Papers.arxiv_2408_07073.InversePolyModule.moduleOpR σ δ hcompat; Papers.arxiv_2408_07073.IsBassModule R (Papers.arxiv_2408_07073.InversePolyModule R M)) → let x := Papers.arxiv_2408_07073.SkewOrePoly.ringInstance hδ hcompat; have x_1 := Papers.arxiv_2408_07073.InversePolyModule.moduleOpSkewOre σ δ hδ hcompat; Papers.arxiv_2408_07073.IsHollowModule R M ↔ Papers.arxiv_2408_07073.IsHollowModule (Papers.arxiv_2408_07073.SkewOrePoly R σ δ) (Papers.arxiv_2408_07073.InversePolyModule R M)`
  - `Papers.arxiv_2408_07073.erratum_relacion3_exponent_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2408_07073.erratum_relacion3_exponent_counterexample : ∑ i ∈ Finset.range (1 + 1), Papers.arxiv_2408_07073.InversePolyModule.monomial (i + 1) (1 * (Papers.arxiv_2408_07073.wordSum (RingEquiv.refl (Polynomial ℚ)) (Papers.arxiv_2408_07073.jordanPlaneDerivation ℚ) 1 i) Polynomial.X) ≠ ∑ i ∈ Finset.range (1 + 1), Papers.arxiv_2408_07073.InversePolyModule.monomial (1 + 1) (1 * (Papers.arxiv_2408_07073.wordSum (RingEquiv.refl (Polynomial ℚ)) (Papers.arxiv_2408_07073.jordanPlaneDerivation ℚ) 1 i) Polynomial.X)`
  - `Papers.arxiv_2408_07073.erratum_remark4_4_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2408_07073.erratum_remark4_4_counterexample : ¬∀ (R : Type) [inst : Ring R] (M : Type) [inst_1 : AddCommGroup M] [inst_2 : Module Rᵐᵒᵖ M] (σ : R ≃+* R) (δ : TauCeti.SigmaDerivation σ.toRingHom.toIntAlgHom) (hδ : Papers.arxiv_2408_07073.IsLocallyNilpotent ⇑δ) (hcompat : Papers.arxiv_2408_07073.IsSkewOreCompatible σ δ) (N : Submodule Rᵐᵒᵖ M), Papers.arxiv_2408_07073.IsRightPerfectRing R → have x := Papers.arxiv_2408_07073.SkewOrePoly.ringInstance hδ hcompat; have x := Papers.arxiv_2408_07073.InversePolyModule.moduleOpSkewOre σ δ hδ hcompat; TauCeti.IsSuperfluous N ↔ TauCeti.IsSuperfluous (Papers.arxiv_2408_07073.InversePolyModule.inversePolySubmodule σ δ hδ hcompat N)`
  - `Papers.arxiv_2408_07073.erratum_theorem4_7_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2408_07073.erratum_theorem4_7_counterexample : ¬∀ (R : Type) [inst : Ring R] (M : Type) [inst_1 : AddCommGroup M] [inst_2 : Module Rᵐᵒᵖ M] (σ : R ≃+* R) (δ : TauCeti.SigmaDerivation σ.toRingHom.toIntAlgHom) (hδ : Papers.arxiv_2408_07073.IsLocallyNilpotent ⇑δ) (hcompat : Papers.arxiv_2408_07073.IsSkewOreCompatible σ δ), (have x := Papers.arxiv_2408_07073.InversePolyModule.moduleOpR σ δ hcompat; Papers.arxiv_2408_07073.IsBassModule R (Papers.arxiv_2408_07073.InversePolyModule R M)) → let x := Papers.arxiv_2408_07073.SkewOrePoly.ringInstance hδ hcompat; have x_1 := Papers.arxiv_2408_07073.InversePolyModule.moduleOpSkewOre σ δ hδ hcompat; Papers.arxiv_2408_07073.couniformDim (Papers.arxiv_2408_07073.SkewOrePoly R σ δ) (Papers.arxiv_2408_07073.InversePolyModule R M) = Papers.arxiv_2408_07073.couniformDim R M`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank class A (random 40). arXiv 2208.03398. Reverse Brunn-Minkowski type inequality and the existence of L. Main theorem false as printed. Journal status not looked up.

- Corpus: [formal-papers-2022](https://github.com/google-deepmind/formal-papers-2022/tree/d343daaa) at `d343daaa`, `arxiv/2208.03398/`
- `Papers/arxiv_2208_03398/VolumeRatio.lean` SHA-256 `7d044614cc871de17e94dd86876c30832131b82959eeb2e32b97498c01254574`; gh SHA `7d044614cc871de17e94dd86876c30832131b82959eeb2e32b97498c01254574` (match).
- `Papers/arxiv_2208_03398/InfiniteDimRefutation.lean` SHA-256 `d3b189d8b4de2b2c9772682d88759f11af5248bfc7b9966fb408ae0eaa4992bf`; gh SHA `d3b189d8b4de2b2c9772682d88759f11af5248bfc7b9966fb408ae0eaa4992bf` (match).
- `Papers/arxiv_2208_03398/InfiniteDimGamma2.lean` SHA-256 `efa2fc827df0e3872a021030825a5e434809be0968ce2aa40ca25181ac2434c0`; gh SHA `efa2fc827df0e3872a021030825a5e434809be0968ce2aa40ca25181ac2434c0` (match).
- Closure: 99 modules, 0 failures. Build 1376 s, probe 16 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2208_03398.disproof_thm_rev_BM_inequality`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2208_03398.disproof_thm_rev_BM_inequality : ∀ {n m : ℕ}, 1 ≤ n → 1 ≤ m → m ≠ n → ∀ (C₁ : ℝ), ∃ A B ρ ϱ s t, IsCompact A ∧ (interior A).Nonempty ∧ IsCompact B ∧ (interior B).Nonempty ∧ Papers.arxiv_2208_03398.IsVolumePreservingLinear ρ ∧ Papers.arxiv_2208_03398.IsVolumePreservingLinear ϱ ∧ 0 < s ∧ 0 < t ∧ MeasureTheory.volume.real (s • ⇑ρ '' A + t • ⇑ϱ '' B) ^ (1 / ↑m) > C₁ * (s * (Papers.arxiv_2208_03398.betaRatio (⇑ρ '' A) * MeasureTheory.volume.real (⇑ρ '' A)) ^ (1 / ↑m) + t * (Papers.arxiv_2208_03398.betaRatio (⇑ϱ '' B) * MeasureTheory.volume.real (⇑ϱ '' B)) ^ (1 / ↑m))`
  - `Papers.arxiv_2208_03398.disproof_thm_rev_BM_inequality_forall_maps`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2208_03398.disproof_thm_rev_BM_inequality_forall_maps : ∀ {n m : ℕ}, 1 ≤ m → m ≠ n → ∀ (C₁ : ℝ), ∃ A B, IsCompact A ∧ (interior A).Nonempty ∧ IsCompact B ∧ (interior B).Nonempty ∧ ∀ (ρ ϱ : EuclideanSpace ℝ (Fin n) ≃ₗ[ℝ] EuclideanSpace ℝ (Fin n)), Papers.arxiv_2208_03398.IsVolumePreservingLinear ρ → Papers.arxiv_2208_03398.IsVolumePreservingLinear ϱ → ∃ s t, 0 < s ∧ 0 < t ∧ MeasureTheory.volume.real (s • ⇑ρ '' A + t • ⇑ϱ '' B) ^ (1 / ↑m) > C₁ * (s * (Papers.arxiv_2208_03398.betaRatio (⇑ρ '' A) * MeasureTheory.volume.real (⇑ρ '' A)) ^ (1 / ↑m) + t * (Papers.arxiv_2208_03398.betaRatio (⇑ϱ '' B) * MeasureTheory.volume.real (⇑ϱ '' B)) ^ (1 / ↑m))`
  - `Papers.arxiv_2208_03398.disproof_thm_rev_BM_inequality_m_one`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2208_03398.disproof_thm_rev_BM_inequality_m_one : ∀ {n : ℕ}, 2 ≤ n → ∀ (C₁ : ℝ), ∃ A B ρ ϱ s t, IsCompact A ∧ (interior A).Nonempty ∧ IsCompact B ∧ (interior B).Nonempty ∧ Papers.arxiv_2208_03398.IsVolumePreservingLinear ρ ∧ Papers.arxiv_2208_03398.IsVolumePreservingLinear ϱ ∧ 0 < s ∧ 0 < t ∧ MeasureTheory.volume.real (s • ⇑ρ '' A + t • ⇑ϱ '' B) > C₁ * (s * (Papers.arxiv_2208_03398.betaRatio (⇑ρ '' A) * MeasureTheory.volume.real (⇑ρ '' A)) + t * (Papers.arxiv_2208_03398.betaRatio (⇑ϱ '' B) * MeasureTheory.volume.real (⇑ϱ '' B)))`
  - `Papers.arxiv_2208_03398.disproof_thm_the_existence_of_L`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2208_03398.disproof_thm_the_existence_of_L : ∃ T f, IsCompact T ∧ T.Nonempty ∧ 0 < Metric.diam T ∧ 0 < ProbabilityTheory.ennrealGamma2 T dist ∧ ProbabilityTheory.ennrealGamma2 T dist < ⊤ ∧ 0 < ProbabilityTheory.gamma2 T dist ∧ (∀ (ε : ℝ), 0 < ε → 0 ≤ f ε) ∧ IntervalIntegrable f MeasureTheory.volume 0 (Metric.diam T) ∧ MeasureTheory.IntegrableOn f (Set.Ioc 0 (Metric.diam T)) MeasureTheory.volume ∧ (∀ (ε : ℝ), 0 < ε → ε ≤ Metric.diam T → Metric.coveringNumber ε.toNNReal ((convexHull ℝ) T) ≠ ⊤ ∧ Metric.coveringNumber ε.toNNReal T ≠ ⊤ ∧ Metric.externalCoveringNumber ε.toNNReal ((convexHull ℝ) T) ≠ ⊤ ∧ Metric.externalCoveringNumber ε.toNNReal T ≠ ⊤ ∧ Real.log ↑(Metric.coveringNumber ε.toNNReal ((convexHull ℝ) T)).toNat / Real.log ↑(Metric.coveringNumber ε.toNNReal T).toNat ≤ f ε ∧ Real.log ↑(Metric.coveringNumber ε.toNNReal ((convexHull ℝ) T)).toNat ≤ f ε * Real.log ↑(Metric.cove ...`
  - `Papers.arxiv_2208_03398.not_finiteDimensional_L1Seq`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2208_03398.not_finiteDimensional_L1Seq : ¬FiniteDimensional ℝ Papers.arxiv_2208_03398.L1Seq`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank class A (random 40). arXiv 2304.08864. Weighted fair division (LIKE and Balanced LIKE). Main theorem false as printed (Theorem 13). Journal status not looked up.

- Corpus: [formal-papers-2023](https://github.com/google-deepmind/formal-papers-2023/tree/1e0b6083) at `1e0b6083`, `arxiv/2304.08864/`
- `Papers/arxiv_2304_08864/EnvyFree.lean` SHA-256 `94c2f88ca53c86b718faf4bea097945af6f11c87f95bdcd2231fbc5d5eb8beab`; gh SHA `94c2f88ca53c86b718faf4bea097945af6f11c87f95bdcd2231fbc5d5eb8beab` (match).
- Closure: 11 modules, 0 failures. Build 96 s, probe 12 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2304_08864.weightedBalancedLike_not_exAnteWeightedEnvyFree`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2304_08864.weightedBalancedLike_not_exAnteWeightedEnvyFree : ∃ w W, Papers.arxiv_2304_08864.IsZeroOneValuation W ∧ ¬Papers.arxiv_2304_08864.IsExAnteWeightedEnvyFree w (Papers.arxiv_2304_08864.weightedBalancedLikePMF w (Papers.arxiv_2304_08864.sincereBids W)) W`
  - `Papers.arxiv_2304_08864.weightedBalancedLike_not_exAnteWeightedEnvyFree_of_ne_one_item`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2304_08864.weightedBalancedLike_not_exAnteWeightedEnvyFree_of_ne_one_item : ∀ (w : Papers.arxiv_2304_08864.Entitlements 2), w.weight 0 ≠ w.weight 1 → have W := Papers.arxiv_2304_08864.zeroOneValuationOfBool fun x x_1 => true; Papers.arxiv_2304_08864.IsZeroOneValuation W ∧ ¬Papers.arxiv_2304_08864.IsExAnteWeightedEnvyFree w (Papers.arxiv_2304_08864.weightedBalancedLikePMF w (Papers.arxiv_2304_08864.sincereBids W)) W`
  - `Papers.arxiv_2304_08864.weightedBalancedLike_not_exAnteWeightedEnvyFree_of_ne_two_items`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2304_08864.weightedBalancedLike_not_exAnteWeightedEnvyFree_of_ne_two_items : ∀ (w : Papers.arxiv_2304_08864.Entitlements 2), w.weight 0 ≠ w.weight 1 → have W := Papers.arxiv_2304_08864.zeroOneValuationOfBool fun x x_1 => true; Papers.arxiv_2304_08864.IsZeroOneValuation W ∧ ¬Papers.arxiv_2304_08864.IsExAnteWeightedEnvyFree w (Papers.arxiv_2304_08864.weightedBalancedLikePMF w (Papers.arxiv_2304_08864.sincereBids W)) W`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank class A (random 40). arXiv 2403.10247. Matrix splittings in Hilbert space: Douglas norm formula, Prop 3.5 / Thm 3.7, polar splitting. Main theorem false as printed. Journal status not looked up.

- Corpus: [formal-papers-2024](https://github.com/google-deepmind/formal-papers-2024/tree/8c34f76d) at `8c34f76d`, `arxiv/2403.10247/`
- `Papers/arxiv_2403_10247/GeneralSplitting.lean` SHA-256 `be05c976813217a0d1516e7d34d2717a86da5d34c7c90cd3ab3bbd9c20cc7977`; gh SHA `be05c976813217a0d1516e7d34d2717a86da5d34c7c90cd3ab3bbd9c20cc7977` (match).
- `Papers/arxiv_2403_10247/PolarSplitting.lean` SHA-256 `8739585eb5ff2d93aec94de03b2eb93ac5e06cd1da42a60cdba728899a8203c3`; gh SHA `8739585eb5ff2d93aec94de03b2eb93ac5e06cd1da42a60cdba728899a8203c3` (match).
- `Papers/arxiv_2403_10247/Preliminaries.lean` SHA-256 `427d7880f69df880fabc41331115879cde3e214a8412a1e12b87e5f4175accb3`; gh SHA `427d7880f69df880fabc41331115879cde3e214a8412a1e12b87e5f4175accb3` (match).
- Closure: 102 modules, 0 failures. Build 1167 s, probe 15 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2403_10247.douglas_norm_formula_erratum_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2403_10247.douglas_norm_formula_erratum_counterexample : have T := 1; have S := 2 • 1; (↑S).range ≤ (↑T).range ∧ ‖S.rightFactorThru T‖ = 2 ∧ BddBelow {lam | S ∘SL ContinuousLinearMap.adjoint S ≤ ↑lam • T ∘SL ContinuousLinearMap.adjoint T} ∧ {lam | S ∘SL ContinuousLinearMap.adjoint S ≤ ↑lam • T ∘SL ContinuousLinearMap.adjoint T}.Nonempty ∧ sInf {lam | S ∘SL ContinuousLinearMap.adjoint S ≤ ↑lam • T ∘SL ContinuousLinearMap.adjoint T} = 4 ∧ ‖S.rightFactorThru T‖ ≠ sInf {lam | S ∘SL ContinuousLinearMap.adjoint S ≤ ↑lam • T ∘SL ContinuousLinearMap.adjoint T}`
  - `Papers.arxiv_2403_10247.polar_splitting_pos_erratum_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2403_10247.polar_splitting_pos_erratum_counterexample : have T := ↑(1 / 2) • 1; IsClosed ↑(↑T).range ∧ 0 ≤ ContinuousLinearMap.adjoint T.polarFactor ∘SL Papers.arxiv_2403_10247.polarSplittingRest T ∧ ‖T‖ ≤ 1 ∧ ¬∃ lam, 0 ≤ lam ∧ (Papers.arxiv_2403_10247.rangeProj T - (ContinuousLinearMap.adjoint T).modulus) ^ 2 ≤ ↑lam • ((ContinuousLinearMap.adjoint T).modulus - Papers.arxiv_2403_10247.rangeProj T)`
  - `Papers.arxiv_2403_10247.prop_3_5_and_thm_3_7_erratum_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2403_10247.prop_3_5_and_thm_3_7_erratum_counterexample : let E := EuclideanSpace ℂ (Fin 1); let T := 1; let U := -1; have V := -2 • 1; ∃ (hT : IsClosed ↑(↑T).range) (hsplit : Papers.arxiv_2403_10247.IsProperSplitting T U V), have hU := ⋯; 0 ≤ U.moorePenrose hU ∘SL V ∧ IsCompactOperator ⇑(U.moorePenrose hU ∘SL V) ∧ (∃ X, 0 ≤ X ∧ U ∘SL X = V) ∧ (IsSelfAdjoint (U.moorePenrose hU ∘SL T) ∧ ∃ lam, 0 ≤ lam ∧ (Papers.arxiv_2403_10247.rangeProj (ContinuousLinearMap.adjoint T) - U.moorePenrose hU ∘SL T) ^ 2 ≤ ↑lam • (Papers.arxiv_2403_10247.rangeProj (ContinuousLinearMap.adjoint T) - U.moorePenrose hU ∘SL T)) ∧ ¬0 ≤ T.moorePenrose hT ∘SL V ∧ ¬U.moorePenrose hU ∘SL V ≤ Papers.arxiv_2403_10247.rangeProj (ContinuousLinearMap.adjoint V) ∧ ¬0 ≤ U.moorePenrose hU ∘SL T ∧ ¬Papers.arxiv_2403_10247.ProperSplittingConverges T U V hT hsplit ∧ Papers.arxiv_2403_10247.opSpectralRadius (U.moorePenr ...`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank class A (random 40). arXiv 2305.03690. Walks and moments on trees (Section 2, Theorem 2, eq (1.05), (1.4)). Main theorem false as printed. Journal status not looked up.

- Corpus: [formal-papers-2023](https://github.com/google-deepmind/formal-papers-2023/tree/1e0b6083) at `1e0b6083`, `arxiv/2305.03690/`
- `Papers/arxiv_2305_03690/Counterexamples.lean` SHA-256 `d0fd8744dface9eaf0108fef0984a2cfaa2a572cec529e59f3c770e5d4f39156`; gh SHA `d0fd8744dface9eaf0108fef0984a2cfaa2a572cec529e59f3c770e5d4f39156` (match).
- Closure: 159 modules, 0 failures. Build 1930 s, probe 19 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2305_03690.refuted_eq_14_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2305_03690.refuted_eq_14_counterexample : ∃ μ, ∃ (_ : ProbabilityTheory.IsCriticalOffspring μ), ∃ K β, MeasureTheory.Integrable (fun k => ↑k ^ 2) μ ∧ ProbabilityTheory.HasExpTail Nat.cast K β μ ∧ Papers.arxiv_2305_03690.IsAperiodicBranching μ ∧ 0 < Papers.arxiv_2305_03690.offspringProb μ 0 ∧ 0 < Papers.arxiv_2305_03690.offspringProb μ 1 ∧ 0 < Papers.arxiv_2305_03690.offspringVariance μ ∧ (∀ (ℓ : ℕ), 1 ≤ ℓ → 0 < Papers.arxiv_2305_03690.leafProb μ ℓ) ∧ (¬∃ C > 0, ∃ ℓ₀, ∀ ℓ ≥ ℓ₀, ∀ (t : ℕ), 1 ≤ t → t ≤ ℓ → |Papers.arxiv_2305_03690.condSubtreeLeafProb μ t ℓ - (1 - Papers.arxiv_2305_03690.offspringProb μ 1) * (↑(ℓ - t + 1) * Papers.arxiv_2305_03690.leafProb μ (ℓ - t + 1) * Papers.arxiv_2305_03690.leafProb μ t / (↑ℓ * Papers.arxiv_2305_03690.leafProb μ ℓ))| ≤ C / (↑ℓ ^ (1 / 4) * ↑t)) ∧ ∀ C > 0, ∀ (ℓ₀ : ℕ), ∃ ℓ ≥ ℓ₀, ∃ t, 1 ≤ t ∧ t ≤ ℓ ∧ C / (↑ℓ ^ (1 / 4) * ↑t) < |Papers.arxiv_2305 ...`
  - `Papers.arxiv_2305_03690.refuted_eq_1_05_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2305_03690.refuted_eq_1_05_counterexample : ∃ μ, ∃ (_ : ProbabilityTheory.IsCriticalOffspring μ), ∃ K β, MeasureTheory.Integrable (fun k => ↑k ^ 2) μ ∧ ProbabilityTheory.HasExpTail Nat.cast K β μ ∧ Papers.arxiv_2305_03690.IsAperiodicBranching μ ∧ 0 < Papers.arxiv_2305_03690.offspringProb μ 0 ∧ 0 < Papers.arxiv_2305_03690.offspringVariance μ ∧ (∀ C > 0, ∀ (ℓ₀ : ℕ), ∃ ℓ ≥ ℓ₀, 1 ≤ ℓ ∧ C / ↑ℓ ^ 2 < |√(Papers.arxiv_2305_03690.offspringProb μ 0 / (2 * Real.pi * Papers.arxiv_2305_03690.offspringVariance μ)) * ↑(2 * ℓ - 1).doubleFactorial / (2 ^ ℓ * ↑ℓ.factorial) - Papers.arxiv_2305_03690.leafProb μ ℓ|) ∧ (¬∃ C > 0, ∃ ℓ₀, ∀ ℓ ≥ ℓ₀, 1 ≤ ℓ → |√(Papers.arxiv_2305_03690.offspringProb μ 0 / (2 * Real.pi * Papers.arxiv_2305_03690.offspringVariance μ)) * ↑(2 * ℓ - 1).doubleFactorial / (2 ^ ℓ * ↑ℓ.factorial) - Papers.arxiv_2305_03690.leafProb μ ℓ| ≤ C / ↑ℓ ^ 2) ∧ ∀ (ℓ : ℕ), 1 ≤ ℓ → √(2 * Pa ...`
  - `Papers.arxiv_2305_03690.refuted_eq_1_05_periodic_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2305_03690.refuted_eq_1_05_periodic_counterexample : ∃ μ, ∃ (_ : ProbabilityTheory.IsCriticalOffspring μ), ∃ K β, MeasureTheory.Integrable (fun k => ↑k ^ 2) μ ∧ ProbabilityTheory.HasExpTail Nat.cast K β μ ∧ 0 < Papers.arxiv_2305_03690.offspringProb μ 0 ∧ 0 < Papers.arxiv_2305_03690.offspringVariance μ ∧ (∀ (m : ℕ), Papers.arxiv_2305_03690.leafProb μ (2 * m) = 0) ∧ (∀ C > 0, ∀ (ℓ₀ : ℕ), ∃ ℓ ≥ ℓ₀, 1 ≤ ℓ ∧ C / ↑ℓ ^ 2 < |√(Papers.arxiv_2305_03690.offspringProb μ 0 / (2 * Real.pi * Papers.arxiv_2305_03690.offspringVariance μ)) / ↑ℓ ^ (3 / 2) - Papers.arxiv_2305_03690.leafProb μ ℓ|) ∧ ¬∃ C > 0, ∃ ℓ₀, ∀ ℓ ≥ ℓ₀, 1 ≤ ℓ → |√(Papers.arxiv_2305_03690.offspringProb μ 0 / (2 * Real.pi * Papers.arxiv_2305_03690.offspringVariance μ)) / ↑ℓ ^ (3 / 2) - Papers.arxiv_2305_03690.leafProb μ ℓ| ≤ C / ↑ℓ ^ 2`
  - `Papers.arxiv_2305_03690.refuted_section2_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2305_03690.refuted_section2_counterexample : ∃ μ, ∃ (_ : ProbabilityTheory.IsCriticalOffspring μ), ∃ K β, MeasureTheory.Integrable (fun k => ↑k ^ 2) μ ∧ ProbabilityTheory.HasExpTail Nat.cast K β μ ∧ Papers.arxiv_2305_03690.IsAperiodicBranching μ ∧ 0 < Papers.arxiv_2305_03690.offspringProb μ 0 ∧ 0 < Papers.arxiv_2305_03690.offspringProb μ 1 ∧ 0 < Papers.arxiv_2305_03690.offspringVariance μ ∧ 0 < Papers.arxiv_2305_03690.leafProb μ 1 ∧ Papers.arxiv_2305_03690.jointSubtreeLeafExp μ 1 1 ≠ Papers.arxiv_2305_03690.leafProb μ 1 ∧ Papers.arxiv_2305_03690.condExpGivenLeaves μ (fun T => ↑(T.subtreeLeafCount 1)) 1 ≠ (1 - Papers.arxiv_2305_03690.offspringProb μ 1) / Papers.arxiv_2305_03690.offspringProb μ 0 * (↑(1 - 1 + 1) * Papers.arxiv_2305_03690.leafProb μ (1 - 1 + 1) * Papers.arxiv_2305_03690.leafProb μ 1 / Papers.arxiv_2305_03690.leafProb μ 1) ∧ ∑' (ℓ : ℕ), ↑(Papers.arxiv_2305_03690 ...`
  - `Papers.arxiv_2305_03690.refuted_section4_g_one_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2305_03690.refuted_section4_g_one_counterexample : ∃ μ, ∃ (_ : ProbabilityTheory.IsCriticalOffspring μ), ∃ K β, MeasureTheory.Integrable (fun k => ↑k ^ 2) μ ∧ ProbabilityTheory.HasExpTail Nat.cast K β μ ∧ Papers.arxiv_2305_03690.IsAperiodicBranching μ ∧ 0 < Papers.arxiv_2305_03690.offspringProb μ 0 ∧ 0 < Papers.arxiv_2305_03690.offspringProb μ 1 ∧ 0 < Papers.arxiv_2305_03690.offspringVariance μ ∧ ∀ (y : ℂ), ‖y‖ ≤ 1 → y ≠ 0 → Papers.arxiv_2305_03690.treeVertexLeafGenFun μ 1 y ≠ ↑(Papers.arxiv_2305_03690.offspringProb μ 0) * y`
  - `Papers.arxiv_2305_03690.refuted_theorem2_part1_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2305_03690.refuted_theorem2_part1_counterexample : ∃ μ, ∃ (_ : ProbabilityTheory.IsCriticalOffspring μ), ∃ K β, MeasureTheory.Integrable (fun k => ↑k ^ 2) μ ∧ ProbabilityTheory.HasExpTail Nat.cast K β μ ∧ Papers.arxiv_2305_03690.IsAperiodicBranching μ ∧ 0 < Papers.arxiv_2305_03690.offspringProb μ 0 ∧ 0 < Papers.arxiv_2305_03690.offspringProb μ 1 ∧ 0 < Papers.arxiv_2305_03690.offspringVariance μ ∧ (∀ (ℓ : ℕ), 1 ≤ ℓ → 0 < Papers.arxiv_2305_03690.leafProb μ ℓ) ∧ (∀ (t : ℕ), 1 ≤ t → ¬Filter.Tendsto (fun ℓ => Papers.arxiv_2305_03690.condSubtreeLeafProb μ t ℓ) Filter.atTop (nhds ((1 - Papers.arxiv_2305_03690.offspringProb μ 1) * Papers.arxiv_2305_03690.leafProb μ t))) ∧ ∀ ε > 0, ∃ K₀, ∀ (ℓ : ℕ), 1 ≤ ℓ → 1 - ε ≤ ∑ t ∈ Finset.Icc 1 K₀, Papers.arxiv_2305_03690.condSubtreeLeafProb μ t ℓ`
  - `Papers.arxiv_2305_03690.refuted_theorem2_part2_counterexample`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2305_03690.refuted_theorem2_part2_counterexample : ∃ μ, ∃ (_ : ProbabilityTheory.IsCriticalOffspring μ), ∃ K β, MeasureTheory.Integrable (fun k => ↑k ^ 2) μ ∧ ProbabilityTheory.HasExpTail Nat.cast K β μ ∧ Papers.arxiv_2305_03690.IsAperiodicBranching μ ∧ 0 < Papers.arxiv_2305_03690.offspringProb μ 0 ∧ 0 < Papers.arxiv_2305_03690.offspringProb μ 1 ∧ 0 < Papers.arxiv_2305_03690.offspringVariance μ ∧ (∀ (ℓ : ℕ), 1 ≤ ℓ → 0 < Papers.arxiv_2305_03690.leafProb μ ℓ) ∧ Filter.Tendsto (fun ℓ => Papers.arxiv_2305_03690.condSubtreeLeafTailProb μ ⌊√↑ℓ / Real.log ↑ℓ ^ 2⌋₊ ℓ) Filter.atTop (nhds 0) ∧ Filter.Tendsto (fun ℓ => ∑ t ∈ Finset.Icc 1 ℓ, if √↑ℓ / Real.log ↑ℓ ^ 2 < ↑t then Papers.arxiv_2305_03690.condSubtreeLeafProb μ t ℓ else 0) Filter.atTop (nhds 0) ∧ (¬∃ c > 0, ∃ ℓ₀, ∀ ℓ ≥ ℓ₀, c ≤ Papers.arxiv_2305_03690.condSubtreeLeafTailProb μ ⌊√↑ℓ / Real.log ↑ℓ ^ 2⌋₊ ℓ) ∧ (∀ C > 0, ∃ ℓ₀, ∃ ℓ ≥ ...`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank class A (random 40). arXiv 2204.10489. Theorem 1 converse (only if). Main theorem false as printed. Journal status not looked up.

- Corpus: [formal-papers-2022](https://github.com/google-deepmind/formal-papers-2022/tree/d343daaa) at `d343daaa`, `arxiv/2204.10489/`
- `Papers/arxiv_2204_10489/Characterization.lean` SHA-256 `64be8d0584b0d04ba42f41c18a2960569d64603dcb01a9814fe46caf9136eca2`; gh SHA `64be8d0584b0d04ba42f41c18a2960569d64603dcb01a9814fe46caf9136eca2` (match).
- Closure: 258 modules, 0 failures. Build 2348 s, probe 14 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2204_10489.not_theorem1_converse_only_if`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2204_10489.not_theorem1_converse_only_if : ∀ (m : ℕ), ¬∀ (β : ℕ → ℝ), Papers.arxiv_2204_10489.IsPaperWeight β → ∀ [inst : Complex.IsDiscWeight fun n => β n ^ 2] (w : Circle) (a₀ a₁ a₂ : ℂ) (ha₀ : a₀ ∈ Metric.ball 0 1), a₁ ∈ Metric.ball 0 1 → ∀ (ψ φ : ℂ → ℂ) (hφ : Complex.IsDiscSelfMap φ), DifferentiableOn ℂ ψ (Metric.ball 0 1) → (∃ z ∈ Metric.ball 0 1, ψ z ≠ 0) → ∀ (hb : Papers.arxiv_2204_10489.IsBoundedGenWeightedComp β m ψ φ), (∀ z ∈ Metric.ball 0 1, Papers.arxiv_2204_10489.seriesP β m (↑w) a₀ z ≠ 0 ∧ φ z = a₀ + ↑(β (m + 1) ^ 2) * a₁ * Papers.arxiv_2204_10489.seriesQ β m (↑w) a₀ z / ((↑m + 1) * star ↑w ^ (m + 1) * ↑(β m ^ 2) * Papers.arxiv_2204_10489.seriesP β m (↑w) a₀ z)) → (∀ z ∈ Metric.ball 0 1, ψ z = ↑(β m ^ 2) * a₂ / ↑m.factorial ^ 2 * (Complex.WeightedHardySpace.derivReproducingKernel (fun n => β n ^ 2) m ⋯) z) → PaperLib.ContinuousLinearMap.IsCSymmetric (Papers.arx ...`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank class A (random 40). arXiv 2401.00567. Hardy space ergodic claims (boundary mean ergodic, Sato). Main theorem false as printed. Journal status not looked up.

- Corpus: [formal-papers-2024](https://github.com/google-deepmind/formal-papers-2024/tree/8c34f76d) at `8c34f76d`, `arxiv/2401.00567/`
- `Papers/arxiv_2401_00567/HardyCounterexamples.lean` SHA-256 `e8f7f8bb0bc268802fdf976c4eb52b7901f817f1bc5bbbc62c6c3559511ebc2a`; gh SHA `e8f7f8bb0bc268802fdf976c4eb52b7901f817f1bc5bbbc62c6c3559511ebc2a` (match).
- `Papers/arxiv_2401_00567/HardySatoCounterexample.lean` SHA-256 `9dbdc48fe1b4b5b0f9046c6146e5bb71f4cce15dfdcf1f920a9a069fcd16f291`; gh SHA `9dbdc48fe1b4b5b0f9046c6146e5bb71f4cce15dfdcf1f920a9a069fcd16f291` (match).
- Closure: 681 modules, 0 failures. Build 5623 s, probe 124 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2401_00567.refute_hardy_boundary_mean_ergodic_and_remark4`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2401_00567.refute_hardy_boundary_mean_ergodic_and_remark4 : ∀ {r : ℝ}, 0 < r → r < 1 → ∀ {α : ℝ}, Irrational α → have g := fun t => (1 - Complex.exp (↑t * Complex.I))⁻¹; Papers.arxiv_2401_00567.MemCircleHardy r g ∧ Function.Periodic g (2 * Real.pi) ∧ (∀ (N : ℕ), 1 ≤ N → 2⁻¹ ^ r ≤ Papers.arxiv_2401_00567.lrDist Papers.arxiv_2401_00567.circleMeasure r (Papers.arxiv_2401_00567.cesaroAvg (Papers.arxiv_2401_00567.circleRot α) N g) 1) ∧ (¬∃ a, Papers.arxiv_2401_00567.TendstoLr Papers.arxiv_2401_00567.circleMeasure r (fun n => Papers.arxiv_2401_00567.cesaroAvg (Papers.arxiv_2401_00567.circleRot α) n g) fun x => a) ∧ (∀ ε ∈ Set.Ioo 0 (1 / 2), ∀ (n : ℕ), 1 ≤ n → have avg := fun m β x => (↑↑m)⁻¹ * ∑ k ∈ Finset.range m, (1 - Complex.exp (2 * ↑Real.pi * (↑↑k * ↑β + ↑x) * Complex.I))⁻¹; have E_na := {x | x ∈ Set.Ico 0 1 ∧ ε < ‖avg n α x - 1‖}; have E_n := {p | p ∈ Set.Ico 0 1 ×ˢ Set.Ico ...`
  - `Papers.arxiv_2401_00567.refute_hardy_met_forward_and_remark1`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2401_00567.refute_hardy_met_forward_and_remark1 : ∀ {r : ℝ}, 0 < r → r < 1 → ∀ {α : ℝ}, Irrational α → have f := fun t => (1 - Complex.exp (↑t * Complex.I))⁻¹ - 1; Papers.arxiv_2401_00567.MemCircleHardy r f ∧ Function.Periodic f (2 * Real.pi) ∧ Papers.arxiv_2401_00567.InHardycoboundaryClosure (Papers.arxiv_2401_00567.circleRot α) r f ∧ (∀ (N : ℕ), 1 ≤ N → 2⁻¹ ^ r ≤ Papers.arxiv_2401_00567.lrDist Papers.arxiv_2401_00567.circleMeasure r (Papers.arxiv_2401_00567.cesaroAvg (Papers.arxiv_2401_00567.circleRot α) N f) 0) ∧ ¬Papers.arxiv_2401_00567.TendstoLr Papers.arxiv_2401_00567.circleMeasure r (fun n => Papers.arxiv_2401_00567.cesaroAvg (Papers.arxiv_2401_00567.circleRot α) n f) 0 ∧ ∀ᵐ (t : ℝ) ∂Papers.arxiv_2401_00567.circleMeasure, 1 / 2 ≤ Filter.liminf (fun n => ‖Papers.arxiv_2401_00567.cesaroAvg (Papers.arxiv_2401_00567.circleRot α) n f t‖) Filter.atTop`
  - `Papers.arxiv_2401_00567.refute_hardy_sato2_forward`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2401_00567.refute_hardy_sato2_forward : ∀ {r : ℝ}, 0 < r → r < 1 → ∀ {α : ℝ}, Irrational α → ∃ f, Papers.arxiv_2401_00567.MemCircleHardy r f ∧ Function.Periodic f (2 * Real.pi) ∧ f ∈ Papers.arxiv_2401_00567.hardyCoboundarySet (Papers.arxiv_2401_00567.circleRot α) r ∧ ¬BddAbove (Set.range fun N => ∫ (t : ℝ) in 0..2 * Real.pi, ‖(↑(↑N + 1))⁻¹ * ∑ n ∈ Finset.range (N + 1), ∑ k ∈ Finset.range n, (Papers.arxiv_2401_00567.koopman (Papers.arxiv_2401_00567.circleRot α))^[k] f t‖ ^ r) ∧ ¬BddAbove {x | ∃ N, 1 ≤ N ∧ x = ∫ (t : ℝ) in 0..2 * Real.pi, ‖(↑↑N)⁻¹ * ∑ n ∈ Finset.Icc 1 N, ∑ k ∈ Finset.range n, (Papers.arxiv_2401_00567.koopman (Papers.arxiv_2401_00567.circleRot α))^[k] f t‖ ^ r}`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank class A (added by the release audit). arXiv 2203.07568. The g-Drazin invertibility in a Banach algebra (Theorem 3.1 and Theorems 3.3, 4.1-4.6 with their corollaries). Argument row, no second-method script. Journal status not looked up.

- Corpus: [formal-papers-2022](https://github.com/google-deepmind/formal-papers-2022/tree/d343daaa) at `d343daaa`, `arxiv/2203.07568/`
- `Papers/arxiv_2203_07568/Counterexamples.lean` SHA-256 `078edcc2c7d7769348900230feac425ce856bd43d9778fb67803ae7f0ca7645c`; gh SHA `078edcc2c7d7769348900230feac425ce856bd43d9778fb67803ae7f0ca7645c` (match).
- Closure: 26 modules, 0 failures. Build 924 s, probe 56 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2203_07568.exists_counterexample_corollary_3_2_and_3_4`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2203_07568.exists_counterexample_corollary_3_2_and_3_4 : ∃ a b, IsGDrazinInvertible a ∧ IsGDrazinInvertible b ∧ IsGDrazinInvertible (a * b) ∧ a ^ 2 * b = 0 ∧ gDrazinInverse (a * b) * b * gDrazinSpectralIdempotent (a * b) = 0 ∧ b * a * b * gDrazinSpectralIdempotent (a * b) = 0 ∧ b * a * b ^ 2 * gDrazinSpectralIdempotent (a * b) = 0 ∧ ¬IsGDrazinInvertible (a + b)`
  - `Papers.arxiv_2203_07568.exists_counterexample_section_4_1_to_4_4`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2203_07568.exists_counterexample_section_4_1_to_4_4 : ∃ A B C D, IsGDrazinInvertible A ∧ IsGDrazinInvertible D ∧ IsGDrazinInvertible (B ∘SL C) ∧ gDrazinSpectralIdempotent (B ∘SL C) ∘SL A ∘SL (B ∘SL C) ∘SL A = 0 ∧ gDrazinSpectralIdempotent (B ∘SL C) ∘SL A ∘SL (B ∘SL C) ∘SL B = 0 ∧ gDrazinSpectralIdempotent (B ∘SL C) * A * gDrazinInverse (B ∘SL C) = 0 ∧ gDrazinSpectralIdempotent (B ∘SL C) ∘SL (B ∘SL C) ∘SL A = 0 ∧ gDrazinSpectralIdempotent (B ∘SL C) ∘SL (B ∘SL C) ∘SL B = 0 ∧ D ∘SL C ∘SL A = 0 ∧ D ∘SL C ∘SL B = 0 ∧ B ∘SL D ∘SL C = 0 ∧ B ∘SL (D ^ 2) = 0 ∧ ¬IsGDrazinInvertible (Papers.arxiv_2203_07568.blockOpMatrix A B C D)`
  - `Papers.arxiv_2203_07568.exists_counterexample_theorem_3_1_and_3_3`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2203_07568.exists_counterexample_theorem_3_1_and_3_3 : ∃ a b, IsGDrazinInvertible a ∧ IsGDrazinInvertible b ∧ IsGDrazinInvertible (a * b) ∧ a * b ^ 2 = 0 ∧ gDrazinSpectralIdempotent (a * b) * a * gDrazinInverse (a * b) = 0 ∧ gDrazinSpectralIdempotent (a * b) * (a * b * a) = 0 ∧ gDrazinSpectralIdempotent (a * b) * (a ^ 2 * b * a) = 0 ∧ ¬IsGDrazinInvertible (a + b)`
  - `Papers.arxiv_2203_07568.exists_counterexample_theorem_4_5_and_corollary_4_6`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2203_07568.exists_counterexample_theorem_4_5_and_corollary_4_6 : ∃ A B C D, IsGDrazinInvertible A ∧ IsGDrazinInvertible D ∧ IsGDrazinInvertible (B ∘SL C) ∧ gDrazinSpectralIdempotent (C ∘SL B) ∘SL C ∘SL A ∘SL B ∘SL C = 0 ∧ A ∘SL gDrazinSpectralIdempotent (B ∘SL C) ∘SL A ∘SL B ∘SL C = 0 ∧ A ∘SL B ∘SL D = 0 ∧ C ∘SL B ∘SL D = 0 ∧ B ∘SL D ∘SL C = 0 ∧ B ∘SL (D ^ 2) = 0 ∧ ¬IsGDrazinInvertible (Papers.arxiv_2203_07568.blockOpMatrix A B C D)`
- Notes: Four exists_counterexample_* theorems.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank 38 (an earlier sort reads it as MISREAD). arXiv 2112.00024. Quantum computational advantage implies contextuality. B1 notes a fair alternative reading is MISREAD (the authors cite Spekkens' standard notion).

- Corpus: [formal-papers-2021](https://github.com/google-deepmind/formal-papers-2021/tree/004978f6) at `004978f6`, `arxiv/2112.00024/`
- `Papers/arxiv_2112_00024/ApproximateDiscretization.lean` SHA-256 `0d509a50185c80654ce00220a1930d255062a28067db4fac346047b9d8795069`; gh SHA `0d509a50185c80654ce00220a1930d255062a28067db4fac346047b9d8795069` (match).
- `Papers/arxiv_2112_00024/BeltramettiBugajski.lean` SHA-256 `19d1c8332ee50ef5fe0c8831588f8b0331ff026a4bccda1bd976392342db664f`; gh SHA `19d1c8332ee50ef5fe0c8831588f8b0331ff026a4bccda1bd976392342db664f` (match).
- `Papers/arxiv_2112_00024/ClassicalSimulation.lean` SHA-256 `072f230289fc7dfa6f8ffd38e3af4a865da7de05ef41a18901a3de4f2714be1d`; gh SHA `072f230289fc7dfa6f8ffd38e3af4a865da7de05ef41a18901a3de4f2714be1d` (match).
- `Papers/arxiv_2112_00024/FactorizationDisproof.lean` SHA-256 `383409992edb0c5b9a96d50bc465ec61752d84dd8f9893b5747703b032fda9b5`; gh SHA `383409992edb0c5b9a96d50bc465ec61752d84dd8f9893b5747703b032fda9b5` (match).
- `Papers/arxiv_2112_00024/StochasticLemma.lean` SHA-256 `f64d9eb6d650a114ace19b148d0832465d1dd5be89e210fc2912717949c18f7d`; gh SHA `f64d9eb6d650a114ace19b148d0832465d1dd5be89e210fc2912717949c18f7d` (match).
- Closure: 382 modules, 18 failures. Build 7599 s, probe 33 s, exit 1.
- Attempt superseded: BUILD INPUT FAILURE, not a refutation result. The shared source tree lacked `CslibFrontier/Computability/Machines/Turing/MultiTape/Internal/DegreeLifts.lean` (cslib-frontier at the pinned `3edaa3eb`); its import line is `public meta import`, which the closure scan did not read.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
- Notes: Twelve not_* theorems; several are conditional on BQP != BPP.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank 32. arXiv 2210.09630. Completeness of tableau calculi for two-dimensional hybrid logics. Journal reference seen in an arXiv listing: J. Logic Comput. 35(3) 2025 (paywalled). Not a finite case.

- Corpus: [formal-papers-2022](https://github.com/google-deepmind/formal-papers-2022/tree/d343daaa) at `d343daaa`, `arxiv/2210.09630/`
- `Papers/arxiv_2210_09630/Counterexamples.lean` SHA-256 `a6bfe92104d5c585f7e4c1bc0958de93e76ed6cd2ca56da01597578750ec865f`; gh SHA `a6bfe92104d5c585f7e4c1bc0958de93e76ed6cd2ca56da01597578750ec865f` (match).
- `Papers/arxiv_2210_09630/TabDecIncompleteness.lean` SHA-256 `9a53b6244846917fc42081d1aef3d59e7ec080e7b5e0c992a6021ce93bfd3705`; gh SHA `9a53b6244846917fc42081d1aef3d59e7ec080e7b5e0c992a6021ce93bfd3705` (match).
- Closure: 12 modules, 0 failures. Build 206 s, probe 12 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2210_09630.HplFormula.not_forall_decValid_imp_provable_tabDec`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2210_09630.HplFormula.not_forall_decValid_imp_provable_tabDec : ¬∀ (φ : Papers.arxiv_2210_09630.HplFormula ℕ ℕ ℕ), φ.DecValid → Papers.arxiv_2210_09630.HplFormula.Provable Papers.arxiv_2210_09630.HplFormula.HybridCalculus.tabDec φ`
  - `Papers.arxiv_2210_09630.HplFormula.not_forall_isDecreasing_iff_dFrameValid_axDec`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2210_09630.HplFormula.not_forall_isDecreasing_iff_dFrameValid_axDec : ∀ {P : Type u_1} {N₁ : Type u_2} {N₂ : Type u_3} [Nonempty N₂], ¬∀ (W₁ W₂ : Type) [Nonempty W₁] [Countable W₁] [Nonempty W₂] [Countable W₂] (R₁ : SetRel W₁ W₁) (R₂ : W₁ → SetRel W₂ W₂) (a b : N₂), Papers.arxiv_2210_09630.HplFormula.IsDecreasing R₁ R₂ ↔ Papers.arxiv_2210_09630.HplFormula.DFrameValid R₁ R₂ (Papers.arxiv_2210_09630.HplFormula.axDec a b)`
  - `Papers.arxiv_2210_09630.HplFormula.not_provable_tabDec_psiDec`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2210_09630.HplFormula.not_provable_tabDec_psiDec : ¬Papers.arxiv_2210_09630.HplFormula.Provable Papers.arxiv_2210_09630.HplFormula.HybridCalculus.tabDec (Papers.arxiv_2210_09630.HplFormula.psiDec 1 1 2)`
  - `Papers.arxiv_2210_09630.HplFormula.not_provable_tabDec_psiDec_of_ne`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2210_09630.HplFormula.not_provable_tabDec_psiDec_of_ne : ∀ {P : Type u_1} {N₁ : Type u_2} {N₂ : Type u_3} {j : N₁} {a b : N₂}, a ≠ b → ¬Papers.arxiv_2210_09630.HplFormula.Provable Papers.arxiv_2210_09630.HplFormula.HybridCalculus.tabDec (Papers.arxiv_2210_09630.HplFormula.psiDec j a b)`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank 38 (an earlier sort reads it as MISREAD). arXiv 2112.00024. Quantum computational advantage implies contextuality. B1 notes a fair alternative reading is MISREAD (the authors cite Spekkens' standard notion).

- Corpus: [formal-papers-2021](https://github.com/google-deepmind/formal-papers-2021/tree/004978f6) at `004978f6`, `arxiv/2112.00024/`
- `Papers/arxiv_2112_00024/ApproximateDiscretization.lean` SHA-256 `0d509a50185c80654ce00220a1930d255062a28067db4fac346047b9d8795069`; gh SHA `0d509a50185c80654ce00220a1930d255062a28067db4fac346047b9d8795069` (match).
- `Papers/arxiv_2112_00024/BeltramettiBugajski.lean` SHA-256 `19d1c8332ee50ef5fe0c8831588f8b0331ff026a4bccda1bd976392342db664f`; gh SHA `19d1c8332ee50ef5fe0c8831588f8b0331ff026a4bccda1bd976392342db664f` (match).
- `Papers/arxiv_2112_00024/ClassicalSimulation.lean` SHA-256 `072f230289fc7dfa6f8ffd38e3af4a865da7de05ef41a18901a3de4f2714be1d`; gh SHA `072f230289fc7dfa6f8ffd38e3af4a865da7de05ef41a18901a3de4f2714be1d` (match).
- `Papers/arxiv_2112_00024/FactorizationDisproof.lean` SHA-256 `383409992edb0c5b9a96d50bc465ec61752d84dd8f9893b5747703b032fda9b5`; gh SHA `383409992edb0c5b9a96d50bc465ec61752d84dd8f9893b5747703b032fda9b5` (match).
- `Papers/arxiv_2112_00024/StochasticLemma.lean` SHA-256 `f64d9eb6d650a114ace19b148d0832465d1dd5be89e210fc2912717949c18f7d`; gh SHA `f64d9eb6d650a114ace19b148d0832465d1dd5be89e210fc2912717949c18f7d` (match).
- Closure: 382 modules, 18 failures. Build 9 s, probe 3 s, exit 1.
- Attempt superseded: the same failure after the missing file was fetched (git blob SHA 891a0bba86a6ef1b8a568ed03fb65bf4b96cd32f, equal to GitHub's contents-API SHA); the closure scan still skipped it. The scan was fixed and the row rebuilt in the block below (383 modules).
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
- Notes: Twelve not_* theorems; several are conditional on BQP != BPP.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank 5. arXiv 2301.03219. Formal matrix rings: isomorphism problem. No journal reference seen in an arXiv listing. Provisional in B1 (counterexample for Q[eps], s = eps).

- Corpus: [formal-papers-2023](https://github.com/google-deepmind/formal-papers-2023/tree/1e0b6083) at `1e0b6083`, `arxiv/2301.03219/`
- `Papers/arxiv_2301_03219/Counterexample.lean` SHA-256 `30e2757f19748d3993f39cf327d7a52aa2a0279959be593645a2dcc1af7efadd`; gh SHA `30e2757f19748d3993f39cf327d7a52aa2a0279959be593645a2dcc1af7efadd` (match).
- Closure: 23 modules, 0 failures. Build 291 s, probe 12 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2301_03219.counterexample_isBlockCanonicalForm`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2301_03219.counterexample_isBlockCanonicalForm : Papers.arxiv_2301_03219.IsBlockCanonicalForm DualNumber.eps Papers.arxiv_2301_03219.counterexampleFactorSystem₁.principalFactorMatrix Papers.arxiv_2301_03219.ceBlock`
  - `Papers.arxiv_2301_03219.counterexample_principalFactorMatrix_eq`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2301_03219.counterexample_principalFactorMatrix_eq : Papers.arxiv_2301_03219.counterexampleFactorSystem₁.principalFactorMatrix = Papers.arxiv_2301_03219.counterexampleFactorSystem₂.principalFactorMatrix`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank 38 (an earlier sort reads it as MISREAD). arXiv 2112.00024. Quantum computational advantage implies contextuality. B1 notes a fair alternative reading is MISREAD (the authors cite Spekkens' standard notion).

- Corpus: [formal-papers-2021](https://github.com/google-deepmind/formal-papers-2021/tree/004978f6) at `004978f6`, `arxiv/2112.00024/`
- `Papers/arxiv_2112_00024/ApproximateDiscretization.lean` SHA-256 `0d509a50185c80654ce00220a1930d255062a28067db4fac346047b9d8795069`; gh SHA `0d509a50185c80654ce00220a1930d255062a28067db4fac346047b9d8795069` (match).
- `Papers/arxiv_2112_00024/BeltramettiBugajski.lean` SHA-256 `19d1c8332ee50ef5fe0c8831588f8b0331ff026a4bccda1bd976392342db664f`; gh SHA `19d1c8332ee50ef5fe0c8831588f8b0331ff026a4bccda1bd976392342db664f` (match).
- `Papers/arxiv_2112_00024/ClassicalSimulation.lean` SHA-256 `072f230289fc7dfa6f8ffd38e3af4a865da7de05ef41a18901a3de4f2714be1d`; gh SHA `072f230289fc7dfa6f8ffd38e3af4a865da7de05ef41a18901a3de4f2714be1d` (match).
- `Papers/arxiv_2112_00024/FactorizationDisproof.lean` SHA-256 `383409992edb0c5b9a96d50bc465ec61752d84dd8f9893b5747703b032fda9b5`; gh SHA `383409992edb0c5b9a96d50bc465ec61752d84dd8f9893b5747703b032fda9b5` (match).
- `Papers/arxiv_2112_00024/StochasticLemma.lean` SHA-256 `f64d9eb6d650a114ace19b148d0832465d1dd5be89e210fc2912717949c18f7d`; gh SHA `f64d9eb6d650a114ace19b148d0832465d1dd5be89e210fc2912717949c18f7d` (match).
- Closure: 383 modules, 0 failures. Build 406 s, probe 20 s, exit 0.
- Rerun note: this block supersedes the two blocks above for this row (kept, not deleted). One source file had to be fetched into the shared tree: `CslibFrontier/Computability/Machines/Turing/MultiTape/Internal/DegreeLifts.lean` from `cslib-community/cslib-frontier` at the pinned `3edaa3ebf95cb6efbcf06b44c874b0aa74d90b6c`, 1457 bytes, git blob SHA `891a0bba86a6ef1b8a568ed03fb65bf4b96cd32f` (equal to GitHub's contents-API SHA), SHA-256 `321209671f6877460eccf25401bb655968b7d7b63e8b8243d7c4cb479fd9edd2`. A scan of every import in the shared cslib and cslib-frontier trees found no other missing source file.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2112_00024.no_approxDiscretizedFactorizedModel_of_not_mem_BPP`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2112_00024.no_approxDiscretizedFactorizedModel_of_not_mem_BPP : ∀ {α : Type} (enc : α ↪ List Bool), ∀ A ∉ Cslib.Complexity.BPP enc, ∀ (F : Cslib.Quantum.UniformCircuitFamily), (∀ (a : α), (a ∈ A → 2 / 3 ≤ F.acceptProb (enc a)) ∧ (a ∉ A → F.acceptProb (enc a) ≤ 1 / 3)) → ∀ (N : ℕ), IsEmpty (Papers.arxiv_2112_00024.ApproxDiscretizedFactorizedModel F N)`
  - `Papers.arxiv_2112_00024.no_discretizable_measurableFactorizedModel_of_not_mem_BPP`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2112_00024.no_discretizable_measurableFactorizedModel_of_not_mem_BPP : ∀ {α : Type} (enc : α ↪ List Bool), ∀ A ∉ Cslib.Complexity.BPP enc, ∀ (F : Cslib.Quantum.UniformCircuitFamily), (∀ (a : α), (a ∈ A → 2 / 3 ≤ F.acceptProb (enc a)) ∧ (a ∉ A → F.acceptProb (enc a) ≤ 1 / 3)) → ∀ (N : ℕ), IsEmpty (Papers.arxiv_2112_00024.DiscretizableMeasurableModel F N)`
  - `Papers.arxiv_2112_00024.no_dyadicFactorizedModel_of_not_mem_BPP`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2112_00024.no_dyadicFactorizedModel_of_not_mem_BPP : ∀ {α : Type} (enc : α ↪ List Bool), ∀ A ∉ Cslib.Complexity.BPP enc, ∀ (F : Cslib.Quantum.UniformCircuitFamily), (∀ (a : α), (a ∈ A → 2 / 3 ≤ F.acceptProb (enc a)) ∧ (a ∉ A → F.acceptProb (enc a) ≤ 1 / 3)) → ∀ (N : ℕ), IsEmpty (Papers.arxiv_2112_00024.DyadicFactorizedModel F N)`
  - `Papers.arxiv_2112_00024.not_forall_ncom_opInvertible_deterministic`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2112_00024.not_forall_ncom_opInvertible_deterministic : ¬∀ (O : Papers.arxiv_2112_00024.OperationalCircuitTheory) (Λ : Type) [inst : MeasurableSpace Λ] [MeasurableSingletonClass Λ] (M : Papers.arxiv_2112_00024.OntologicalModel O Λ), M.IsNCOM → ∀ (t : O.Trans), O.IsOpInvertible t → Papers.arxiv_2112_00024.OntologicalModel.IsDeterministicKernel (M.trans t)`
  - `Papers.arxiv_2112_00024.not_forall_restrictively_invertible_extension`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2112_00024.not_forall_restrictively_invertible_extension : ¬∀ (A B : Matrix (Fin 3) (Fin 3) ℝ) (μ₀ μ₁ : Fin 3 → ℝ), (∀ (i : Fin 3), 0 ≤ μ₀ i) → ∑ i, μ₀ i = 1 → (∀ (i : Fin 3), 0 ≤ μ₁ i) → ∑ i, μ₁ i = 1 → A ∈ Matrix.colStochastic ℝ (Fin 3) → B ∈ Matrix.colStochastic ℝ (Fin 3) → A.mulVec μ₀ = μ₁ → B.mulVec μ₁ = μ₀ → ∃ S ∈ Matrix.colStochastic ℝ (Fin 3), (∃ T ∈ Matrix.colStochastic ℝ (Fin 3), T * S = 1 ∧ S * T = 1) ∧ S.mulVec μ₀ = μ₁`
  - `Papers.arxiv_2112_00024.not_literal_lemma_deterministic_gates`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2112_00024.not_literal_lemma_deterministic_gates : ∃ Λ x, ∃ (_ : MeasurableSingletonClass Λ), ∃ M, M.IsNCOM ∧ have notCirc := ⟨[Papers.arxiv_2112_00024.singleNotGate], ⋯⟩; (Papers.arxiv_2112_00024.quantumCircuitTheory 1 Papers.arxiv_2112_00024.notGateSet).IsOpInvertible notCirc ∧ ¬Papers.arxiv_2112_00024.OntologicalModel.IsDeterministicKernel (M.trans notCirc)`
  - `Papers.arxiv_2112_00024.not_mainClaim_of_BQP_ne_BPP`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2112_00024.not_mainClaim_of_BQP_ne_BPP : ∀ {α : Type} (enc : α ↪ List Bool), Cslib.Complexity.BQP enc ≠ Cslib.Complexity.BPP enc → ¬Papers.arxiv_2112_00024.MainClaim enc`
  - `Papers.arxiv_2112_00024.not_pairwise_factorization_beltramettiBugajski`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2112_00024.not_pairwise_factorization_beltramettiBugajski : ∀ (n : ℕ), 4 ≤ n → ¬Papers.arxiv_2112_00024.HasPairwiseFactorization (fun i j hij C => Papers.arxiv_2112_00024.SupportedOnPair i j hij C) (Papers.arxiv_2112_00024.beltramettiBugajskiModel n)`
  - `Papers.arxiv_2112_00024.not_pairwise_factorization_operationalQuotient`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2112_00024.not_pairwise_factorization_operationalQuotient : ¬Papers.arxiv_2112_00024.HasPairwiseFactorization (fun i j hij C => Papers.arxiv_2112_00024.SupportedOnPair i j hij ↑C) (Papers.arxiv_2112_00024.operationalQuotientModel (Papers.arxiv_2112_00024.quantumCircuitTheory 4 Papers.arxiv_2112_00024.twoQubitGateSet))`
  - `Papers.arxiv_2112_00024.not_restrictively_invertible_extension`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2112_00024.not_restrictively_invertible_extension : Papers.arxiv_2112_00024.counterexampleA ∈ Matrix.colStochastic ℝ (Fin 3) ∧ Papers.arxiv_2112_00024.counterexampleB ∈ Matrix.colStochastic ℝ (Fin 3) ∧ Papers.arxiv_2112_00024.counterexampleA.mulVec Papers.arxiv_2112_00024.counterexampleMu0 = Papers.arxiv_2112_00024.counterexampleMu1 ∧ Papers.arxiv_2112_00024.counterexampleB.mulVec Papers.arxiv_2112_00024.counterexampleMu1 = Papers.arxiv_2112_00024.counterexampleMu0 ∧ ¬∃ S ∈ Matrix.colStochastic ℝ (Fin 3), (∃ T ∈ Matrix.colStochastic ℝ (Fin 3), T * S = 1 ∧ S * T = 1) ∧ S.mulVec Papers.arxiv_2112_00024.counterexampleMu0 = Papers.arxiv_2112_00024.counterexampleMu1`
  - `Papers.arxiv_2112_00024.not_single_qubit_factorization_beltramettiBugajski`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2112_00024.not_single_qubit_factorization_beltramettiBugajski : ∀ (n : ℕ), 2 ≤ n → ¬Papers.arxiv_2112_00024.HasSingleQubitFactorization (fun i C => Papers.arxiv_2112_00024.SupportedOnWire i C) (Papers.arxiv_2112_00024.beltramettiBugajskiModel n)`
  - `Papers.arxiv_2112_00024.not_single_qubit_factorization_operationalQuotient`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2112_00024.not_single_qubit_factorization_operationalQuotient : ¬Papers.arxiv_2112_00024.HasSingleQubitFactorization (fun i C => Papers.arxiv_2112_00024.SupportedOnWire i ↑C) (Papers.arxiv_2112_00024.operationalQuotientModel (Papers.arxiv_2112_00024.quantumCircuitTheory 2 Papers.arxiv_2112_00024.twoQubitGateSet))`
- Notes: Twelve not_* theorems; several are conditional on BQP != BPP.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank 18. arXiv 1404.2352. Low-complexity decoding is asymptotically optimal in the SIMO MAC. No journal reference seen in an arXiv listing. Not a finite case.

- Corpus: [formal-papers-2014](https://github.com/google-deepmind/formal-papers-2014/tree/4a734ab6) at `4a734ab6`, `arxiv/1404.2352/`
- `Papers/arxiv_1404_2352/AsymptoticAnalysis.lean` SHA-256 `f8deced7252a780dfec61d8e3888694ed22e55803fa714d41f1fbf015782ceed`; gh SHA `f8deced7252a780dfec61d8e3888694ed22e55803fa714d41f1fbf015782ceed` (match).
- `Papers/arxiv_1404_2352/Extensions.lean` SHA-256 `5ffcccb8020e0cbffbe9ab05333912a596c443828bb201170b5f7f6ec3a48e75`; gh SHA `5ffcccb8020e0cbffbe9ab05333912a596c443828bb201170b5f7f6ec3a48e75` (match).
- `Papers/arxiv_1404_2352/RISQRefutation.lean` SHA-256 `08a8e95d1656fb2fad349baa43cc03db8aa67eeb165222c9ef7f9424e81d6720`; gh SHA `08a8e95d1656fb2fad349baa43cc03db8aa67eeb165222c9ef7f9424e81d6720` (match).
- Closure: 108 modules, 0 failures. Build 449 s, probe 23 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_1404_2352.disproof_section6d_sublinear_risq_rate`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_1404_2352.disproof_section6d_sublinear_risq_rate : ∀ {σ γ : ℝ}, 0 < σ → 0 < γ → (∀ (dec : (m n : ℕ) → Matrix (Fin m) (Fin n) ℝ → (Fin m → ℝ) → (Fin n → ℝ) → Fin n → ℝ), (∀ (m n : ℕ) (H : Matrix (Fin m) (Fin n) ℝ) (y : Fin m → ℝ) (xr : Fin n → ℝ), dec m n H y xr ∈ Papers.arxiv_1404_2352.risqSolutionSet (Papers.arxiv_1404_2352.isqBoxMinimizerSet H y) xr) → ∀ (x0 : (n : ℕ) → Fin n → ℝ), (∀ (n : ℕ), x0 n ∈ Papers.arxiv_1404_2352.bpskSet n) → ¬∃ n0, ∀ n ≥ n0, ∀ (m : ℕ), ↑m = 1 / 8000000 * ↑n → ∀ (j : Fin n), (Papers.arxiv_1404_2352.risqJointMeasure m n σ).real {ω | dec m n ω.1 (Papers.arxiv_1404_2352.receivedSignal ω.1 (x0 n) ω.2.1) ω.2.2 j ≠ x0 n j} ≤ ↑n ^ (-γ)) ∧ ∀ (dec : (m n : ℕ) → Matrix (Fin m) (Fin n) ℝ → (Fin m → ℝ) → (Fin n → ℝ) → Fin n → ℝ), (∀ (m n : ℕ) (H : Matrix (Fin m) (Fin n) ℝ) (y : Fin m → ℝ) (xr : Fin n → ℝ), dec m n H y xr ∈ Papers.arxiv_1404_2352.risqAffineS ...`
  - `Papers.arxiv_1404_2352.disproof_thm4_vanishing_alpha_per_user_error`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_1404_2352.disproof_thm4_vanishing_alpha_per_user_error : ∀ {σ ξ : ℝ}, 0 < σ → 0 < ξ → (∀ (dec : (n : ℕ) → Matrix (Fin ⌈1 / Real.log ↑(n + 2) ^ ξ * ↑(n + 2)⌉₊) (Fin (n + 2)) ℝ → (Fin ⌈1 / Real.log ↑(n + 2) ^ ξ * ↑(n + 2)⌉₊ → ℝ) → (Fin (n + 2) → ℝ) → Fin (n + 2) → ℝ), (∀ (n : ℕ) (H : Matrix (Fin ⌈1 / Real.log ↑(n + 2) ^ ξ * ↑(n + 2)⌉₊) (Fin (n + 2)) ℝ) (y : Fin ⌈1 / Real.log ↑(n + 2) ^ ξ * ↑(n + 2)⌉₊ → ℝ) (xr : Fin (n + 2) → ℝ), dec n H y xr ∈ Papers.arxiv_1404_2352.risqSolutionSet (Papers.arxiv_1404_2352.isqBoxMinimizerSet H y) xr) → ∀ (x0 : (n : ℕ) → Fin (n + 2) → ℝ), (∀ (n : ℕ), x0 n ∈ Papers.arxiv_1404_2352.bpskSet (n + 2)) → ∀ (j : (n : ℕ) → Fin (n + 2)), ¬Filter.Tendsto (fun n => (Papers.arxiv_1404_2352.risqJointMeasure ⌈1 / Real.log ↑(n + 2) ^ ξ * ↑(n + 2)⌉₊ (n + 2) σ).real {ω | dec n ω.1 (Papers.arxiv_1404_2352.receivedSignal ω.1 (x0 n) ω.2.1) ω.2.2 (j n) ≠ x0 n (j n) ...`
  - `Papers.arxiv_1404_2352.disproof_thm_main2_risq_per_user_error`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_1404_2352.disproof_thm_main2_risq_per_user_error : ∀ {σ : ℝ}, 0 < σ → (∀ (dec : (q : ℕ) → Matrix (Fin (q + 1)) (Fin (8000000 * (q + 1))) ℝ → (Fin (q + 1) → ℝ) → (Fin (8000000 * (q + 1)) → ℝ) → Fin (8000000 * (q + 1)) → ℝ), (∀ (q : ℕ) (H : Matrix (Fin (q + 1)) (Fin (8000000 * (q + 1))) ℝ) (y : Fin (q + 1) → ℝ) (xr : Fin (8000000 * (q + 1)) → ℝ), dec q H y xr ∈ Papers.arxiv_1404_2352.risqSolutionSet (Papers.arxiv_1404_2352.isqBoxMinimizerSet H y) xr) → ∀ (x0 : (q : ℕ) → Fin (8000000 * (q + 1)) → ℝ), (∀ (q : ℕ), x0 q ∈ Papers.arxiv_1404_2352.bpskSet (8000000 * (q + 1))) → ∀ (j : (q : ℕ) → Fin (8000000 * (q + 1))), ¬Filter.Tendsto (fun q => (Papers.arxiv_1404_2352.risqJointMeasure (q + 1) (8000000 * (q + 1)) σ).real {ω | dec q ω.1 (Papers.arxiv_1404_2352.receivedSignal ω.1 (x0 q) ω.2.1) ω.2.2 (j q) ≠ x0 q (j q)}) Filter.atTop (nhds 0)) ∧ ∀ (dec : (q : ℕ) → Matrix (Fin (q + 1))  ...`
  - `Papers.arxiv_1404_2352.disproof_thm_main_risq_affine_block_error`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_1404_2352.disproof_thm_main_risq_affine_block_error : ∀ {σ : ℝ}, 0 < σ → ∀ (dec : (m n : ℕ) → Matrix (Fin m) (Fin n) ℝ → (Fin m → ℝ) → (Fin n → ℝ) → Fin n → ℝ), (∀ (m n : ℕ) (H : Matrix (Fin m) (Fin n) ℝ) (y : Fin m → ℝ) (xr : Fin n → ℝ), dec m n H y xr ∈ Papers.arxiv_1404_2352.risqAffineSolutionSet H y xr) → ∀ (x0 : (n : ℕ) → Fin n → ℝ), (∀ (n : ℕ), x0 n ∈ Papers.arxiv_1404_2352.bpskSet n) → ¬∃ d > 0, ∃ n0, ∀ n ≥ n0, ∀ (m : ℕ), ↑m = 1 / 8000000 * ↑n → (Papers.arxiv_1404_2352.risqJointMeasure m n σ).real {ω | 1 / 8 * ↑n ≤ ↑(Papers.arxiv_1404_2352.numSymbolErrors (dec m n ω.1 (Papers.arxiv_1404_2352.receivedSignal ω.1 (x0 n) ω.2.1) ω.2.2) (x0 n))} ≤ 2 ^ (-d * ↑n * Real.log ↑n)`
  - `Papers.arxiv_1404_2352.disproof_thm_main_risq_block_error`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_1404_2352.disproof_thm_main_risq_block_error : ∀ {σ : ℝ}, 0 < σ → ∀ (dec : (m n : ℕ) → Matrix (Fin m) (Fin n) ℝ → (Fin m → ℝ) → (Fin n → ℝ) → Fin n → ℝ), (∀ (m n : ℕ) (H : Matrix (Fin m) (Fin n) ℝ) (y : Fin m → ℝ) (xr : Fin n → ℝ), dec m n H y xr ∈ Papers.arxiv_1404_2352.risqSolutionSet (Papers.arxiv_1404_2352.isqBoxMinimizerSet H y) xr) → ∀ (x0 : (n : ℕ) → Fin n → ℝ), (∀ (n : ℕ), x0 n ∈ Papers.arxiv_1404_2352.bpskSet n) → ¬∃ d > 0, ∃ n0, ∀ n ≥ n0, ∀ (m : ℕ), ↑m = 1 / 8000000 * ↑n → (Papers.arxiv_1404_2352.risqJointMeasure m n σ).real {ω | 1 / 8 * ↑n ≤ ↑(Papers.arxiv_1404_2352.numSymbolErrors (dec m n ω.1 (Papers.arxiv_1404_2352.receivedSignal ω.1 (x0 n) ω.2.1) ω.2.2) (x0 n))} ≤ 2 ^ (-d * ↑n * Real.log ↑n)`
  - `Papers.arxiv_1404_2352.disproof_thm_mainseq_risq_block_error`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_1404_2352.disproof_thm_mainseq_risq_block_error : ∀ {σ ξ : ℝ}, 0 < σ → 0 < ξ → ξ < 1 → (∀ (dec : (n : ℕ) → Matrix (Fin ⌈1 / Real.log ↑n ^ ξ * ↑n⌉₊) (Fin n) ℝ → (Fin ⌈1 / Real.log ↑n ^ ξ * ↑n⌉₊ → ℝ) → (Fin n → ℝ) → Fin n → ℝ), (∀ (n : ℕ) (H : Matrix (Fin ⌈1 / Real.log ↑n ^ ξ * ↑n⌉₊) (Fin n) ℝ) (y : Fin ⌈1 / Real.log ↑n ^ ξ * ↑n⌉₊ → ℝ) (xr : Fin n → ℝ), dec n H y xr ∈ Papers.arxiv_1404_2352.risqSolutionSet (Papers.arxiv_1404_2352.isqBoxMinimizerSet H y) xr) → ∀ (x0 : (n : ℕ) → Fin n → ℝ), (∀ (n : ℕ), x0 n ∈ Papers.arxiv_1404_2352.bpskSet n) → ¬∃ d > 0, ∃ n0, ∀ n ≥ n0, (Papers.arxiv_1404_2352.risqJointMeasure ⌈1 / Real.log ↑n ^ ξ * ↑n⌉₊ n σ).real {ω | 1 / 8 * ↑n ≤ ↑(Papers.arxiv_1404_2352.numSymbolErrors (dec n ω.1 (Papers.arxiv_1404_2352.receivedSignal ω.1 (x0 n) ω.2.1) ω.2.2) (x0 n))} ≤ 2 ^ (-d * ↑n * Real.log ↑n ^ (1 - ξ))) ∧ ∀ (dec : (n : ℕ) → Matrix (Fin ⌈1 / Real.log ↑n  ...`
  - `Papers.arxiv_1404_2352.not_eventually_lemma1mod_unscaled`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_1404_2352.not_eventually_lemma1mod_unscaled : ∀ {ξ k' : ℝ}, 0 < ξ → ξ < 1 → 0 < k' → k' < 1 → ¬∃ n0, ∀ n > n0, ∀ (m : ℕ), Papers.arxiv_1404_2352.alphaSeq ξ n * ↑n ≤ ↑m → ∀ i ≤ n, k' * ↑n < ↑i → ∀ c ∈ Papers.arxiv_1404_2352.errorCoeffBox (Papers.arxiv_1404_2352.prefixErrorSet n i), (Papers.arxiv_1404_2352.gaussianChannelMeasure m n).real {H | Papers.arxiv_1404_2352.sqNorm (H.mulVec c) < ↑n * Real.log ↑n ^ (1 - ξ)} ≤ Real.exp (-↑n * Real.log ↑n ^ (1 - ξ))`
  - `Papers.arxiv_1404_2352.not_surjective_linfProj_of_nonempty_nullspace`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_1404_2352.not_surjective_linfProj_of_nonempty_nullspace : (∀ (p : Fin 3 → ℝ), (∃ g ∈ Papers.arxiv_1404_2352.unitCube 3, p ∈ Papers.arxiv_1404_2352.linfProjSet (Papers.arxiv_1404_2352.affineSolutionSet Papers.arxiv_1404_2352.counterexampleH Papers.arxiv_1404_2352.counterexampleXStar) g) → ‖p‖ ≤ 3) ∧ ∃ x ∈ Papers.arxiv_1404_2352.affineSolutionSet Papers.arxiv_1404_2352.counterexampleH Papers.arxiv_1404_2352.counterexampleXStar, 3 < ‖x‖`
- Notes: Eight disproof_* / not_* theorems.
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank 19. arXiv 2302.06535. Dynamical properties of coarse-grained linear SDEs. Group C or B1 row; journal status not looked up.

- Corpus: [formal-papers-2023](https://github.com/google-deepmind/formal-papers-2023/tree/1e0b6083) at `1e0b6083`, `arxiv/2302.06535/`
- `Papers/arxiv_2302_06535/GlobalBounds.lean` SHA-256 `fb723c518912a8fa20ae9ad1f0403c7525fe8e5144aa2ac3f377662838f6789d`; gh SHA `fb723c518912a8fa20ae9ad1f0403c7525fe8e5144aa2ac3f377662838f6789d` (match).
- `Papers/arxiv_2302_06535/GlobalCoarsening.lean` SHA-256 `8cb7884970590b4d4111af1fece688af43615aea95fd7d48a577eb9931a7e9b8`; gh SHA `8cb7884970590b4d4111af1fece688af43615aea95fd7d48a577eb9931a7e9b8` (match).
- `Papers/arxiv_2302_06535/MatrixJensen.lean` SHA-256 `e6ec18981f2de7df661040272abe305be1dc05e8112e0804039229eb8b19c65a`; gh SHA `e6ec18981f2de7df661040272abe305be1dc05e8112e0804039229eb8b19c65a` (match).
- Closure: 156 modules, 0 failures. Build 1247 s, probe 19 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2302_06535.not_cor_coarsening_coarest_vs_intermediate`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2302_06535.not_cor_coarsening_coarest_vs_intermediate : ∀ {β : ℝ}, 0 < β → ∃ τ > 0, ¬‖Papers.arxiv_2302_06535.coarseningCounterexampleX * Papers.arxiv_2302_06535.cgAutocovApp1 β Papers.arxiv_2302_06535.coarseningCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ * Papers.arxiv_2302_06535.coarseningCounterexampleX.transpose - Papers.arxiv_2302_06535.cgAutocovApp1 β Papers.arxiv_2302_06535.coarseningCounterexampleA (Papers.arxiv_2302_06535.coarseningCounterexampleX * Papers.arxiv_2302_06535.coordProj23) τ‖ ≤ ‖Papers.arxiv_2302_06535.cgAutocovFull β Papers.arxiv_2302_06535.coarseningCounterexampleA (Papers.arxiv_2302_06535.coarseningCounterexampleX * Papers.arxiv_2302_06535.coordProj23) τ - Papers.arxiv_2302_06535.cgAutocovApp1 β Papers.arxiv_2302_06535.coarseningCounterexampleA (Papers.arxiv_2302_06535.coarseningCounterexampleX * Papers.arxiv_2302_06535.coordProj23) τ‖`
  - `Papers.arxiv_2302_06535.not_cor_coarsening_coarest_vs_intermediate_universal`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2302_06535.not_cor_coarsening_coarest_vs_intermediate_universal : ¬∀ (d n N : ℕ), 0 < d → d < n → n < N → ∀ (β : ℝ), 0 < β → ∀ (A : Matrix (Fin N) (Fin N) ℝ) (Φ : Matrix (Fin n) (Fin N) ℝ) (Ψ : Matrix (Fin (N - n)) (Fin N) ℝ) (X : Matrix (Fin d) (Fin n) ℝ) (Ξ : Matrix (Fin (n - d)) (Fin n) ℝ), A.PosDef → Papers.arxiv_2302_06535.IsOrthogonalComplementRows Φ Ψ → Papers.arxiv_2302_06535.IsOrthogonalComplementRows X Ξ → ∀ τ > 0, have M₀ := β⁻¹ • A⁻¹; have S₀ := β⁻¹ • (Papers.arxiv_2302_06535.cgEffectiveDrift A Φ)⁻¹; have S₀' := β⁻¹ • (Papers.arxiv_2302_06535.cgEffectiveDrift A (X * Φ))⁻¹; (Filter.atTop.limUnder fun t => ‖X * Papers.arxiv_2302_06535.ouTwoTimeCov (-Papers.arxiv_2302_06535.cgEffectiveDrift A Φ) (√(2 * β⁻¹) • 1) S₀ (t + τ) t * X.transpose - Papers.arxiv_2302_06535.ouTwoTimeCov (-Papers.arxiv_2302_06535.cgEffectiveDrift A (X * Φ)) (√(2 * β⁻¹) • 1) S₀' (t + τ) t‖) ≤ F ...`
  - `Papers.arxiv_2302_06535.not_cor_coarsening_intermediate_le_full`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2302_06535.not_cor_coarsening_intermediate_le_full : ∀ {β : ℝ}, 0 < β → ∃ τ > 0, ¬Papers.arxiv_2302_06535.coarseningCounterexampleX * Papers.arxiv_2302_06535.cgAutocovApp1 β Papers.arxiv_2302_06535.coarseningCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ * Papers.arxiv_2302_06535.coarseningCounterexampleX.transpose ≤ Papers.arxiv_2302_06535.cgAutocovFull β Papers.arxiv_2302_06535.coarseningCounterexampleA (Papers.arxiv_2302_06535.coarseningCounterexampleX * Papers.arxiv_2302_06535.coordProj23) τ`
  - `Papers.arxiv_2302_06535.not_cor_coarsening_limUnder_coarest_vs_intermediate`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2302_06535.not_cor_coarsening_limUnder_coarest_vs_intermediate : ∀ {β : ℝ}, 0 < β → ∀ (M₀ : Matrix (Fin 3) (Fin 3) ℝ) (S₀ : Matrix (Fin 2) (Fin 2) ℝ) (S₀' : Matrix (Fin 1) (Fin 1) ℝ), have A := Papers.arxiv_2302_06535.coarseningCounterexampleA; have Φ := Papers.arxiv_2302_06535.coordProj23; have X := Papers.arxiv_2302_06535.coarseningCounterexampleX; ∃ τ > 0, ¬(Filter.atTop.limUnder fun t => ‖X * Papers.arxiv_2302_06535.ouTwoTimeCov (-Papers.arxiv_2302_06535.cgEffectiveDrift A Φ) (√(2 * β⁻¹) • 1) S₀ (t + τ) t * X.transpose - Papers.arxiv_2302_06535.ouTwoTimeCov (-Papers.arxiv_2302_06535.cgEffectiveDrift A (X * Φ)) (√(2 * β⁻¹) • 1) S₀' (t + τ) t‖) ≤ Filter.atTop.limUnder fun t => ‖X * Φ * Papers.arxiv_2302_06535.ouTwoTimeCov (-A) (√(2 * β⁻¹) • 1) M₀ (t + τ) t * (X * Φ).transpose - Papers.arxiv_2302_06535.ouTwoTimeCov (-Papers.arxiv_2302_06535.cgEffectiveDrift A (X * Φ)) (√(2 ...`
  - `Papers.arxiv_2302_06535.not_cor_coarsening_limUnder_upper_bound_coarest`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2302_06535.not_cor_coarsening_limUnder_upper_bound_coarest : ∀ {β : ℝ}, 0 < β → ∀ (M₀ : Matrix (Fin 3) (Fin 3) ℝ) (S₀ : Matrix (Fin 2) (Fin 2) ℝ) (S₀' : Matrix (Fin 1) (Fin 1) ℝ), have A := Papers.arxiv_2302_06535.coarseningCounterexampleA; have Φ := Papers.arxiv_2302_06535.coordProj23; have X := Papers.arxiv_2302_06535.coarseningCounterexampleX; ∃ τ > 0, ¬(Filter.atTop.limUnder fun t => ‖X * Φ * Papers.arxiv_2302_06535.ouTwoTimeCov (-A) (√(2 * β⁻¹) • 1) M₀ (t + τ) t * (X * Φ).transpose - X * Papers.arxiv_2302_06535.ouTwoTimeCov (-Papers.arxiv_2302_06535.cgEffectiveDrift A Φ) (√(2 * β⁻¹) • 1) S₀ (t + τ) t * X.transpose‖) ≤ Filter.atTop.limUnder fun t => ‖X * Φ * Papers.arxiv_2302_06535.ouTwoTimeCov (-A) (√(2 * β⁻¹) • 1) M₀ (t + τ) t * (X * Φ).transpose - Papers.arxiv_2302_06535.ouTwoTimeCov (-Papers.arxiv_2302_06535.cgEffectiveDrift A (X * Φ)) (√(2 * β⁻¹) • 1) S₀' (t + τ) t ...`
  - `Papers.arxiv_2302_06535.not_cor_coarsening_upper_bound_coarest`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2302_06535.not_cor_coarsening_upper_bound_coarest : ∀ {β : ℝ}, 0 < β → ∃ τ > 0, ¬‖Papers.arxiv_2302_06535.cgAutocovFull β Papers.arxiv_2302_06535.coarseningCounterexampleA (Papers.arxiv_2302_06535.coarseningCounterexampleX * Papers.arxiv_2302_06535.coordProj23) τ - Papers.arxiv_2302_06535.coarseningCounterexampleX * Papers.arxiv_2302_06535.cgAutocovApp1 β Papers.arxiv_2302_06535.coarseningCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ * Papers.arxiv_2302_06535.coarseningCounterexampleX.transpose‖ ≤ ‖Papers.arxiv_2302_06535.cgAutocovFull β Papers.arxiv_2302_06535.coarseningCounterexampleA (Papers.arxiv_2302_06535.coarseningCounterexampleX * Papers.arxiv_2302_06535.coordProj23) τ - Papers.arxiv_2302_06535.cgAutocovApp1 β Papers.arxiv_2302_06535.coarseningCounterexampleA (Papers.arxiv_2302_06535.coarseningCounterexampleX * Papers.arxiv_2302_06535.coordProj23) τ‖`
  - `Papers.arxiv_2302_06535.not_cor_coarsening_upper_bound_coarest_universal`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2302_06535.not_cor_coarsening_upper_bound_coarest_universal : ¬∀ (d n N : ℕ), 0 < d → d < n → n < N → ∀ (β : ℝ), 0 < β → ∀ (A : Matrix (Fin N) (Fin N) ℝ) (Φ : Matrix (Fin n) (Fin N) ℝ) (Ψ : Matrix (Fin (N - n)) (Fin N) ℝ) (X : Matrix (Fin d) (Fin n) ℝ) (Ξ : Matrix (Fin (n - d)) (Fin n) ℝ), A.PosDef → Papers.arxiv_2302_06535.IsOrthogonalComplementRows Φ Ψ → Papers.arxiv_2302_06535.IsOrthogonalComplementRows X Ξ → ∀ τ > 0, have M₀ := β⁻¹ • A⁻¹; have S₀ := β⁻¹ • (Papers.arxiv_2302_06535.cgEffectiveDrift A Φ)⁻¹; have S₀' := β⁻¹ • (Papers.arxiv_2302_06535.cgEffectiveDrift A (X * Φ))⁻¹; (Filter.atTop.limUnder fun t => ‖X * Φ * Papers.arxiv_2302_06535.ouTwoTimeCov (-A) (√(2 * β⁻¹) • 1) M₀ (t + τ) t * (X * Φ).transpose - X * Papers.arxiv_2302_06535.ouTwoTimeCov (-Papers.arxiv_2302_06535.cgEffectiveDrift A Φ) (√(2 * β⁻¹) • 1) S₀ (t + τ) t * X.transpose‖) ≤ Filter.atTop.limUnder fun t ...`
  - `Papers.arxiv_2302_06535.not_isPosDefOperatorConvexOn_pow_three`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2302_06535.not_isPosDefOperatorConvexOn_pow_three : ¬Papers.arxiv_2302_06535.IsPosDefOperatorConvexOn fun x => x ^ 3`
  - `Papers.arxiv_2302_06535.not_loewner_jensen_pow_three`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2302_06535.not_loewner_jensen_pow_three : ¬cfc (fun x => x ^ 3) (Papers.arxiv_2302_06535.coordProj23 * Papers.arxiv_2302_06535.tridiagCounterexampleA * Papers.arxiv_2302_06535.coordProj23.transpose) ≤ Papers.arxiv_2302_06535.coordProj23 * cfc (fun x => x ^ 3) Papers.arxiv_2302_06535.tridiagCounterexampleA * Papers.arxiv_2302_06535.coordProj23.transpose`
  - `Papers.arxiv_2302_06535.not_loewner_ndError_app1_lower`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2302_06535.not_loewner_ndError_app1_lower : ∀ {β : ℝ}, 0 < β → ∃ τ > 0, ¬0 ≤ Papers.arxiv_2302_06535.cgAutocovFull β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ - Papers.arxiv_2302_06535.cgAutocovApp1 β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ`
  - `Papers.arxiv_2302_06535.not_loewner_ndError_app1_upper`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2302_06535.not_loewner_ndError_app1_upper : ∀ {β : ℝ}, 0 < β → ∀ᶠ (τ : ℝ) in nhdsWithin 0 (Set.Ioi 0), ¬Papers.arxiv_2302_06535.cgAutocovFull β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ - Papers.arxiv_2302_06535.cgAutocovApp1 β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ ≤ (β⁻¹ * τ ^ 2 / 2) • (Papers.arxiv_2302_06535.cgDirectDrift Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 - Papers.arxiv_2302_06535.cgEffectiveDrift Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23)`
  - `Papers.arxiv_2302_06535.not_loewner_ndError_app2_lower`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2302_06535.not_loewner_ndError_app2_lower : ∀ {β : ℝ}, 0 < β → ∀ᶠ (τ : ℝ) in nhdsWithin 0 (Set.Ioi 0), ¬(β⁻¹ * τ) • (Papers.arxiv_2302_06535.cgRescaling Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 - 1) ≤ Papers.arxiv_2302_06535.cgAutocovFull β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ - Papers.arxiv_2302_06535.cgAutocovApp2 β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ`
  - `Papers.arxiv_2302_06535.not_loewner_ndError_app2_nonpos_singular`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2302_06535.not_loewner_ndError_app2_nonpos_singular : ∀ {β : ℝ}, 0 < β → ∀ᶠ (τ : ℝ) in nhdsWithin 0 (Set.Ioi 0), ¬Papers.arxiv_2302_06535.cgAutocovFull β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ - Papers.arxiv_2302_06535.cgAutocovApp2 β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ ≤ 0`
  - `Papers.arxiv_2302_06535.not_loewner_ndError_app2_small_time`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2302_06535.not_loewner_ndError_app2_small_time : ∀ {β : ℝ}, 0 < β → ¬∃ τ_star, 0 < τ_star ∧ ∀ τ ∈ Set.Icc 0 τ_star, (β⁻¹ * τ) • (Papers.arxiv_2302_06535.cgRescaling Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 - 1) ≤ Papers.arxiv_2302_06535.cgAutocovFull β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ - Papers.arxiv_2302_06535.cgAutocovApp2 β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ ∧ Papers.arxiv_2302_06535.cgAutocovFull β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ - Papers.arxiv_2302_06535.cgAutocovApp2 β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ ≤ (β⁻¹ * τ) • (1 - Papers.arxiv_2302_06535.cgRescaling Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535 ...`
  - `Papers.arxiv_2302_06535.not_loewner_ndError_app2_upper`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2302_06535.not_loewner_ndError_app2_upper : ∀ {β : ℝ}, 0 < β → ∀ᶠ (τ : ℝ) in nhdsWithin 0 (Set.Ioi 0), ¬Papers.arxiv_2302_06535.cgAutocovFull β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ - Papers.arxiv_2302_06535.cgAutocovApp2 β Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 τ ≤ (β⁻¹ * τ ^ 2 / 2) • (Papers.arxiv_2302_06535.cgDirectDrift Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 - Papers.arxiv_2302_06535.cgRescaling Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 * Papers.arxiv_2302_06535.cgEffectiveDrift Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23 * Papers.arxiv_2302_06535.cgRescaling Papers.arxiv_2302_06535.tridiagCounterexampleA Papers.arxiv_2302_06535.coordProj23) + (β⁻¹ * τ) • (Pa ...`
  - `Papers.arxiv_2302_06535.not_posDef_jensen_pow_three`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2302_06535.not_posDef_jensen_pow_three : ¬(Papers.arxiv_2302_06535.coordProj23 * cfc (fun x => x ^ 3) Papers.arxiv_2302_06535.tridiagCounterexampleA * Papers.arxiv_2302_06535.coordProj23.transpose - cfc (fun x => x ^ 3) (Papers.arxiv_2302_06535.coordProj23 * Papers.arxiv_2302_06535.tridiagCounterexampleA * Papers.arxiv_2302_06535.coordProj23.transpose)).PosDef`
  - `Papers.arxiv_2302_06535.not_th_jensen_normalized`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2302_06535.not_th_jensen_normalized : ¬∀ (n N : ℕ), 0 < n → n < N → ∀ (A : Matrix (Fin N) (Fin N) ℝ) (Φ : Matrix (Fin n) (Fin N) ℝ) (Ψ : Matrix (Fin (N - n)) (Fin N) ℝ) (f : ℝ → ℝ), A.PosDef → Papers.arxiv_2302_06535.IsOrthogonalComplementRows Φ Ψ → (Φ * Φ.transpose).PosDef → MonotoneOn f (Set.Ioi 0) → ConvexOn ℝ (Set.Ioi 0) f → (CFC.sqrt (Φ * Φ.transpose)).transpose * cfc f ((CFC.sqrt (Φ * Φ.transpose))⁻¹ * Φ * A * Φ.transpose * (CFC.sqrt (Φ * Φ.transpose)).transpose⁻¹) * CFC.sqrt (Φ * Φ.transpose) ≤ Φ * cfc f A * Φ.transpose`
  - `Papers.arxiv_2302_06535.not_th_jensen_orthonormal`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2302_06535.not_th_jensen_orthonormal : ¬∀ (n N : ℕ), 0 < n → n < N → ∀ (A : Matrix (Fin N) (Fin N) ℝ) (Φ : Matrix (Fin n) (Fin N) ℝ) (Ψ : Matrix (Fin (N - n)) (Fin N) ℝ) (f : ℝ → ℝ), A.PosDef → Papers.arxiv_2302_06535.IsOrthogonalComplementRows Φ Ψ → MonotoneOn f (Set.Ioi 0) → ConvexOn ℝ (Set.Ioi 0) f → cfc f (Φ * A * Φ.transpose) ≤ Φ * cfc f A * Φ.transpose`
  - `Papers.arxiv_2302_06535.not_thm_ndError_app1_lower`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2302_06535.not_thm_ndError_app1_lower : ¬∀ (n N : ℕ), 0 < n → n < N → ∀ (β : ℝ), 0 < β → ∀ (A : Matrix (Fin N) (Fin N) ℝ) (Φ : Matrix (Fin n) (Fin N) ℝ) (Ψ : Matrix (Fin (N - n)) (Fin N) ℝ), A.PosDef → Papers.arxiv_2302_06535.IsOrthogonalComplementRows Φ Ψ → ∀ τ > 0, 0 ≤ Papers.arxiv_2302_06535.cgAutocovFull β A Φ τ - Papers.arxiv_2302_06535.cgAutocovApp1 β A Φ τ`
  - `Papers.arxiv_2302_06535.not_thm_ndError_app1_upper`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2302_06535.not_thm_ndError_app1_upper : ¬∀ (n N : ℕ), 0 < n → n < N → ∀ (β : ℝ), 0 < β → ∀ (A : Matrix (Fin N) (Fin N) ℝ) (Φ : Matrix (Fin n) (Fin N) ℝ) (Ψ : Matrix (Fin (N - n)) (Fin N) ℝ), A.PosDef → Papers.arxiv_2302_06535.IsOrthogonalComplementRows Φ Ψ → ∀ τ > 0, Papers.arxiv_2302_06535.cgAutocovFull β A Φ τ - Papers.arxiv_2302_06535.cgAutocovApp1 β A Φ τ ≤ (β⁻¹ * τ ^ 2 / 2) • (Papers.arxiv_2302_06535.cgDirectDrift A Φ - Papers.arxiv_2302_06535.cgEffectiveDrift A Φ)`
  - `Papers.arxiv_2302_06535.not_thm_ndError_app2_lower`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2302_06535.not_thm_ndError_app2_lower : ¬∀ (n N : ℕ), 0 < n → n < N → ∀ (β : ℝ), 0 < β → ∀ (A : Matrix (Fin N) (Fin N) ℝ) (Φ : Matrix (Fin n) (Fin N) ℝ) (Ψ : Matrix (Fin (N - n)) (Fin N) ℝ), A.PosDef → Papers.arxiv_2302_06535.IsOrthogonalComplementRows Φ Ψ → ∀ τ > 0, (β⁻¹ * τ) • (Papers.arxiv_2302_06535.cgRescaling A Φ - 1) ≤ Papers.arxiv_2302_06535.cgAutocovFull β A Φ τ - Papers.arxiv_2302_06535.cgAutocovApp2 β A Φ τ`
  - `Papers.arxiv_2302_06535.not_thm_ndError_app2_small_time`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2302_06535.not_thm_ndError_app2_small_time : ¬∀ (n N : ℕ), 0 < n → n < N → ∀ (β : ℝ), 0 < β → ∀ (A : Matrix (Fin N) (Fin N) ℝ) (Φ : Matrix (Fin n) (Fin N) ℝ) (Ψ : Matrix (Fin (N - n)) (Fin N) ℝ), A.PosDef → Papers.arxiv_2302_06535.IsOrthogonalComplementRows Φ Ψ → ∃ τ_star, 0 < τ_star ∧ ∀ τ ∈ Set.Icc 0 τ_star, (β⁻¹ * τ) • (Papers.arxiv_2302_06535.cgRescaling A Φ - 1) ≤ Papers.arxiv_2302_06535.cgAutocovFull β A Φ τ - Papers.arxiv_2302_06535.cgAutocovApp2 β A Φ τ ∧ Papers.arxiv_2302_06535.cgAutocovFull β A Φ τ - Papers.arxiv_2302_06535.cgAutocovApp2 β A Φ τ ≤ (β⁻¹ * τ) • (1 - Papers.arxiv_2302_06535.cgRescaling A Φ)`
  - `Papers.arxiv_2302_06535.not_thm_ndError_app2_upper`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2302_06535.not_thm_ndError_app2_upper : ¬∀ (n N : ℕ), 0 < n → n < N → ∀ (β : ℝ), 0 < β → ∀ (A : Matrix (Fin N) (Fin N) ℝ) (Φ : Matrix (Fin n) (Fin N) ℝ) (Ψ : Matrix (Fin (N - n)) (Fin N) ℝ), A.PosDef → Papers.arxiv_2302_06535.IsOrthogonalComplementRows Φ Ψ → ∀ τ > 0, Papers.arxiv_2302_06535.cgAutocovFull β A Φ τ - Papers.arxiv_2302_06535.cgAutocovApp2 β A Φ τ ≤ (β⁻¹ * τ ^ 2 / 2) • (Papers.arxiv_2302_06535.cgDirectDrift A Φ - Papers.arxiv_2302_06535.cgRescaling A Φ * Papers.arxiv_2302_06535.cgEffectiveDrift A Φ * Papers.arxiv_2302_06535.cgRescaling A Φ) + (β⁻¹ * τ) • (Papers.arxiv_2302_06535.cgRescaling A Φ - 1)`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank 17. arXiv 2402.16777. Approximating simplet frequency distribution for simplicial complexes. Group C or B1 row; journal status not looked up.

- Corpus: [formal-papers-2024](https://github.com/google-deepmind/formal-papers-2024/tree/8c34f76d) at `8c34f76d`, `arxiv/2402.16777/`
- `Papers/arxiv_2402_16777/MixingTimeRefutation.lean` SHA-256 `bf1f8427782325b32cb86f5180b42c025d79a5bedd13507d27421e20c128868a`; gh SHA `bf1f8427782325b32cb86f5180b42c025d79a5bedd13507d27421e20c128868a` (match).
- `Papers/arxiv_2402_16777/Simplet.lean` SHA-256 `0a3f62bfc691625912149d64683863c09cbaeec9344b4e74121b3e84a276273d`; gh SHA `0a3f62bfc691625912149d64683863c09cbaeec9344b4e74121b3e84a276273d` (match).
- Closure: 138 modules, 0 failures. Build 1420 s, probe 13 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2402_16777.not_exists_mixingTime_le_const_mul_log_maxDegree_diam_sq`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2402_16777.not_exists_mixingTime_le_const_mul_log_maxDegree_diam_sq : ∀ {m : ℕ}, 3 ≤ m → ∀ {ε : ℝ}, 0 < ε → ε < 1 / 2 → ¬∃ C, ∀ (n : ℕ) (K : AbstractSimplicialComplex (Fin n)) [inst : DecidableRel K.oneSkeleton.Adj], 3 ≤ n → K.oneSkeleton.Connected → ↑((Papers.arxiv_2402_16777.simpletTransitionMatrix K m).mixingTime (Papers.arxiv_2402_16777.simpletUniformDist K m) ε) ≤ C * Real.log ↑n * ↑K.oneSkeleton.maxDegree * ↑K.oneSkeleton.diam ^ 2`
  - `Papers.arxiv_2402_16777.not_hasVCDimLe_simpletSetFamily_zero`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2402_16777.not_hasVCDimLe_simpletSetFamily_zero : ∀ {V : Type u_1} [inst : Fintype V] {K : AbstractSimplicialComplex V} {m : ℕ}, (Papers.arxiv_2402_16777.simplets K m).Nonempty → 3 ≤ m → ¬ProbabilityTheory.HasVCDimLe (Papers.arxiv_2402_16777.simpletSetFamily K m) 0`
  - `Papers.arxiv_2402_16777.not_shattersSet_simpletSetFamily_of_one_lt_card`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2402_16777.not_shattersSet_simpletSetFamily_of_one_lt_card : ∀ {V : Type u_1} [inst : Fintype V] {K : AbstractSimplicialComplex V} {m : ℕ} {X : Finset (Papers.arxiv_2402_16777.Simplet K m)}, 1 < X.card → ¬ProbabilityTheory.ShattersSet (Papers.arxiv_2402_16777.simpletSetFamily K m) ↑X`
  - `Papers.arxiv_2402_16777.refute_lemma_mixingtime`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2402_16777.refute_lemma_mixingtime : ∀ {m : ℕ}, 3 ≤ m → ∀ {ε : ℝ}, 0 < ε → ε < 1 / 2 → ∀ (C : ℝ), ∃ n K, 3 ≤ n ∧ K.oneSkeleton.Connected ∧ ∀ [inst : DecidableRel K.oneSkeleton.Adj], C * Real.log ↑n * ↑K.oneSkeleton.maxDegree * ↑K.oneSkeleton.diam ^ 2 < ↑((Papers.arxiv_2402_16777.simpletTransitionMatrix K m).mixingTime (Papers.arxiv_2402_16777.simpletUniformDist K m) ε)`
  - `Papers.arxiv_2402_16777.refute_lemma_mixingtime_quarter`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2402_16777.refute_lemma_mixingtime_quarter : ∀ {m : ℕ}, 3 ≤ m → ∀ (C : ℝ), ∃ n K, 3 ≤ n ∧ K.oneSkeleton.Connected ∧ ∀ [inst : DecidableRel K.oneSkeleton.Adj], C * Real.log ↑n * ↑K.oneSkeleton.maxDegree * ↑K.oneSkeleton.diam ^ 2 < ↑((Papers.arxiv_2402_16777.simpletTransitionMatrix K m).mixingTime (Papers.arxiv_2402_16777.simpletUniformDist K m) (1 / 4))`
  - `Papers.arxiv_2402_16777.refute_lemma_mixingtime_state_graph`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2402_16777.refute_lemma_mixingtime_state_graph : ∀ {m : ℕ}, 3 ≤ m → ∀ {ε : ℝ}, 0 < ε → ε < 1 / 2 → ∀ (C : ℝ), ∃ n K, 3 ≤ n ∧ K.oneSkeleton.Connected ∧ C * Real.log ↑(Fintype.card (Papers.arxiv_2402_16777.Simplet K m)) * ↑(Papers.arxiv_2402_16777.simpletGraph K m).maxDegree * ↑(Papers.arxiv_2402_16777.simpletGraph K m).diam ^ 2 < ↑((Papers.arxiv_2402_16777.simpletTransitionMatrix K m).mixingTime (Papers.arxiv_2402_16777.simpletUniformDist K m) ε)`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank 13. arXiv 2105.14964. Capacity region outer bound for the two-user perturbative nonlinear fiber optical channel. Group C or B1 row; journal status not looked up.

- Corpus: [formal-papers-2021](https://github.com/google-deepmind/formal-papers-2021/tree/004978f6) at `004978f6`, `arxiv/2105.14964/`
- `Papers/arxiv_2105_14964/Theorem1Refutation.lean` SHA-256 `8259302107457a17a38d115abf6a82dd6088ecce1c4a154aa647e2bea57fefdc`; gh SHA `8259302107457a17a38d115abf6a82dd6088ecce1c4a154aa647e2bea57fefdc` (match).
- Closure: 69 modules, 0 failures. Build 282 s, probe 13 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2105_14964.not_forall_capacityRegion_subset_outerBoundRegion`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2105_14964.not_forall_capacityRegion_subset_outerBoundRegion : ¬∀ (g_x g_w : ℂ) (P₁ P₂ σ : ℝ), g_x ≠ 0 → g_w ≠ 0 → 0 < P₁ → 0 < P₂ → 0 < σ → Papers.arxiv_2105_14964.capacityRegion g_x g_w P₁ P₂ σ ⊆ Papers.arxiv_2105_14964.outerBoundRegion g_x g_w P₁ P₂ σ`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

---

## Rank 22. arXiv 2110.02415. Exponentially sized pointsets with angles less than 61 degrees. Group C or B1 row; journal status not looked up.

- Corpus: [formal-papers-2021](https://github.com/google-deepmind/formal-papers-2021/tree/004978f6) at `004978f6`, `arxiv/2110.02415/`
- `Papers/arxiv_2110_02415/HypercubeEmbedding.lean` SHA-256 `056216e9fbb3784d9422ac6428e6d15f94e95265ff9a69d30f5789e4731cf952`; gh SHA `056216e9fbb3784d9422ac6428e6d15f94e95265ff9a69d30f5789e4731cf952` (match).
- `Papers/arxiv_2110_02415/HypergraphConstruction.lean` SHA-256 `f895ea11fefa3c38e8b7f0a5f64e4e822c5d1495a615df2c83d4840f86925c2e`; gh SHA `f895ea11fefa3c38e8b7f0a5f64e4e822c5d1495a615df2c83d4840f86925c2e` (match).
- `Papers/arxiv_2110_02415/SmallCUpperBound.lean` SHA-256 `7f50b3dec21307388a62f902729cb7c943b034555048115a5453bcb0917d48f3`; gh SHA `7f50b3dec21307388a62f902729cb7c943b034555048115a5453bcb0917d48f3` (match).
- `Papers/arxiv_2110_02415/UpperBound.lean` SHA-256 `1e1bf15d25594ec1d14fc22dc4133360e4b6a297545a49f4f41ae79a83fc2557`; gh SHA `1e1bf15d25594ec1d14fc22dc4133360e4b6a297545a49f4f41ae79a83fc2557` (match).
- Closure: 287 modules, 0 failures. Build 1656 s, probe 22 s, exit 0.
- Theorems (the `#check` text, whitespace collapsed; `∃`-form theorems are the counterexample statements):
  - `Papers.arxiv_2110_02415.not_dist_lt_dist_of_isosceles_segment_at_endpoints`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2110_02415.not_dist_lt_dist_of_isosceles_segment_at_endpoints : ∃ A B C M N, ¬Collinear ℝ {A, B, C} ∧ dist A C = dist B C ∧ M ∈ segment ℝ A C ∧ N ∈ segment ℝ B C ∧ dist A C < dist M N ∧ ¬dist M N < dist A B`
  - `Papers.arxiv_2110_02415.not_eventually_exists_hypergraphBound_ge_small_c`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2110_02415.not_eventually_exists_hypergraphBound_ge_small_c : ¬∀ᶠ (d : ℕ) in Filter.atTop, ∃ k, 1 ≤ k ∧ (1 + (Real.log 5 - 8 / 5 - 1 / 1000) * (1 / 100)) ^ d ≤ Papers.arxiv_2110_02415.hypergraphBound d k (1 / 100)`
  - `Papers.arxiv_2110_02415.not_eventually_exists_hypergraphBound_ge_unbounded_delta`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2110_02415.not_eventually_exists_hypergraphBound_ge_unbounded_delta : ¬∀ᶠ (d : ℕ) in Filter.atTop, ∃ k, 1 ≤ k ∧ (1 + (Real.log 5 - 8 / 5 - 10) * (1 / 2)) ^ d ≤ Papers.arxiv_2110_02415.hypergraphBound d k (1 / 2)`
  - `Papers.arxiv_2110_02415.not_eventually_linear_growth_small_c`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2110_02415.not_eventually_linear_growth_small_c : ¬∃ κ > 0, ∃ ε₀ > 0, ∀ c ∈ Set.Ioo 0 ε₀, ∀ᶠ (d : ℕ) in Filter.atTop, (1 + κ * c) ^ d ≤ ↑(Papers.arxiv_2110_02415.maxAngleCard (Real.pi / 3 + c) d)`
  - `Papers.arxiv_2110_02415.not_eventually_strictMaxAngleCard_gt_small_c_and_small_delta`: axioms `[propext, Classical.choice, Quot.sound]`
    `@Papers.arxiv_2110_02415.not_eventually_strictMaxAngleCard_gt_small_c_and_small_delta : ∀ {ε₀ : ℝ}, 0 < ε₀ → ¬∀ c ∈ Set.Ioo 0 ε₀, ∀ δ ∈ Set.Ioo 0 94e-4, ∀ᶠ (d : ℕ) in Filter.atTop, (1 + (94e-4 - δ) * c) ^ d < ↑(Papers.arxiv_2110_02415.strictMaxAngleCard (Real.pi / 3 + c) d)`
  - `Papers.arxiv_2110_02415.not_eventually_strictMaxAngleCard_gt_unbounded_delta`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2110_02415.not_eventually_strictMaxAngleCard_gt_unbounded_delta : ¬∀ c ∈ Set.Ioo 0 1, ∀ δ > 0, ∀ᶠ (d : ℕ) in Filter.atTop, (1 + (94e-4 - δ) * c) ^ d < ↑(Papers.arxiv_2110_02415.strictMaxAngleCard (Real.pi / 3 + c) d)`
  - `Papers.arxiv_2110_02415.not_eventually_strict_linear_growth_small_c`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2110_02415.not_eventually_strict_linear_growth_small_c : ¬∃ κ > 0, ∃ ε₀ > 0, ∀ c ∈ Set.Ioo 0 ε₀, ∀ᶠ (d : ℕ) in Filter.atTop, (1 + κ * c) ^ d ≤ ↑(Papers.arxiv_2110_02415.strictMaxAngleCard (Real.pi / 3 + c) d)`
  - `Papers.arxiv_2110_02415.not_isMaxAngleLt_hypercubePointSet_half`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2110_02415.not_isMaxAngleLt_hypercubePointSet_half : ∃ G, G.edges.card = 3 ∧ (∀ ⦃F₁ : Finset (Fin 91)⦄, F₁ ∈ G.edges → ∀ ⦃F₂ : Finset (Fin 91)⦄, F₂ ∈ G.edges → F₁ ≠ F₂ → ↑(F₁ ∩ F₂).card < 1 / 2 * 45) ∧ ¬Papers.arxiv_2110_02415.IsMaxAngleLt (Real.pi / 3 + 1 / 2) ↑(Papers.arxiv_2110_02415.hypercubePointSet G)`
  - `Papers.arxiv_2110_02415.not_linearApprox_of_isEquivalent_and_id_div_tendsto_zero`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2110_02415.not_linearApprox_of_isEquivalent_and_id_div_tendsto_zero : ∃ f g, Asymptotics.IsEquivalent Filter.atTop f g ∧ Filter.Tendsto (fun d => ↑d / f d) Filter.atTop (nhds 0) ∧ Filter.Tendsto (fun d => ↑d / g d) Filter.atTop (nhds 0) ∧ ¬Papers.arxiv_2110_02415.LinearApprox f g`
  - `Papers.arxiv_2110_02415.not_theorem_exp_bounds_strict`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2110_02415.not_theorem_exp_bounds_strict : ¬∀ c ∈ Set.Ioo 0 1, ∀ δ > 0, ∃ D ≥ 2, ∀ d ≥ D, (1 + (94e-4 - δ) * c) ^ d < ↑(Papers.arxiv_2110_02415.strictMaxAngleCard (Real.pi / 3 + c) d)`
  - `Papers.arxiv_2110_02415.not_theorem_exp_bounds_weak`: axioms `[propext, Classical.choice, Quot.sound]`
    `Papers.arxiv_2110_02415.not_theorem_exp_bounds_weak : ¬∀ c ∈ Set.Ioo 0 1, ∀ δ > 0, ∃ D ≥ 2, ∀ d ≥ D, (1 + (94e-4 - δ) * c) ^ d < ↑(Papers.arxiv_2110_02415.maxAngleCard (Real.pi / 3 + c) d)`
- Not covered here: the comparison with the paper's sentence (`../fidelity/`), the journal version and prior notice, and the independent-check script (`../scripts/`).

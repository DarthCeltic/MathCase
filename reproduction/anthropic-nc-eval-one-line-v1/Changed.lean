import Nc.LowDegree

-- The reference and the proof term are identical; only the point 1 → 0 changes.
universe uF uVar
theorem MathCase_exact :
    ∀ {F : Type uF} [Field F] {σ : Type uVar} (u : σ → F) (p : MvPolynomial σ F),
      (Nc.line u p).eval 0 = MvPolynomial.eval u p :=
  @Nc.eval_one_line

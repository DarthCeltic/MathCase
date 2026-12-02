import Nc.LowDegree

-- Check the existing named declaration against the independently written type.
universe uF uVar
theorem MathCase_exact :
    ∀ {F : Type uF} [Field F] {σ : Type uVar} (u : σ → F) (p : MvPolynomial σ F),
      (Nc.line u p).eval 1 = MvPolynomial.eval u p :=
  @Nc.eval_one_line

#print axioms Nc.eval_one_line
#print axioms MathCase_exact

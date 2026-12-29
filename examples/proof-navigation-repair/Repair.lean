import Std

-- One missing hypothesis invalidates the generalization.
theorem positive_divisor_fails :
    ¬ (∀ p n : Nat, 0 < p → p ∣ n ^ 2 → p ∣ n) := by
  intro alleged
  exact (by decide : ¬ (4 : Nat) ∣ 2) (alleged 4 2 (by decide) (by decide))

namespace MathCaseInfiniteDescent

-- A narrower replacement. The downstream proof needs only the divisor 2.
theorem two_dvd_square_implies_two_dvd (n : Nat) (h : 2 ∣ n ^ 2) : 2 ∣ n := by
  rw [Nat.dvd_iff_mod_eq_zero, Nat.pow_two, Nat.mul_mod] at h
  rw [Nat.dvd_iff_mod_eq_zero]
  have alt : n % 2 = 0 ∨ n % 2 = 1 := by omega
  rcases alt with h0 | h1
  · exact h0
  · rw [h1] at h
    contradiction

/-- After substituting p = 2k, the equation forces q^2 = 2k^2. -/
theorem cancel_even_numerator (k q : Nat)
    (h : 2 * (k * (2 * k)) = 2 * q ^ 2) : q ^ 2 = 2 * k ^ 2 := by
  have hcancel : k * (2 * k) = q ^ 2 :=
    Nat.mul_left_cancel (by decide : 0 < (2 : Nat)) h
  calc
    q ^ 2 = k * (2 * k) := hcancel.symm
    _ = 2 * k ^ 2 := by
      rw [Nat.pow_two]
      calc
        k * (2 * k) = (k * 2) * k := by rw [← Nat.mul_assoc]
        _ = (2 * k) * k := by rw [Nat.mul_comm k 2]
        _ = 2 * (k * k) := by rw [Nat.mul_assoc]

/-- A positive integer square equation p^2 = 2q^2 has no solutions.

The proof descends from (p,q) to (p/2,q/2), contradicting strong induction
on p. No coprimality hypothesis is needed. -/
theorem no_positive_integer_pair :
    ∀ p q : Nat, 0 < p → 0 < q → p ^ 2 = 2 * q ^ 2 → False := by
  intro p
  induction p using Nat.strongRecOn with
  | ind p ih =>
      intro q hp hq h
      have hpSquareEven : 2 ∣ p ^ 2 := ⟨q ^ 2, h⟩
      have hpEven : 2 ∣ p := two_dvd_square_implies_two_dvd p hpSquareEven
      obtain ⟨k, hpk⟩ := hpEven
      have hSubstituted : 2 * (k * (2 * k)) = 2 * q ^ 2 := by
        calc
          2 * (k * (2 * k)) = (2 * k) * (2 * k) := by rw [← Nat.mul_assoc]
          _ = p ^ 2 := by rw [hpk, Nat.pow_two]
          _ = 2 * q ^ 2 := h
      have hqSquare : q ^ 2 = 2 * k ^ 2 := cancel_even_numerator k q hSubstituted
      have hqSquareEven : 2 ∣ q ^ 2 := ⟨k ^ 2, hqSquare⟩
      have hqEven : 2 ∣ q := two_dvd_square_implies_two_dvd q hqSquareEven
      obtain ⟨l, hql⟩ := hqEven
      have hqSquareRewritten : (2 * l) ^ 2 = 2 * k ^ 2 := by
        simpa [hql] using hqSquare
      have hdouble : 2 * (2 * l ^ 2) = 2 * k ^ 2 := by
        calc
          2 * (2 * l ^ 2) = (2 * l) ^ 2 := by simp only [Nat.pow_two]; ac_rfl
          _ = 2 * k ^ 2 := hqSquareRewritten
      have hkSquare : k ^ 2 = 2 * l ^ 2 :=
        (Nat.mul_left_cancel (by decide : 0 < (2 : Nat)) hdouble).symm
      have hkPos : 0 < k := by omega
      have hlPos : 0 < l := by omega
      have hkLtP : k < p := by omega
      exact ih k hkLtP l hkPos hlPos hkSquare

/-- The natural-number square equation n^2 = 2 is impossible. -/
theorem no_natural_square_root_two (n : Nat) (h : n ^ 2 = 2) : False := by
  have hnPos : 0 < n := Nat.pos_of_ne_zero (by
    intro hn
    rw [hn] at h
    simp at h)
  have honePos : 0 < (1 : Nat) := by decide
  have hpair : n ^ 2 = 2 * 1 ^ 2 := by simpa using h
  exact no_positive_integer_pair n 1 hnPos honePos hpair


end MathCaseInfiniteDescent

#print axioms positive_divisor_fails
#print axioms MathCaseInfiniteDescent.two_dvd_square_implies_two_dvd
#print axioms MathCaseInfiniteDescent.cancel_even_numerator
#print axioms MathCaseInfiniteDescent.no_positive_integer_pair
#print axioms MathCaseInfiniteDescent.no_natural_square_root_two

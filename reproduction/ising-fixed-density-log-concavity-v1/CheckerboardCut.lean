import Lean

namespace MathCase.Ising

def disagree (left right : Bool) : Nat :=
  if left == right then 0 else 1

theorem checkerboard_edge_complement (leftFlip rightFlip : Bool) :
    disagree (!leftFlip) rightFlip + disagree leftFlip rightFlip = 1 := by
  cases leftFlip <;> cases rightFlip <;> decide

def newBoundary : List (Bool × Bool) → Nat
  | [] => 0
  | (leftFlip, rightFlip) :: tail =>
      disagree (!leftFlip) rightFlip + newBoundary tail

def changeBoundary : List (Bool × Bool) → Nat
  | [] => 0
  | (leftFlip, rightFlip) :: tail =>
      disagree leftFlip rightFlip + changeBoundary tail

theorem checkerboard_deficit (edges : List (Bool × Bool)) :
    newBoundary edges + changeBoundary edges = edges.length := by
  induction edges with
  | nil => decide
  | cons edge tail inductionHypothesis =>
      rcases edge with ⟨leftFlip, rightFlip⟩
      have localIdentity := checkerboard_edge_complement leftFlip rightFlip
      simp only [newBoundary, changeBoundary, List.length_cons]
      omega

theorem positive_bin_violation
    (n a b c : Nat)
    (large : 36 ≤ n)
    (first : 2 * a = n * (n - 4))
    (middle : b = 32 * n)
    (last : 2 * n * (2 * n - 32) ≤ c) :
    b * b < a * c := by
  have lowerFirstScaled : 32 * n ≤ 2 * a := calc
    32 * n = n * 32 := Nat.mul_comm _ _
    _ ≤ n * (n - 4) := Nat.mul_le_mul_left n (by omega)
    _ = 2 * a := first.symm
  have lowerFirst : 16 * n ≤ a := by omega
  have lowerLast : 80 * n ≤ c := calc
    80 * n = (2 * n) * 40 := by
      change (2 * 40) * n = (2 * n) * 40
      ac_rfl
    _ ≤ (2 * n) * (2 * n - 32) := Nat.mul_le_mul_left (2 * n) (by omega)
    _ ≤ c := last
  have positiveSquare : 0 < n * n := Nat.mul_pos (by omega) (by omega)
  calc
    b * b = (32 * n) * (32 * n) := by rw [middle]
    _ = 1024 * (n * n) := by
      change (32 * n) * (32 * n) = (32 * 32) * (n * n)
      ac_rfl
    _ < 1280 * (n * n) := Nat.mul_lt_mul_of_pos_right (by decide) positiveSquare
    _ = (16 * n) * (80 * n) := by
      change (16 * 80) * (n * n) = (16 * n) * (80 * n)
      ac_rfl
    _ ≤ a * c := Nat.mul_le_mul lowerFirst lowerLast

#print axioms checkerboard_deficit
#print axioms positive_bin_violation

end MathCase.Ising

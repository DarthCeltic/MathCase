import Init

/-! Fixture module: a tiny Lean tree for the static parser tests. -/

namespace Mini

axiom open_claim : 1 = 1

def double (n : Nat) : Nat := n + n

/-- A comment with a decide word: decide sorry native_decide -/
theorem double_two : double 2 = 4 := by decide

theorem double_two_kernel : double 2 = 4 := by
  decide +kernel -- trailing comment mentioning sorry

private theorem hidden_helper : double 0 = 0 := rfl

inductive Color where
  | red
  | green

structure Pair where
  fst : Nat
  snd : Nat

def Color.next : Color → Color
  | .red => .green
  | .green => .red

theorem uses_axiom : 1 = 1 := open_claim

theorem bad_native : double 3 = 6 := by native_decide

theorem skipped_proof : double 1 = 2 := by sorry

theorem uses_hidden : double 0 = 0 := hidden_helper

instance : Inhabited Color := ⟨.red⟩

end Mini

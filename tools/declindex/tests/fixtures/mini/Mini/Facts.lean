import Mini.Basic

namespace Facts
open Mini

theorem next_next (c : Color) : c.next.next = c := by
  cases c <;> rfl

def next_eq (c : Color) : Color := Color.next c

mutual
  def evenQ : Nat → Bool
    | 0 => true
    | n + 1 => oddQ n
  def oddQ : Nat → Bool
    | 0 => false
    | n + 1 => evenQ n
end

theorem double_chain : double 2 = 4 := double_two

end Facts

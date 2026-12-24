import Lean

namespace Credit
def investment (d b : Nat) := min d b

theorem counterexample :
    ¬ (∀ d b c : Nat, b < c → investment d b < investment d c) := by
  intro h
  exact (by decide : ¬ (investment 5 6 < investment 5 7)) (h 5 6 7 (by decide))

theorem increase_iff (d b c : Nat) (h : b < c) :
    investment d b < investment d c ↔ b < d := by
  unfold investment
  omega
end Credit

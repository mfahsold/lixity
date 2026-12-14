import Std

/- p and a are fixed present and past counts outside recognized quotations.
   u and v bound extra cues of uncertain membership. The rectangle includes
   combinations that correlated span assignments may rule out. -/
namespace Context

def completion (p a u v x y : Nat) : Prop :=
  p ≤ x ∧ x ≤ p + u ∧ a ≤ y ∧ y ≤ a + v

def mixed (x y : Nat) : Prop :=
  2 ≤ x ∧ 2 ≤ y ∧ x + y ≤ 4 * min x y

def allMixed (p a u v : Nat) : Bool :=
  decide (2 ≤ p ∧ 2 ≤ a ∧ a + v ≤ 3 * p ∧ p + u ≤ 3 * a)

def someMixed (p a u v : Nat) : Bool :=
  decide (2 ≤ p + u ∧ 2 ≤ a + v ∧ a ≤ 3 * (p + u) ∧ p ≤ 3 * (a + v))

theorem all_mixed_iff (p a u v : Nat) :
    allMixed p a u v = true ↔ ∀ x y, completion p a u v x y → mixed x y := by
  simp only [allMixed, decide_eq_true_eq, completion, mixed]
  constructor
  · intro h x y bounds
    omega
  · intro h
    have left := h p (a + v) (by omega)
    have right := h (p + u) a (by omega)
    omega

theorem some_mixed_iff (p a u v : Nat) :
    someMixed p a u v = true ↔ ∃ x y, completion p a u v x y ∧ mixed x y := by
  simp only [someMixed, decide_eq_true_eq, completion, mixed]
  constructor
  · intro h
    -- Cap the larger upper bound at three times the smaller one.
    refine ⟨min (p + u) (3 * (a + v)), min (a + v) (3 * (p + u)), ?_⟩
    omega
  · rintro ⟨x, y, bounds, mix⟩
    omega

end Context

def main : IO Unit := do
  for p in [:8] do
    for a in [:8] do
      for u in [:8] do
        for v in [:8] do
          IO.println s!"{Context.allMixed p a u v} {Context.someMixed p a u v}"

import Std

/- Tense dominance for nonnegative cue counts. The counts, the neutral
   ceiling and the choice of a 3:2 boundary are inputs to this policy. -/
namespace Dominance

inductive Label where
  | neutral | present | past | mixed
  deriving DecidableEq

def classify (p a ceiling : Nat) : Label :=
  if p + a ≤ ceiling then .neutral
  else if 2 * p > 3 * a then .present
  else if 2 * a > 3 * p then .past
  else .mixed

def flip : Label → Label
  | .present => .past
  | .past => .present
  | other => other

theorem symmetry (p a ceiling : Nat) :
    classify a p ceiling = flip (classify p a ceiling) := by
  unfold classify
  (repeat' split) <;> first | rfl | omega

theorem over_three_fifths (p a ceiling : Nat) :
    (classify p a ceiling = .present ↔ ceiling < p + a ∧ 3 * (p + a) < 5 * p) ∧
    (classify p a ceiling = .past ↔ ceiling < p + a ∧ 3 * (p + a) < 5 * a) := by
  unfold classify
  (repeat' split) <;> simp <;> omega

theorem strict_boundary (n ceiling : Nat) (eligible : ceiling < 5 * n) :
    classify (3*n) (2*n) ceiling = .mixed ∧
    classify (3*n+1) (2*n) ceiling = .present ∧
    classify (2*n) (3*n) ceiling = .mixed ∧
    classify (2*n) (3*n+1) ceiling = .past := by
  unfold classify
  (repeat' first | apply And.intro | split) <;> first | rfl | omega

theorem scale_eligible (p a ceiling factor : Nat)
    (eligible : ceiling < p + a) (positive : 0 < factor) :
    classify (p * factor) (a * factor) ceiling = classify p a ceiling := by
  have enough := Nat.lt_of_lt_of_le eligible (Nat.le_mul_of_pos_right (p + a) positive)
  simp only [classify, ← Nat.add_mul, Nat.not_le.mpr enough, Nat.not_le.mpr eligible,
    if_false, ← Nat.mul_assoc, gt_iff_lt, Nat.mul_lt_mul_right positive]

-- The same default mixture predicate as in the stand-alone Review.lean.
def mixed (p a : Nat) : Bool :=
  decide (2 ≤ p ∧ 2 ≤ a ∧ p + a ≤ 4 * min p a)

-- A mixed dominance label and the default mixture flag have different floors.
theorem default_mixture_on_mixed (p a : Nat) (h : classify p a 1 = .mixed) :
    mixed p a = true ↔ 4 ≤ p + a := by
  simp only [mixed, decide_eq_true_eq]
  unfold classify at h
  (repeat' split at h) <;> first | contradiction | omega

-- A 3:1 ratio can both pass the mixture test and have a dominant tense.
theorem dominant_and_mixture (n : Nat) (h : 2 ≤ n) :
    classify (3*n) n 1 = .present ∧ mixed (3*n) n = true := by
  simp only [classify, mixed, decide_eq_true_eq]
  split <;> first | omega | split <;> simp <;> omega

def sensitive (p a : Nat) : Bool :=
  mixed p a && decide (min p a = 2 ∨ 4 * min p a < p + a + 3)

-- Remove one cue from a smaller bucket, or from either bucket in a tie.
-- This tests only the mixture predicate. A switch may still merit review.
theorem sensitive_iff_lost (p a : Nat) :
    sensitive p a = true ↔
      mixed p a = true ∧ (p ≤ a → mixed (p-1) a = false) ∧
        (a ≤ p → mixed p (a-1) = false) := by
  simp [sensitive, mixed]
  omega

def opposite : Label → Label → Bool
  | .present, .past | .past, .present => true
  | _, _ => false

def switches (p₁ a₁ p₂ a₂ ceiling minimum : Nat) : Bool :=
  opposite (classify p₁ a₁ ceiling) (classify p₂ a₂ ceiling) && decide (minimum ≤ max p₂ a₂)

theorem switch_symmetry (p₁ a₁ p₂ a₂ ceiling minimum : Nat) :
    switches a₁ p₁ a₂ p₂ ceiling minimum = switches p₁ a₁ p₂ a₂ ceiling minimum := by
  unfold switches
  rw [symmetry p₁, symmetry p₂, Nat.max_comm a₂]
  cases classify p₁ a₁ ceiling <;> cases classify p₂ a₂ ceiling <;> rfl

def code : Label → String
  | .neutral => "neutral"
  | .present => "present"
  | .past => "past"
  | .mixed => "mixed"

def emit (p a ceiling : Nat) : IO Unit := do
  IO.println s!"{code (classify p a ceiling)} {mixed p a} {sensitive p a}"

end Dominance

-- Cross-check both small counts and exact boundaries beyond floating-point range.
def main : IO Unit := do
  for ceiling in [0, 1, 2, 5] do
    for p in [:32] do
      for a in [:32] do
        Dominance.emit p a ceiling
  for n in [100, 2^53, 10^400] do
    for p in [3*n-3, 3*n-2, 3*n-1, 3*n, 3*n+1] do
      for a in [n, 2*n] do
        Dominance.emit p a 1
        Dominance.emit a p 1

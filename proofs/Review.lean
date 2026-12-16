import Std

/- Arithmetic specification of the default mixture and English priority rules.
   The input counts and linguistic annotations are assumptions. -/
namespace Review

def mixed (p a : Nat) : Bool :=
  decide (2 ≤ p ∧ 2 ≤ a ∧ p + a ≤ 4 * min p a)

theorem bucket_symmetry (p a : Nat) : mixed p a = mixed a p := by
  simp only [mixed, Nat.add_comm a p, Nat.min_comm a p, and_left_comm]

theorem minimum_support (p a : Nat) (h : mixed p a = true) : 4 ≤ p + a := by
  simp [mixed] at h
  omega

theorem quarter_boundary (n : Nat) (h : 2 ≤ n) :
    mixed n (3 * n) = true ∧ mixed n (3 * n + 1) = false := by
  simp [mixed]
  omega

def severity (sw mix : Bool) (minority : Nat) : Nat :=
  if sw ∧ mix ∧ minority ≥ 3 then 3
  else if (sw ∧ minority ≥ 2) ∨ (mix ∧ minority ≥ 3) then 2
  else if sw ∨ mix then 1
  else 0

theorem severity_range (sw mix : Bool) (n : Nat) :
    severity sw mix n ≤ 3 ∧ (severity sw mix n = 0 ↔ sw = false ∧ mix = false) := by
  cases sw <;> cases mix <;> simp [severity] <;> (repeat' split) <;> omega

theorem default_cut (sw mix : Bool) (n : Nat) :
    2 ≤ severity sw mix n ↔ (sw ∧ n ≥ 2) ∨ (mix ∧ n ≥ 3) := by
  cases sw <;> cases mix <;> simp [severity] <;> (repeat' split) <;> omega

def rank (raw supported : Nat) (reinforced : Bool) : Nat :=
  if raw = 0 then 0
  else max (if supported ≠ 0 ∧ reinforced then 2 else 1) (min raw supported)

theorem no_evidence (support : Nat) (extra : Bool) : rank 0 support extra = 0 := by
  simp [rank]

theorem no_support (raw : Nat) (extra : Bool) : rank raw 0 extra ≤ 1 := by
  unfold rank
  (repeat' first | split | apply And.intro) <;> omega

theorem score_bounds (raw support : Nat) (extra : Bool) (lo : 0 < raw) (hi : raw ≤ 3) :
    1 ≤ rank raw support extra ∧ rank raw support extra ≤ 3 := by
  unfold rank
  (repeat' first | split | apply And.intro) <;> omega

theorem top_requires_both (raw support : Nat) (extra : Bool) :
    3 ≤ rank raw support extra ↔ 3 ≤ raw ∧ 3 ≤ support := by
  unfold rank
  (repeat' first | split | apply And.intro) <;> omega

-- Reapplying unchanged context cannot promote or demote a reviewed score.
theorem rank_idempotent (raw support : Nat) (extra : Bool) :
    rank (rank raw support extra) support extra = rank raw support extra := by
  unfold rank
  (repeat' split) <;> omega

theorem monotone_support (raw a b : Nat) (extra : Bool) (h : a ≤ b) :
    rank raw a extra ≤ rank raw b extra := by
  cases extra <;> simp [rank] <;> (repeat' split) <;> omega

theorem monotone_raw (a b support : Nat) (extra : Bool) (h : a ≤ b) :
    rank a support extra ≤ rank b support extra := by
  unfold rank
  (repeat' split) <;> omega

-- Compare only the rank combiners. Support and reinforcement are fixed inputs.
def previousRank (raw support : Nat) (extra : Bool) : Nat :=
  if raw = 0 then 0
  else if raw = 1 ∧ support ≠ 0 ∧ extra then 2
  else max 1 (min raw support)

theorem rank_change (raw support : Nat) (extra : Bool) :
    rank raw support extra =
      previousRank raw support extra + (if 2 ≤ raw ∧ support = 1 ∧ extra then 1 else 0) := by
  cases extra <;> simp [rank, previousRank] <;> (repeat' split) <;> omega

-- Among nondecreasing scores that retain or raise every old priority,
-- the new score is pointwise least. A higher score is never necessary.
theorem least_monotone_majorant (support : Nat) (extra : Bool) (f : Nat → Nat)
    (mono : ∀ a b, a ≤ b → f a ≤ f b)
    (retain : ∀ a, previousRank a support extra ≤ f a) (raw : Nat) :
    rank raw support extra ≤ f raw := by
  rw [rank_change]
  split
  · next h =>
      have lower := Nat.le_trans (retain 1) (mono 1 raw (by omega))
      obtain ⟨le, rfl, rfl⟩ := h
      simp [previousRank, show raw ≠ 0 by omega, show raw ≠ 1 by omega] at lower ⊢
      omega
  · exact retain raw

/- One-based order statistics for a fixed chapter of n eligible paragraphs.
   If z observations are zero then z deviations from a zero median vanish,
   each of those z rows has z zero distances including self, and there are
   at least z choose 2 zero pairwise distances excluding self. -/
def pairs (n : Nat) := n * (n - 1) / 2
def near (n z : Nat) := decide (z = n / 2)

theorem one_more_zero (n z : Nat) (hn : 3 ≤ n) (h : near n z = true) :
    z < n ∧ 2 * z ≤ n ∧ n < 2 * (z + 1) := by
  simp [near] at h
  omega

theorem zero_ranks (n z : Nat) (h : n < 2 * z) :
    n / 2 + 1 ≤ z ∧ (n + 1) / 2 ≤ z ∧ pairs (n / 2 + 1) ≤ pairs z := by
  have high : n / 2 + 1 ≤ z := by omega
  refine ⟨high, by omega, ?_⟩
  exact Nat.div_le_div_right (Nat.mul_le_mul high (Nat.sub_le_sub_right high 1))

end Review

-- Cross-check executable cases against Python in tests/test_review_proofs.py.
def main : IO Unit := do
  for p in [:32] do
    for a in [:32] do
      IO.println s!"{Review.mixed p a} {Review.near p a}"
  for sw in [false, true] do
    for mix in [false, true] do
      for minority in [:32] do
        IO.println (Review.severity sw mix minority)
  for raw in [:4] do
    for support in [:4] do
      for extra in [false, true] do
        IO.println (Review.rank raw support extra)

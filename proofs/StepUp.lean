import Std

/- Arithmetic of the BH/BY step-up rules. The input probabilities are
   assumed to be valid numbers in nondecreasing order. No distributional model
   or calibration of the manuscript measurements is assumed here. -/
namespace StepUp

local instance : Std.Associative (α := Rat) (· * ·) := ⟨Rat.mul_assoc⟩
local instance : Std.Commutative (α := Rat) (· * ·) := ⟨Rat.mul_comm⟩

theorem scale {x y : Rat} {d : Nat} (hd : 0 < d) :
    x ≤ y ↔ x * d ≤ y * d :=
  ⟨fun h => Rat.mul_le_mul_of_nonneg_right h Rat.natCast_nonneg,
   fun h => Rat.le_of_mul_le_mul_right h (Rat.natCast_pos.mpr hd)⟩

-- p = a/b, q = u/v and correction = c/d. Equality passes the cutoff.
theorem exact_cutoff (a b u v c d m k : Nat) (hb : 0 < b) (hv : 0 < v) (hd : 0 < d) :
    (a : Rat) / b * m * (c / (d : Rat)) ≤ (u : Rat) / v * k ↔
    a * m * v * c ≤ u * k * b * d := by
  have left : (a : Rat) / b * m * (c / (d : Rat)) * b * v * d =
      (a : Rat) / b * b * m * v * (c / (d : Rat) * d) := by ac_rfl
  have right : (u : Rat) / v * k * b * v * d = (u : Rat) / v * v * k * b * d := by ac_rfl
  rw [scale hb, scale hv, scale hd, left, right,
      Rat.div_mul_cancel (Rat.ne_of_gt (Rat.natCast_pos.mpr hb)),
      Rat.div_mul_cancel (Rat.ne_of_gt (Rat.natCast_pos.mpr hd)),
      Rat.div_mul_cancel (Rat.ne_of_gt (Rat.natCast_pos.mpr hv)),
      ← Rat.natCast_le_natCast]
  simp only [Rat.natCast_mul]

def harmonic : Nat → Rat
  | 0 => 0
  | n + 1 => harmonic n + 1 / ((n + 1 : Nat) : Rat)

def lower (d : Nat) : Nat → Nat
  | 0 => 0
  | n + 1 => lower d n + d / (n + 1)

theorem add_le {a b c d : Rat} (h : a ≤ b) (g : c ≤ d) : a + c ≤ b + d :=
  Rat.le_trans (Rat.add_le_add_right.mpr h) (Rat.add_le_add_left.mpr g)

-- Each floor underestimates its scaled reciprocal by at most one unit.
theorem harmonic_bounds (d m : Nat) :
    (lower d m : Rat) ≤ harmonic m * d ∧ harmonic m * d ≤ ((lower d m + m : Nat) : Rat) := by
  induction m with
  | zero => simp [harmonic, lower, Rat.le_refl]
  | succ n ih =>
    have hn : 0 < n + 1 := Nat.succ_pos _
    have term : 1 / ((n + 1 : Nat) : Rat) * d * ((n + 1 : Nat) : Rat) = d := by
      rw [Rat.mul_assoc, Rat.mul_comm (d : Rat), ← Rat.mul_assoc,
          Rat.div_mul_cancel (Rat.ne_of_gt (Rat.natCast_pos.mpr hn)), Rat.one_mul]
    have lo : ((d / (n + 1) : Nat) : Rat) ≤ 1 / ((n + 1 : Nat) : Rat) * d := by
      rw [scale hn, term, ← Rat.natCast_mul, Rat.natCast_le_natCast]
      exact Nat.div_mul_le_self d _
    have hi : 1 / ((n + 1 : Nat) : Rat) * d ≤ ((d / (n + 1) + 1 : Nat) : Rat) := by
      rw [scale hn, term, ← Rat.natCast_mul, Rat.natCast_le_natCast, Nat.mul_comm]
      exact Nat.le_of_lt (Nat.lt_mul_div_succ d hn)
    rw [harmonic, lower, Rat.add_mul]
    constructor
    · rw [Rat.natCast_add]
      exact add_le ih.1 lo
    · rw [show lower d n + d / (n + 1) + (n + 1) =
            lower d n + n + (d / (n + 1) + 1) by omega, Rat.natCast_add (lower d n + n)]
      exact add_le ih.2 hi

def bounded (a b d m : Nat) : Bool :=
  if a * lower d m > b * d then false
  else if a * (lower d m + m) > b * d then decide ((a : Rat) * harmonic m ≤ b)
  else true

theorem bounded_correct (a b d m : Nat) (hd : 0 < d) :
    bounded a b d m = true ↔ (a : Rat) * harmonic m ≤ b := by
  have bounds := harmonic_bounds d m
  have lo := Rat.mul_le_mul_of_nonneg_left bounds.1 (Rat.natCast_nonneg (a := a))
  have hi := Rat.mul_le_mul_of_nonneg_left bounds.2 (Rat.natCast_nonneg (a := a))
  rw [← Rat.natCast_mul, ← Rat.mul_assoc] at lo
  rw [← Rat.natCast_mul, ← Rat.mul_assoc] at hi
  unfold bounded
  split
  · next h =>
      refine ⟨by intro; contradiction, fun pass => ?_⟩
      have bad := Rat.le_trans lo ((scale hd).mp pass)
      rw [← Rat.natCast_mul, Rat.natCast_le_natCast] at bad
      omega
  · split
    · simp
    · next h =>
        refine ⟨fun _ => (scale hd).mpr (Rat.le_trans hi ?_), fun _ => rfl⟩
        rw [← Rat.natCast_mul, Rat.natCast_le_natCast]
        omega

-- Zero denotes an empty selection. Passing ranks need not be consecutive.
def largest (ok : Nat → Bool) : Nat → Nat
  | 0 => 0
  | n + 1 => if ok (n + 1) then n + 1 else largest ok n

theorem in_prefix (ok : Nat → Bool) (m k : Nat) (hk : 0 < k) :
    k ≤ largest ok m ↔ ∃ j, k ≤ j ∧ j ≤ m ∧ ok j = true := by
  induction m with
  | zero => simp [largest]; omega
  | succ n ih =>
    rw [largest]
    split
    · next h =>
        refine ⟨fun g => ⟨n + 1, g, Nat.le_refl _, h⟩, ?_⟩
        rintro ⟨j, hj, hjn, _⟩
        omega
    · next h =>
        rw [ih]
        constructor
        · rintro ⟨j, hj, hjn, pass⟩
          exact ⟨j, hj, by omega, pass⟩
        · rintro ⟨j, hj, hjn, pass⟩
          have : j ≠ n + 1 := by intro e; subst j; contradiction
          exact ⟨j, hj, by omega, pass⟩

def passes (useBY : Bool) (m a b : Nat) : Bool :=
  if useBY then bounded a b (2^128) m else decide (a ≤ b)

theorem passes_iff (useBY : Bool) (m a b : Nat) :
    passes useBY m a b = true ↔ (a : Rat) * (if useBY then harmonic m else 1) ≤ b := by
  cases useBY
  · simp [passes, Rat.natCast_le_natCast]
  · simp only [passes, if_true, bounded_correct _ _ _ _ (by decide : 0 < 2^128)]

theorem relaxed (useBY : Bool) (m a b c : Nat) (h : b ≤ c) :
    passes useBY m a b = true → passes useBY m a c = true := by
  rw [passes_iff, passes_iff]
  exact fun g => Rat.le_trans g (Rat.natCast_le_natCast.mpr h)

-- p and q here are numerators in common units.
def select (useBY : Bool) (p : Nat → Nat) (q m : Nat) : Nat :=
  largest (fun k => passes useBY m (p k * m) (q * k)) m

theorem monotone_level (useBY : Bool) (p : Nat → Nat) (q r m : Nat) (h : q ≤ r) :
    select useBY p q m ≤ select useBY p r m := by
  by_cases pos : 0 < select useBY p q m
  · obtain ⟨j, hj, hm, pass⟩ := (in_prefix _ _ _ pos).mp (Nat.le_refl (select useBY p q m))
    exact (in_prefix _ _ _ pos).mpr ⟨j, hj, hm, relaxed _ _ _ _ _ (Nat.mul_le_mul_right j h) pass⟩
  · omega

theorem harmonic_ge_one (m : Nat) (hm : 0 < m) : 1 ≤ harmonic m := by
  have floor : 1 ≤ lower 1 m := by
    induction m with
    | zero => omega
    | succ n ih =>
      by_cases h : n = 0
      · subst n; decide
      · exact Nat.le_trans (ih (by omega)) (Nat.le_add_right _ _)
  have bound := Rat.le_trans (Rat.natCast_le_natCast.mpr floor) (harmonic_bounds 1 m).1
  simpa only [Rat.natCast_ofNat, Rat.mul_one] using bound

theorem by_inside_bh (p : Nat → Nat) (q m : Nat) :
    select true p q m ≤ select false p q m := by
  by_cases pos : 0 < select true p q m
  · obtain ⟨j, hj, hm, pass⟩ := (in_prefix _ _ _ pos).mp (Nat.le_refl (select true p q m))
    have correction := harmonic_ge_one m (by omega)
    refine (in_prefix _ _ _ pos).mpr ⟨j, hj, hm, ?_⟩
    exact (passes_iff false _ _ _).mpr (Rat.le_trans
      (Rat.mul_le_mul_of_nonneg_left correction Rat.natCast_nonneg)
      ((passes_iff true _ _ _).mp pass))
  · omega

theorem no_split_ties (useBY : Bool) (p : Nat → Nat) (q m i j : Nat)
    (hi : 0 < i) (cut : i = select useBY p q m) (hij : i ≤ j) (hj : j ≤ m)
    (tie : p i = p j) : j = i := by
  obtain ⟨l, hil, hl, pass⟩ := (in_prefix _ _ _ hi).mp (Nat.le_of_eq cut)
  have maximal : l ≤ select useBY p q m :=
    (in_prefix _ _ _ (Nat.lt_of_lt_of_le hi hil)).mpr ⟨l, Nat.le_refl _, hl, pass⟩
  have : l = i := by omega
  subst l
  change passes useBY m (p i * m) (q * i) = true at pass
  rw [tie] at pass
  have selected : j ≤ select useBY p q m :=
    (in_prefix _ _ _ (Nat.lt_of_lt_of_le hi hij)).mpr
      ⟨j, Nat.le_refl _, hj, relaxed _ _ _ _ _ (Nat.mul_le_mul_left q hij) pass⟩
  omega

end StepUp

def emit (p : Nat → Nat) (q m : Nat) : IO Unit :=
  IO.println s!"{StepUp.select false p q m} {StepUp.select true p q m}"

def main : IO Unit := do
  for m in [:17] do
    for offset in [:5] do
      for q in [:17] do
        let p := fun k : Nat => (k + offset) / 3
        emit p q m
  -- The binary64 representation of 0.05 in units of 2^(-57), and its neighbours.
  for a in [7205759403792793, 7205759403792794, 7205759403792795] do
    emit (fun _ => a) 7205759403792794 43
  -- The middle case hits the exact BY cutoff 6 * (11/6) = 11.
  for a in [5, 6, 7] do
    emit (fun _ => a) 11 3

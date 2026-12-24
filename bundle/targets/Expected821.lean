/-
Fibre and main statement adapted from FormalConjectures/ErdosProblems/821.lean,
revision 5f2098d5aa4410777edbbc2d49b5b8671eec7835, copyright 2026 The Formal
Conjectures Authors. See LICENSE-Apache-2.0.
The additional supply statement is Theorem 1.2 in OpenAI's paper.
The shifted-prime definition and statement adapt Erdos821/Supply.lean
by Yao Xu, copyright 2026, Apache-2.0. See NOTICE-XU.
-/
import Mathlib.Data.Nat.Totient
import Mathlib.Data.Set.Card
import Mathlib.Analysis.SpecialFunctions.Pow.Real
import Mathlib.Order.Interval.Finset.Nat

set_option autoImplicit false
namespace Expected
open Filter

noncomputable def fibre (n : ℕ) : ℕ := {m : ℕ | Nat.totient m = n}.ncard

def target : Prop :=
  ∀ ε > (0 : ℝ), { n : ℕ | (fibre n : ℝ) > (n : ℝ) ^ (1 - ε) }.Infinite

def witnesses (ε : ℝ) (B : ℕ) : Prop :=
  ∃ n : ℕ, B < n ∧ ∃ S : Finset ℕ, (S.card : ℝ) > (n : ℝ) ^ (1 - ε) ∧
    ∀ m : ℕ, m ∈ S ↔ 0 < m ∧ Nat.totient m = n

def transfer : Prop :=
  ∀ ε : ℝ, {n : ℕ | (fibre n : ℝ) > (n : ℝ) ^ (1 - ε)}.Infinite →
    ∀ B : ℕ, witnesses ε B

def positive : Prop := ∀ ε : ℝ, 0 < ε → ∀ B : ℕ, witnesses ε B

open scoped Classical in
noncomputable def shifted (δ x : ℝ) : Finset ℕ :=
  (Finset.Ioc ⌊2 * x⌋₊ ⌊5 * x⌋₊).filter fun p =>
    p.Prime ∧ ∀ q : ℕ, q.Prime → q ∣ p - 1 → (q : ℝ) ≤ x ^ δ

def supply : Prop :=
  ∀ δ : ℝ, 0 < δ → δ < 1 / 4 → ∀ σ : ℝ, 0 < σ →
    ∀ᶠ x : ℝ in atTop, x ^ (1 - σ) ≤ ((shifted δ x).card : ℝ)

end Expected

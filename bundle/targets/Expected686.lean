/-
The two catalogue questions are adapted from Formal Conjectures, revisions
d4399c9755950c03b62b547218037120d8d73865 and 5f2098d5aa4410777edbbc2d49b5b8671eec7835.
Copyright 2025 The Formal Conjectures Authors. See LICENSE-Apache-2.0.
These definitions are fresh propositions, with no imported project constants.
-/
import Batteries.Util.ExtendedBinder
import Mathlib.Algebra.BigOperators.Intervals
import Mathlib.Algebra.Group.Even
import Mathlib.Data.Rat.Cast.Order
import Mathlib.Order.Interval.Finset.Nat
import Mathlib.Data.Nat.Prime.Defs
import Mathlib.Data.Nat.Factorial.Basic

set_option autoImplicit false
namespace Expected

abbrev oldMain : Prop :=
  ∀ N ≥ (2 : ℕ), ∃ᵉ (k ≥ 2) (n : ℕ) (m ≥ n + k),
    (N : ℚ) = (∏ i ∈ Finset.Icc 1 k, (m + i)) / (∏ i ∈ Finset.Icc 1 k, (n + i))

abbrev oldSquare : Prop :=
  ∀ N ≥ (2 : ℕ), IsSquare N → ∃ᵉ (k ≥ 2) (n : ℕ) (m ≥ n + k),
    (N : ℚ) = (∏ i ∈ Finset.Icc 1 k, (m + i)) / (∏ i ∈ Finset.Icc 1 k, (n + i))

abbrev newMain : Prop :=
  ∀ N ≥ (2 : ℕ), ∃ k ≥ 2, ∃ n : ℕ, ∃ m ≥ n + k,
    (N : ℚ) = (∏ i ∈ Finset.Icc 1 k, (m + i)) / (∏ i ∈ Finset.Icc 1 k, (n + i))

abbrev newSquare : Prop :=
  ∀ N ≥ (2 : ℕ), IsSquare N → ∃ k ≥ 2, ∃ n : ℕ, ∃ m ≥ n + k,
    (N : ℚ) = (∏ i ∈ Finset.Icc 1 k, (m + i)) / (∏ i ∈ Finset.Icc 1 k, (n + i))

def oldMainNo : Prop := ¬ oldMain
def oldSquareNo : Prop := ¬ oldSquare
def mainNo : Prop := ¬ newMain
def squareNo : Prop := ¬ newSquare
def sameMain : Prop := oldMain = newMain
def sameSquare : Prop := oldSquare = newSquare

/-- Two stronger results in ZeHua Lu's work. The representation is expanded. -/
def lengths : Prop :=
  ∃ K : ℕ, ∀ p : ℕ, p.Prime → ∀ t a b k : ℕ, K ≤ k →
    ¬ (2 ≤ k ∧ k ≤ a ∧ a + k ≤ b ∧ b.descFactorial k = p^t * a.descFactorial k)

def progression : Prop :=
  ∃ M : ℕ, 0 < M ∧ ∀ p : ℕ, p.Prime → ∀ r : ℕ, 0 < r →
    ¬ ∃ k ≥ 2, ∃ n : ℕ, ∃ m ≥ n+k,
      ((p^(2*M*r) : ℕ):ℚ) =
        (∏ i ∈ Finset.Icc 1 k, (m+i)) / (∏ i ∈ Finset.Icc 1 k, (n+i))

/-- The project uses a structure for a representation. Keep the structure
    abstract here. Its constructor must have all four advertised arguments. -/
def lengthsFor (R : ℕ → ℕ → ℕ → ℕ → Prop) : Prop :=
  ∃ K : ℕ, ∀ p : ℕ, p.Prime → ∀ t a b k : ℕ, K ≤ k → ¬ R (p^t) a b k

/-- The recipient specializes this proof in the fresh kernel to the submitted
    type, constructor and large-length theorem. No sender-side adapter needed. -/
theorem expand (R : ℕ → ℕ → ℕ → ℕ → Prop)
    (build : ∀ {N a b k : ℕ}, 2 ≤ k → k ≤ a → a + k ≤ b →
      b.descFactorial k = N * a.descFactorial k → R N a b k)
    (input : lengthsFor R) : lengths := by
  obtain ⟨K, h⟩ := input
  refine ⟨K, ?_⟩
  rintro p hp t a b k hk ⟨h₁, h₂, h₃, h₄⟩
  exact h p hp t a b k hk (build h₁ h₂ h₃ h₄)

end Expected

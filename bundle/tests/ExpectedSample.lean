/- Five intermediate statements from ZeHua Lu’s BlockATG, DOI 10.5281/zenodo.25519038.
   Project abbreviations are written out in the recipient’s own language. -/
import Mathlib.Analysis.SpecialFunctions.Log.Basic
import Mathlib.Data.Nat.Choose.Bounds
import Mathlib.Data.Nat.Factorial.BigOperators
import Mathlib.Data.Nat.Factorization.Basic
import Mathlib.Data.Set.Card
import Mathlib.NumberTheory.Padics.PadicVal.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Positivity
import Mathlib.Tactic.Ring

namespace Expected
open Real

def block : Prop := ∀ {N a k : ℕ}, k ≤ a → N ∣ a.descFactorial k →
  a.descFactorial k = N * max 1 (a.descFactorial k / N)

def nearby : Prop := ∀ {a b k l t c d C : ℕ},
  (1 ≤ k ∧ 2*k ≤ a ∧ t ∣ a.choose k) → (1 ≤ l ∧ 2*l ≤ b ∧ t ∣ b.choose l) →
  k ≤ l → (a+l ≤ b ∨ b+k ≤ a) → 0 < c → 0 < d →
  c*a ≤ d*b + C*l → d*b ≤ c*a + C*l →
  t ≤ b^(l/2+1) * ((C+c+d)*l).factorial

def logBound : Prop := ∀ {x : ℕ}, 0 < x → 0 ≤ log (x : ℝ)

def gcdBound : Prop := ∀ {N a k b l : ℕ}, 1 ≤ l → k ≤ l → k ≤ a → l ≤ b →
  N ∣ a.descFactorial k → N ∣ b.descFactorial l →
  log N ≤ (l:ℝ) * log (2*l) + log ((a.choose k).gcd (b.choose l))

def blocks : Prop :=
  (∃ C : ℕ, 1 ≤ C ∧ ∀ N a k b l : ℕ, C ≤ k → k ≤ l → k ≤ a → l ≤ b →
    (a+l ≤ b ∨ b+k ≤ a) → N ∣ a.descFactorial k → N ∣ b.descFactorial l →
    log N ≤ (C:ℝ)*((l:ℝ)*log (2*l) + (log (a.descFactorial k:ℝ) - log N)
      + (log (b.descFactorial l:ℝ) - log N))) →
  (∃ C : ℕ, 1 ≤ C ∧ ∀ N a k b l : ℕ, C ≤ k → k ≤ l → k ≤ a → l ≤ b →
    (a+l ≤ b ∨ b+k ≤ a) → N ∣ a.descFactorial k → N ∣ b.descFactorial l →
    N^(2*C+1) ≤ ((2*l)^l * a.descFactorial k * b.descFactorial l)^C)

end Expected

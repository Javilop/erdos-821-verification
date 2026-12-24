/- A local type check for the schematic adapter, under an explicit hypothesis.
   It does not assert existence of a cutoff. -/
import Expected

set_option autoImplicit false
namespace TestShape

structure Witness (N a b k : ℕ) : Prop where
  lowerBound : 2 ≤ k
  firstBlock : k ≤ a
  disjoint : a + k ≤ b
  quotient : b.descFactorial k = N * a.descFactorial k

example (h : ∃ K : ℕ, ∀ p : ℕ, p.Prime → ∀ t a b k : ℕ, K ≤ k → ¬ Witness (p^t) a b k) :
    Expected.lengths := Expected.expand Witness (@Witness.mk) h

-- Verify the intended division operation, including the implicit casts.
example (N m n k : ℕ) :
    ((N : ℚ) = (∏ i ∈ Finset.Icc 1 k, (m+i)) / (∏ i ∈ Finset.Icc 1 k, (n+i))) =
    ((N : ℚ) = ((∏ i ∈ Finset.Icc 1 k, (m+i) : ℕ) : ℚ) /
              ((∏ i ∈ Finset.Icc 1 k, (n+i) : ℕ) : ℚ)) := rfl

example : Expected.oldMain = Expected.newMain := rfl
example : Expected.oldSquare = Expected.newSquare := rfl

end TestShape

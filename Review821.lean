import Erdos821.Theorem

/-
Catalogue statement copyright 2026 The Formal Conjectures Authors.
Licensed under Apache-2.0, see LICENSE-Apache-2.0.
The theorem is renamed and proved here using the cited upstream work.
-/

/-!
OpenAI's theorem on totient fibres, formalized by Yao Xu.
The catalogue statement is from the Formal Conjectures Authors, Apache 2.0.
The extra check extracts arbitrarily large positive targets with a finite set
of distinct, positive preimages, including the case of large real epsilon.
-/

namespace Review821

open Erdos821

theorem explicit_of_infinite (ε : ℝ)
    (input : {n : ℕ | (g n : ℝ) > (n : ℝ) ^ (1 - ε)}.Infinite) (B : ℕ) :
    ∃ n : ℕ, B < n ∧ ∃ S : Finset ℕ, (S.card : ℝ) > (n : ℝ) ^ (1 - ε) ∧
      ∀ m : ℕ, m ∈ S ↔ 0 < m ∧ Nat.totient m = n := by
  classical
  obtain ⟨n, hn, large⟩ := input.exists_gt B
  have positive : 0 < n := (Nat.zero_le B).trans_lt large
  let P := {m : ℕ | Nat.totient m = n}
  have gt : (n : ℝ) ^ (1 - ε) < (P.ncard : ℝ) := hn
  have pos : (0 : ℝ) < (P.ncard : ℝ) :=
    (Real.rpow_pos_of_pos (by exact_mod_cast positive) _).trans gt
  have finite : P.Finite := Set.finite_of_ncard_ne_zero
    (Nat.ne_of_gt (show 0 < P.ncard by exact_mod_cast pos))
  refine ⟨n, large, finite.toFinset, ?_, ?_⟩
  · rw [Set.ncard_eq_toFinset_card P finite] at gt
    exact gt
  · intro m
    rw [Set.Finite.mem_toFinset]
    change Nat.totient m = n ↔ _
    refine ⟨fun h => ⟨Nat.pos_of_ne_zero ?_, h⟩, fun h => h.2⟩
    intro h0
    rw [h0, Nat.totient_zero] at h
    exact (Nat.ne_of_gt positive) h.symm

theorem target :
    ∀ ε > (0 : ℝ), { n : ℕ | (g n : ℝ) > (n : ℝ) ^ (1 - ε) }.Infinite :=
  Erdos821.erdos_821

theorem positive_witnesses (ε : ℝ) (hε : 0 < ε) (B : ℕ) :
    ∃ n : ℕ, B < n ∧ ∃ S : Finset ℕ, (S.card : ℝ) > (n : ℝ) ^ (1 - ε) ∧
      ∀ m : ℕ, m ∈ S ↔ 0 < m ∧ Nat.totient m = n :=
  explicit_of_infinite ε (target ε hε) B

end Review821

#print axioms Erdos821.Final.supply
#print axioms Erdos821.Final.statement
#print axioms Erdos821.erdos_821
#print axioms Review821.target
#print axioms Review821.explicit_of_infinite
#print axioms Review821.positive_witnesses

import Init
namespace Demo
universe u

inductive Tree (α : Type u) where
  | leaf : α → Tree α
  | pair : Tree α → Tree α → Tree α

def first {α : Type u} : Tree α → α
  | .leaf x => x
  | .pair a _ => first a

theorem first_pair {α : Type u} (x y : α) : first (.pair (.leaf x) (.leaf y)) = x := rfl
structure Box where
  item : Nat
def bump (b : Box) := let x := b.item; x + 1
theorem bump_succ (n : Nat) : bump ⟨n⟩ = n+1 := rfl

opaque token : Nat := 8
theorem identity (n : Nat) : n + 0 = n := by
  let t := token
  have h : first (.pair (.leaf n) (.leaf t)) = n := first_pair n t
  exact h
theorem more (n : Nat) : n + 1 = Nat.succ n := bump_succ n

theorem stringCase : "niño" = "niño" := rfl

mutual
  inductive Alpha where
    | atom
    | link : Beta → Alpha
  inductive Beta where
    | wrap : Alpha → Beta
end

def readAlpha : Alpha → Nat
  | .atom => 0
  | .link _ => 1

theorem linked (x : Beta) : readAlpha (.link x) = 1 := rfl
theorem mutualCase : 1 = (1 : Nat) := linked (.wrap .atom)

end Demo

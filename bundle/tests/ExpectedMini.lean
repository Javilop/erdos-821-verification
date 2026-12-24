import Init
namespace Expected
def first : Prop := ∀ n : Nat, n + 0 = n
def second : Prop := ∀ n : Nat, n + 1 = Nat.succ n
def third : Prop := "niño" = "niño"
def altered : Prop := ∀ n : Nat, n + 1 = n
def refute : Prop := False
def fourth : Prop := 1 = (1 : Nat)
def yes : Prop := True
end Expected

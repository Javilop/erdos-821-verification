/-
A small recipient-side proof checker for Lean 4.34.1.
Only Expected.olean (freshly built from the reviewer’s own source) and the
pinned library imports are opened. The packet supplies no module names.
-/
import Lean.CoreM
import Lean.Replay
import Lean.Util.FoldConsts

open Lean
set_option autoImplicit false

namespace VerifyPacket

def fail {α : Type} (s : String) : IO α := throw <| IO.userError s

/- Parser. Arrays hold only earlier nodes. Expression numbering starts over
   at every declaration. Name zero means anonymous and level zero means zero. -/
structure Cursor where
  data : ByteArray
  limit : Nat
  pos : Nat := 0
  names : Array Name := #[.anonymous]
  levels : Array Level := #[.zero]
  terms : Array Expr := #[]
  marked : ByteArray := {}
  refs : Std.HashSet Name := {}
  nodeCount : Nat := 0

abbrev ReadM := StateRefT Cursor IO

def nextByte : ReadM Nat := do
  let c ← get
  unless c.pos < c.limit do fail "truncated input"
  if h : c.pos < c.data.size then
    modify fun s => {s with pos := s.pos + 1}
    return (c.data[c.pos]'h).toNat
  else fail "unexpected end of file"

def uint : ReadM Nat := do
  let mut x := 0
  let mut m := 1
  for _ in [:10] do
    let b ← nextByte
    if b < 128 then
      if b == 0 && m != 1 then fail "overlong integer"
      return x + b * m
    x := x + (b - 128) * m
    m := m * 128
  fail "integer too wide"

def bounded (max : Nat) : ReadM Nat := do
  let n ← uint
  if n > max then fail "field outside size limit"
  return n

def text (max : Nat) : ReadM String := do
  let n ← bounded max
  let c ← get
  unless c.pos + n ≤ c.limit do fail "truncated string"
  let some s := String.fromUTF8? (c.data.extract c.pos (c.pos+n)) | fail "invalid UTF-8"
  modify fun r => {r with pos := r.pos + n}
  return s

def nameRef : ReadM Name := do
  let i ← uint
  let some n := (← get).names[i]? | fail "bad name reference"
  return n

def levelRef : ReadM Level := do
  let i ← uint
  let some u := (← get).levels[i]? | fail "bad level reference"
  return u

def exprRef : ReadM Expr := do
  let i ← uint
  let some x := (← get).terms[i]? | fail "bad expression reference"
  modify fun s => {s with marked := s.marked.set! i 1}
  return x

def readList {α : Type} (getOne : ReadM α) : ReadM (List α) := do
  let size ← bounded 65536
  let mut out := #[]
  for _ in [:size] do out := out.push (← getOne)
  return out.toList

def binderInfo : ReadM BinderInfo := do
  match ← uint with
  | 0 => return .default
  | 1 => return .implicit
  | 2 => return .strictImplicit
  | 3 => return .instImplicit
  | _ => fail "bad binder"

def used (n : Name) : ReadM Unit := modify fun s => {s with refs := s.refs.insert n}
def addName (n : Name) : ReadM Unit := modify fun s => {s with names := s.names.push n}
def addLevel (u : Level) : ReadM Unit := modify fun s => {s with levels := s.levels.push u}
def addTerm (e : Expr) : ReadM Unit :=
  modify fun s => {s with terms := s.terms.push e, marked := s.marked.push 0}

def node (tag : Nat) : ReadM Unit := do
  match tag with
  | 1 => addName (.str (← nameRef) (← text 65536))
  | 2 => addName (.num (← nameRef) (← uint))
  | 3 => addLevel (mkLevelSucc (← levelRef))
  | 4 => addLevel (mkLevelMax (← levelRef) (← levelRef))
  | 5 => addLevel (mkLevelIMax (← levelRef) (← levelRef))
  | 6 => addLevel (mkLevelParam (← nameRef))
  | 10 => addTerm (mkBVar (← bounded 16777215))
  | 11 => addTerm (mkSort (← levelRef))
  | 12 =>
    let n ← nameRef
    used n
    addTerm (mkConst n (← readList levelRef))
  | 13 => addTerm (mkApp (← exprRef) (← exprRef))
  | 14 =>
    let n ← nameRef
    let t ← exprRef
    let b ← exprRef
    addTerm (mkLambda n (← binderInfo) t b)
  | 15 =>
    let n ← nameRef
    let t ← exprRef
    let b ← exprRef
    addTerm (mkForall n (← binderInfo) t b)
  | 16 =>
    let n ← nameRef
    let t ← exprRef
    let v ← exprRef
    let b ← exprRef
    let nd ← bounded 1
    addTerm (mkLet n t v b (nd == 1))
  | 17 =>
    let s ← text 262144
    let some n := s.toNat? | fail "invalid natural literal"
    unless toString n == s do fail "noncanonical natural literal"
    used `Nat
    addTerm (mkRawNatLit n)
  | 18 =>
    used `String
    addTerm (mkLit (.strVal (← text 16777216)))
  | 19 =>
    let n ← nameRef
    used n
    addTerm (mkProj n (← bounded 1048576) (← exprRef))
  | _ => fail s!"unknown node opcode {tag}"

def readFields : ReadM ConstantVal := do
  let name ← nameRef
  let levelParams ← readList nameRef
  let type ← exprRef
  return {name, levelParams, type}

def readConstructor : ReadM Constructor := do
  let name ← nameRef
  let type ← exprRef
  return {name, type}

def readInductive : ReadM InductiveType := do
  let name ← nameRef
  let type ← exprRef
  let ctors ← readList readConstructor
  return {name, type, ctors}

def hints : ReadM ReducibilityHints := do
  match ← uint with
  | 0 => return .abbrev
  | 1 => return .opaque
  | 2 => return .regular (← bounded 4294967295).toUInt32
  | _ => fail "invalid hint"

/-- There is deliberately no constructor for an assumption, partial definition,
    user-supplied reduction rule, constructor, recursor, quotient or executable code. -/
def declaration (tag : Nat) : ReadM Declaration := do
  match tag with
  | 20 =>
    let c ← readFields
    return .thmDecl {toConstantVal := c, value := (← exprRef)}
  | 21 =>
    let c ← readFields
    let v ← exprRef
    return .defnDecl {toConstantVal := c, value := v, hints := (← hints), safety := .safe}
  | 22 =>
    let c ← readFields
    return .opaqueDecl {toConstantVal := c, value := (← exprRef), isUnsafe := false}
  | 23 =>
    let ps ← readList nameRef
    let k ← bounded 65536
    let fam ← readList readInductive
    if fam.isEmpty then fail "empty inductive family"
    return .inductDecl ps k fam false
  | _ => fail s!"forbidden declaration opcode {tag}"

def readFrame (len : Nat) : ReadM Declaration := do
  let stop := (← get).pos + len
  if stop > (← get).data.size then fail "truncated frame"
  modify fun s => {s with limit := stop, terms := #[], marked := {}}
  let mut tag ← uint
  while tag < 20 do
    node tag
    tag ← uint
  let d ← declaration tag
  unless (← get).pos == stop do fail "extra bytes in declaration"
  -- Each node is referenced later or by the declaration itself. Backward
  -- indices make this sufficient to exclude all detached subexpressions.
  unless (← get).marked.data.all (· == 1) do fail "unused expression node"
  modify fun s => {s with
    limit := s.data.size
    nodeCount := s.nodeCount + s.terms.size
    terms := #[]
    marked := {}}
  return d

structure Decoded where
  decls : Array Declaration
  refs : Std.HashSet Name
  nodes : Nat

def decode : ReadM Decoded := do
  for b in "LPR1".toUTF8.data do
    unless (← nextByte) == b.toNat do fail "wrong packet format"
  let mut ds := #[]
  let mut n ← bounded 268435456
  while n > 0 do
    if ds.size ≥ 2000000 then fail "too many declarations"
    ds := ds.push (← readFrame n)
    n ← bounded 268435456
  unless (← get).pos == (← get).data.size do fail "trailing bytes"
  if ds.isEmpty then fail "empty packet"
  return {decls := ds, refs := (← get).refs, nodes := (← get).nodeCount}

def readPacket (file : System.FilePath) : IO Decoded := do
  let sz := (← file.metadata).byteSize.toNat
  if sz > 2147483648 then fail "input too large"
  let data ← IO.FS.readBinFile file
  unless sz == data.size do fail "size changed while reading"
  StateRefT'.run' decode {data := data, limit := data.size}

/- Proof checking. Each declared goal is a freshly elaborated, reviewer-owned
   definition of type Prop in Expected. There is no import driven by data. -/

abbrev Names := Std.HashSet Name
abbrev Constants := Std.HashMap Name ConstantInfo

def standard := [`propext, `Classical.choice, `Quot.sound]

def dependencies (ci : ConstantInfo) : NameSet := Id.run do
  let mut ds := ci.getUsedConstantsAsSet
  match ci with
  | .inductInfo v => for n in v.all do ds := ds.insert n
  | .ctorInfo c => ds := ds.insert c.induct
  | .recInfo r => for n in r.all do ds := ds.insert n
  | .quotInfo _ => ds := (ds.insert `Eq).insert `Quot
  | _ => pure ()
  return ds

def closure (env : Kernel.Environment) (roots : List Name) : IO Constants := do
  let mut seen : Constants := {}
  let mut todo := roots
  while !todo.isEmpty do
    let n := todo.head!
    todo := todo.tail
    if seen.contains n then continue
    let some ci := env.find? n | fail s!"unresolved constant {repr n}"
    if ci.isUnsafe || ci.isPartial then fail s!"unsafe/partial constant {repr n}"
    if let .axiomInfo _ := ci then
      unless standard.contains n do fail s!"disallowed assumption {repr n}"
    seen := seen.insert n ci
    for dep in dependencies ci do
      if !seen.contains dep then todo := dep :: todo
  return seen

abbrev Goal := Name × Name

/-- Compute per-root dependencies in the checked kernel. Reverse reachability
    handles inductive cycles without reading any precomputed axiom reports. -/
def reports (active : Constants) (roots : List Name) : IO Unit := do
  let mut parents : Std.HashMap Name (List Name) := {}
  for (n, ci) in active do
    for dep in dependencies ci do
      parents := parents.insert dep (n :: parents.getD dep [])
  let mut results := #[]
  for ax in standard do
    let mut seen : Names := {}
    let mut todo := [ax]
    while !todo.isEmpty do
      let n := todo.head!
      todo := todo.tail
      if seen.contains n then continue
      seen := seen.insert n
      for p in parents.getD n [] do
        if !seen.contains p then todo := p :: todo
    results := results.push (ax, seen)
  for root in roots do
    let axs := results.toList.filterMap fun (n, seen) => if seen.contains root then some n else none
    IO.println s!"AXIOMS {root} {axs}"

def reportBase (base : Constants) : IO Unit := do
  let axioms := standard.filter (fun n => base.contains n)
  IO.println s!"BASE {base.size} reachable declarations, permitted assumptions encountered {axioms}"

/-- Match the entry point used by Lean 4.34.1's own Lean.Replay module. -/
def add (env : Kernel.Environment) (d : Declaration) (phase : String) : IO Kernel.Environment := do
  match env.addDeclCore 0 0 d none with
  | .ok next => return next
  | .error _ => fail s!"{phase} rejected {repr d.getTopLevelNames}"

def expandsLengths (result target : Name) : Bool :=
  result == `BlockATG.large_lengths && target == `Expected.lengths

/-- All but one goal are checked directly. The exception uses a reviewer-owned
    elimination of the project-specific representation structure. The kernel
    checks the constructor type, theorem type and expanded conclusion. -/
def proofFor (env : Kernel.Environment) (result target : Name) : IO Expr := do
  if expandsLengths result target then
    let r := `BlockATG.Ratios.Representation
    let c := `BlockATG.Ratios.Representation.mk
    let some (.inductInfo _) := env.find? r | fail "missing representation type"
    let some (.ctorInfo info) := env.find? c | fail "missing representation constructor"
    unless info.induct == r do fail "unexpected representation constructor"
    return mkApp3 (mkConst `Expected.expand) (mkConst r) (mkConst c) (mkConst result)
  return mkConst result

def prepare (lib : Kernel.Environment) (input : Decoded) (goals : List Goal) :
    IO Kernel.Environment := do
  let mut seeds := []
  for (result, target) in goals do
    if expandsLengths result target then seeds := `Expected.expand :: seeds
    let some (.defnInfo t) := lib.find? target | fail s!"missing target {target}"
    unless t.levelParams.isEmpty && t.type == mkSort .zero && t.safety == .safe do
      fail s!"expected an ordinary closed proposition {target}"
    seeds := target :: seeds
  for n in input.refs do
    if (lib.find? n).isSome then seeds := n :: seeds
  -- Importing libraries is never enough to make their declarations available
  -- to the packet. Recheck the entire needed library part at trust level zero.
  let base ← closure lib seeds
  reportBase base
  let empty := (← mkEmptyEnvironment 0).toKernelEnv
  let kernel ← empty.replay base
  for (n, _) in base do
    unless (kernel.find? n).isSome do fail s!"missing replayed base declaration {repr n}"
  return kernel

def verify (lib : Kernel.Environment) (input : Decoded) (goals : List Goal)
    (profile : String) : IO Unit := do
  let start ← IO.monoMsNow
  let mut env ← prepare lib input goals
  IO.println s!"BASE replayed into empty kernel in {(← IO.monoMsNow) - start} ms"
  let mut project : Names := {}
  let beginProof ← IO.monoMsNow
  for d in input.decls do
    for name in d.getNames do
      if name.isAnonymous || (`Expected).isPrefixOf name || (`ProofChecked).isPrefixOf name ||
          (lib.find? name).isSome || (env.find? name).isSome then
        fail s!"reserved or duplicate declaration {repr name}"
    env ← add env d "kernel"
    for name in d.getTopLevelNames do
      unless (env.find? name).isSome do fail "missing reconstructed declaration"
      project := project.insert name
  IO.println s!"PROOF rechecked {input.decls.size} declarations in {(← IO.monoMsNow) - beginProof} ms"
  let mut anchors := []
  for (result, target) in goals do
    unless project.contains result do fail s!"missing project root {result}"
    let some (.thmInfo info) := env.find? result | fail s!"root is not a theorem {result}"
    unless info.levelParams.isEmpty do fail "root must be universe-closed"
    let wrapper := Name.num `ProofChecked anchors.length
    let proof ← proofFor env result target
    let d := Declaration.thmDecl {
      name := wrapper, levelParams := [], type := mkConst target, value := proof }
    env ← add env d "target"
    anchors := wrapper :: anchors
    IO.println s!"TARGET {result} checks against {target}"
  -- Reject baggage. This also audits transitive axioms of the checked goals,
  -- including opaque bodies and mutually declared families.
  let active ← closure env anchors
  for name in project do
    unless active.contains name do fail s!"unreachable declaration {repr name}"
  reports active (goals.map Prod.fst)
  let actual := standard.filter (fun n => active.contains n)
  IO.println s!"PASS {profile} {goals.length} target(s), {active.size} reachable constants, assumptions {actual}"

/-- The wrapper creates the working directory. Only the trusted profile and
    its fixed library import list choose what to load, never any packet data. -/
def importBase (profile : String) : IO Environment := do
  let mut imports : Array Import := #[{module := `Expected}]
  match profile with
  | "686" =>
    let modules ← IO.FS.lines "Base686.txt"
    unless modules.size == 381 do fail "unexpected library list"
    for m in modules do
      unless m.startsWith "Mathlib." || m.startsWith "Batteries." do
        fail "unexpected library module"
      imports := imports.push {module := m.toName}
  | "821" => imports := imports.push {module := `Mathlib}
  | "sample" | "mini" => pure ()
  | _ => fail "unknown library profile"
  importModules imports {} 0

/-- A production profile cannot silently omit a difficult target, even when
    the checker is invoked directly. The mini profile is reserved for tests. -/
def endpoints (profile : String) : List Goal :=
  match profile with
  | "686" => [
      (`BlockATG.large_lengths, `Expected.lengths),
      (`BlockATG.forbidden_progression, `Expected.progression),
      (`BlockATG.not_erdos_686, `Expected.mainNo),
      (`BlockATG.not_erdos_686_square, `Expected.squareNo),
      (`Review686.old_main_no, `Expected.oldMainNo),
      (`Review686.old_square_no, `Expected.oldSquareNo),
      (`Review686.main_no, `Expected.mainNo),
      (`Review686.square_no, `Expected.squareNo),
      (`Review686.main_same, `Expected.sameMain),
      (`Review686.square_same, `Expected.sameSquare)]
  | "821" => [
      (`Erdos821.Final.supply, `Expected.supply),
      (`Erdos821.Final.statement, `Expected.target),
      (`Erdos821.erdos_821, `Expected.target),
      (`Review821.target, `Expected.target),
      (`Review821.explicit_of_infinite, `Expected.transfer),
      (`Review821.positive_witnesses, `Expected.positive)]
  | "sample" => [
      (`BlockATG.blockEq_of_dvd, `Expected.block),
      (`BlockATG.near_direction_bound, `Expected.nearby),
      (`BlockATG.log_nat_nonneg, `Expected.logBound),
      (`BlockATG.gcd_cost, `Expected.gcdBound),
      (`BlockATG.integer_of_uniform, `Expected.blocks)]
  | _ => []

def run (path profile : String) (mappings : List String) : IO Unit := do
  if mappings.isEmpty then fail "expected at least one reviewer-selected target"
  let mut goals := []
  for line in mappings do
    let [a, b] := line.splitOn "=" | fail "expected theorem=expectedProposition"
    if a.isEmpty || b.isEmpty then fail "empty binding"
    let pair := (a.toName, b.toName)
    if goals.contains pair then fail "duplicate mapping"
    goals := pair :: goals
  if profile != "mini" && goals.reverse != endpoints profile then
    fail "wrong target list for this profile"
  initSearchPath (← findSysroot)
  let env ← importBase profile
  let t ← IO.monoMsNow
  let input ← readPacket path
  IO.println s!"PARSED {input.nodes} expression nodes in {(← IO.monoMsNow) - t} ms"
  verify env.toKernelEnv input goals.reverse profile

end VerifyPacket

def main (args : List String) : IO Unit := do
  let file :: profile :: bindings := args |
    throw <| IO.userError "Check.lean PACKET PROFILE THEOREM=EXPECTED ..."
  VerifyPacket.run file profile bindings

/-
Producer only. Reads the sender's Lean modules. Its output is untrusted data.
No part of this program is imported or executed by the recipient's checker.
-/
import Lean.CoreM
import Lean.Util.FoldConsts

open Lean
set_option autoImplicit false

namespace Packet

private def fail {α : Type} (s : String) : IO α := throw (IO.userError s)

/-- Unsigned base-128 little-endian integer. -/
def putNat (a : ByteArray) (n : Nat) : ByteArray := Id.run do
  let mut v := n
  let mut out := a
  while 128 ≤ v do
    out := out.push (128 + (v % 128).toUInt8)
    v := v / 128
  return out.push v.toUInt8

structure Encoder where
  bytes : ByteArray := {}
  names : Std.HashMap Name Nat := {}
  levels : Std.HashMap Level Nat := {}
  terms : Std.HashMap ExprStructEq Nat := {}
  count : Nat := 0
  nodes : Nat := 0
  total : Nat := 0

abbrev Put := StateRefT Encoder IO

def emit (n : Nat) : Put Unit :=
  modify fun s => {s with bytes := putNat s.bytes n}

def emitText (x : String) : Put Unit := do
  let b := x.toUTF8
  emit b.size
  modify fun s => {s with bytes := s.bytes.append b}

def numbers (ns : Array Nat) : Put Unit := do
  for i in ns do emit i

partial def nameId (n : Name) : Put Nat := do
  if n.isAnonymous then return 0
  if let some i := (← get).names[n]? then return i
  match n with
  | .anonymous => return 0
  | .str p s =>
    let j ← nameId p
    numbers #[1, j]
    emitText s
  | .num p k =>
    let j ← nameId p
    numbers #[2, j, k]
  let i := (← get).names.size + 1
  modify fun s => {s with names := s.names.insert n i}
  return i

partial def levelId (u : Level) : Put Nat := do
  if let .zero := u then return 0
  if let some i := (← get).levels[u]? then return i
  match u with
  | .zero => return 0
  | .succ v => numbers #[3, ← levelId v]
  | .max v w => numbers #[4, ← levelId v, ← levelId w]
  | .imax v w => numbers #[5, ← levelId v, ← levelId w]
  | .param n => numbers #[6, ← nameId n]
  | .mvar _ => fail "universe metavariable"
  let i := (← get).levels.size + 1
  modify fun s => {s with levels := s.levels.insert u i}
  return i

def binderCode : BinderInfo → Nat
  | .default => 0
  | .implicit => 1
  | .strictImplicit => 2
  | .instImplicit => 3

partial def exprId (e : Expr) : Put Nat := do
  if let some i := (← get).terms[ExprStructEq.mk e]? then return i
  match e with
  | .bvar i => numbers #[10, i]
  | .sort u => numbers #[11, ← levelId u]
  | .const n us =>
    let j ← nameId n
    let ids ← us.mapM levelId
    numbers #[12, j, ids.length]
    numbers ids.toArray
  | .app f x => numbers #[13, ← exprId f, ← exprId x]
  | .lam n t b bi => numbers #[14, ← nameId n, ← exprId t, ← exprId b, binderCode bi]
  | .forallE n t b bi => numbers #[15, ← nameId n, ← exprId t, ← exprId b, binderCode bi]
  | .letE n t v b nd =>
    numbers #[16, ← nameId n, ← exprId t, ← exprId v, ← exprId b, if nd then 1 else 0]
  | .lit (.natVal n) =>
    emit 17
    emitText (toString n)
  | .lit (.strVal x) =>
    emit 18
    emitText x
  | .proj n i x => numbers #[19, ← nameId n, i, ← exprId x]
  | .mdata _ x => return ← exprId x
  | .mvar _ | .fvar _ => fail "free or metavariable"
  let i := (← get).terms.size
  modify fun s => {s with terms := s.terms.insert ⟨e⟩ i}
  return i

def valueCode (tag : Nat) (v : ConstantVal) (e : Expr) : Put Unit := do
  let name ← nameId v.name
  let params ← v.levelParams.mapM nameId
  let type ← exprId v.type
  let value ← exprId e
  numbers #[tag, name, params.length]
  numbers params.toArray
  numbers #[type, value]

def record (d : Declaration) : Put Unit := do
  match d with
  | .thmDecl v => valueCode 20 v.toConstantVal v.value
  | .defnDecl v =>
    unless v.safety == .safe do fail "definition is not safe"
    valueCode 21 v.toConstantVal v.value
    match v.hints with
    | .abbrev => emit 0
    | .opaque => emit 1
    | .regular h => numbers #[2, h.toNat]
  | .opaqueDecl v =>
    if v.isUnsafe then fail "unsafe opaque"
    valueCode 22 v.toConstantVal v.value
  | .inductDecl us p ts false =>
    let par ← us.mapM nameId
    let mut args := #[23, par.length] ++ par.toArray ++ #[p, ts.length]
    for t in ts do
      args := args ++ #[← nameId t.name, ← exprId t.type, t.ctors.length]
      for c in t.ctors do
        args := args ++ #[← nameId c.name, ← exprId c.type]
    numbers args
  | _ => fail "forbidden declaration form"

def writeDecl (out : IO.FS.Handle) (d : Declaration) : Put Unit := do
  record d
  let size := (← get).bytes.size
  if size > 268435456 then fail "frame too large"
  let hdr := putNat {} size
  out.write hdr
  out.write (← get).bytes
  modify fun s => {s with bytes := {}, terms := {}, count := s.count + 1, nodes := s.nodes + s.terms.size, total := s.total + size + hdr.size}

structure Origin where
  env : Environment
  project : Std.HashSet Name
  handle : IO.FS.Handle

structure Work where
  done : Std.HashSet Name := {}
  modules : NameSet := {}
  encoder : Encoder := {}

abbrev Gen := ReaderT Origin (StateRefT Work IO)

def fetch (n : Name) : Gen ConstantInfo := do
  let some ci := (← read).env.constants.find? n | fail s!"unknown declaration {n}"
  if ci.isUnsafe || ci.isPartial then fail s!"unsafe/partial dependency {n}"
  return ci

def localName (n : Name) : Gen Bool := do
  let src ← read
  let some i := src.env.getModuleIdxFor? n | fail s!"unknown origin {n}"
  let m := src.env.header.moduleNames[i.toNat]!
  if src.project.contains m then return true
  modify fun s => {s with modules := s.modules.insert m}
  return false

def send (d : Declaration) : Gen Unit := do
  let old ← modifyGet fun s => (s.encoder, {s with encoder := {}})
  let handle := (← read).handle
  let (_, enc) ← (StateRefT'.run (writeDecl handle d) old : IO (Unit × Encoder))
  modify fun s => {s with encoder := enc}

partial def visit (n : Name) : Gen Unit := do
  if (← get).done.contains n then return
  modify fun s => {s with done := s.done.insert n}
  unless ← localName n do return
  let ci ← fetch n
  match ci with
  | .axiomInfo _ | .quotInfo _ => fail s!"forbidden declaration {n}"
  | .ctorInfo c => visit c.induct
  | .recInfo r =>
    for name in r.all do visit name
  | .inductInfo v =>
    for name in v.all do
      modify fun s => {s with done := s.done.insert name}
    let mut types := #[]
    for name in v.all do
      let .inductInfo iv ← fetch name | fail "broken inductive family"
      for dep in iv.type.getUsedConstantsAsSet do visit dep
      let mut ctors := #[]
      for cn in iv.ctors do
        let .ctorInfo c ← fetch cn | fail "missing constructor"
        for dep in c.type.getUsedConstantsAsSet do visit dep
        ctors := ctors.push ({name := cn, type := c.type} : Constructor)
      types := types.push ({name := name, type := iv.type, ctors := ctors.toList} : InductiveType)
    send (.inductDecl v.levelParams v.numParams types.toList false)
  | .defnInfo v =>
    for dep in ci.getUsedConstantsAsSet do visit dep
    send (.defnDecl v)
  | .opaqueInfo v =>
    for dep in ci.getUsedConstantsAsSet do visit dep
    send (.opaqueDecl v)
  | .thmInfo v =>
    for dep in ci.getUsedConstantsAsSet do visit dep
    send (.thmDecl v)

def produce (file mod mods : String) (roots : List String) : IO Unit := do
  initSearchPath (← findSysroot)
  let env ← importModules #[{module := mod.toName}] {}
  let mut proj := ({} : Std.HashSet Name)
  for line in (← IO.FS.lines mods) do
    unless line.isEmpty do proj := proj.insert line.toName
  unless proj.contains mod.toName do fail "the selected module must be a project module"
  if roots.isEmpty then fail "empty root list"
  let out ← IO.FS.Handle.mk file .write
  out.write "LPR1".toUTF8
  let (_, w) ← StateRefT'.run (ReaderT.run (roots.forM (fun x => visit x.toName))
    {env := env, project := proj, handle := out}) ({} : Work)
  out.write (putNat {} 0)
  out.flush
  let mf ← IO.FS.Handle.mk (file ++ ".base") .write
  for m in w.modules do mf.putStrLn (toString m)
  mf.flush
  IO.println s!"PACK {w.encoder.count} declarations, {w.encoder.nodes} expression nodes, {w.encoder.total + 5} bytes"

end Packet

def main (args : List String) : IO Unit := do
  let file :: mod :: mods :: roots := args |
    throw <| IO.userError "Pack.lean OUTPUT MODULE PROJECT-MODULES.txt ROOT..."
  Packet.produce file mod mods roots

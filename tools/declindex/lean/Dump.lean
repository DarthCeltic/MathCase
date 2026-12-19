/-
Declaration-level environment dumper (core Lean only, no Mathlib import).

Written against Lean core v4.35.0 (read against the 4.35.0 sources; first compiled under v4.35.0-rc3
after two type fixes; not yet run on a full tree). It loads compiled modules with `Lean.importModules`,
walks the constants of the target modules only, and writes one JSON line per constant.
Loading an .olean does not re-check any proof; see README.md.

Usage (must be run by the SAME toolchain that wrote the .olean files):
  lean --run Dump.lean -- --repo NAME --target Pfx1,Pfx2 [--path DIR]... [--sig-max N] [--attrs]
       [--memo-cap N] [--progress] Module1 Module2 ...
  --memo-cap N  drop the axiom memo when it holds more than N constants (default 3,000,000; a safety bound on memory)
  --progress    one line per module on stderr: declarations so far, memo size, distinct axiom sets
-/
import Lean
open Lean

/-- Walk state shared by every declaration. A result is memoised (`final`) only when no constant that is still
being visited above it was hit while computing it; see `declindex/axwalk.py` for the tested model of this rule. -/
structure Walk where
  /-- constant -> index into `sets`. Most constants share one of a few axiom sets, so the sets are stored once. -/
  final   : Std.HashMap Name Nat := {}
  sets    : Array (Array Name) := #[]
  setIdx  : Std.HashMap String Nat := {}
  onStack : Std.HashMap Name Nat := {}

/-- Index of the axiom set `r` in `sets`, adding it the first time it is seen. -/
def internSet (r : Array Name) : StateM Walk Nat := do
  let key := ",".intercalate (r.toList.map Name.toString)
  match (← get).setIdx[key]? with
  | some i => return i
  | none =>
    let i := (← get).sets.size
    modify fun s => { s with sets := s.sets.push r, setIdx := s.setIdx.insert key i }
    return i

/-- Axioms reachable from `c`, and the shallowest in-progress depth that was hit (`none`: the result is final). -/
partial def axiomsOf (env : Environment) (c : Name) (depth : Nat) : StateM Walk (Array Name × Option Nat) := do
  if let some i := (← get).final[c]? then return ((← get).sets[i]!, none)
  if let some d := (← get).onStack[c]? then return (#[], some d)
  modify fun s => { s with onStack := s.onStack.insert c depth }
  let mut acc : NameSet := {}
  let mut low : Option Nat := none
  if let some ci := env.find? c then
    let mut deps := ci.type.getUsedConstants
    if let some v := ci.value? (allowOpaque := true) then deps := deps ++ v.getUsedConstants
    if let .inductInfo i := ci then deps := deps ++ i.ctors.toArray
    if ci matches .axiomInfo _ then acc := acc.insert c
    for d in deps do
      let (as, hit) ← axiomsOf env d (depth + 1)
      for a in as do acc := acc.insert a
      match hit, low with
      | some h, some l => low := some (min h l)
      | some h, none => low := some h
      | none, _ => pure ()
  let r := acc.toArray.qsort Name.lt
  modify fun s => { s with onStack := s.onStack.erase c }
  if let some l := low then
    if l < depth then return (r, some l)          -- provisional: an ancestor is still in progress
  let i ← internSet r
  modify fun s => { s with final := s.final.insert c i }
  return (r, none)

def kindOf : ConstantInfo → String
  | .axiomInfo _ => "axiom" | .defnInfo _ => "def" | .thmInfo _ => "theorem"
  | .opaqueInfo _ => "opaque" | .quotInfo _ => "quot" | .inductInfo _ => "inductive"
  | .ctorInfo _ => "constructor" | .recInfo _ => "recursor"

def names (ns : Array Name) : Json := Json.arr (ns.map fun n => Json.str n.toString)

def strOpt (s : Option String) : Json := s.elim Json.null Json.str

def main (args : List String) : IO UInt32 := do
  let mut repo := ""; let mut targets : Array Name := #[]; let mut paths : SearchPath := []
  let mut sigMax := 400; let mut attrs := false; let mut mods : Array Import := #[]
  let mut memoCap := 3000000; let mut progress := false
  let mut rest := args.filter (· != "--")
  while !rest.isEmpty do
    match rest with
    | "--repo" :: v :: r => repo := v; rest := r
    | "--target" :: v :: r => targets := (v.splitOn ",").toArray.map String.toName; rest := r
    | "--path" :: v :: r => paths := paths ++ [System.FilePath.mk v]; rest := r
    | "--sig-max" :: v :: r => sigMax := v.toNat!; rest := r
    | "--attrs" :: r => attrs := true; rest := r
    | "--memo-cap" :: v :: r => memoCap := v.toNat!; rest := r
    | "--progress" :: r => progress := true; rest := r
    | m :: r => mods := mods.push { module := m.toName }; rest := r
    | [] => pure ()
  initSearchPath (← findSysroot) paths
  -- loadExts is only needed to read @[extern] / @[implemented_by]; it is off unless --attrs
  -- level := .private is the 4.35 default; it is passed so a changed default cannot hide proof bodies
  -- that module-system builds keep in the .olean.private file
  let env ← importModules mods {} (loadExts := attrs) (level := .private)
  let out ← IO.getStdout
  let emit (j : Json) : IO Unit := out.putStrLn j.compress
  emit <| Json.mkObj [("record", "header"), ("schema", "declindex-dump-v1"), ("repo", repo),
    ("lean_version", Lean.versionString), ("lean_githash", Lean.githash),
    ("targets", names targets), ("attrs_checked", attrs), ("sig_max", sigMax)]
  let mut walk : Walk := {}
  let mut count := 0
  let mut someMissing := false
  let mut thmWith := 0; let mut thmWithout := 0; let mut defWith := 0; let mut defWithout := 0
  for h : i in [0:env.header.moduleData.size] do
    let mod := env.header.moduleNames[i]!
    unless targets.any (·.isPrefixOf mod) do continue
    let md := env.header.moduleData[i]
    -- per-module body check: a `module` file whose .olean.private is missing or not loaded has theorems without values
    let mut mThm : Nat := 0; let mut mThmWith : Nat := 0
    for ci in md.constants do
      if let .thmInfo _ := ci then
        mThm := mThm + 1
        if (ci.value? (allowOpaque := true)).isSome then mThmWith := mThmWith + 1
    let bodiesLoaded := mThm == mThmWith
    unless bodiesLoaded do
      IO.eprintln s!"declindex dump: module {mod}: {mThm - mThmWith} of {mThm} theorems have no value (proof bodies not loaded; is the .olean.private file present?)"
      someMissing := true
    emit <| Json.mkObj [("record", "module"), ("module", mod.toString), ("is_module", md.isModule),
      ("theorems", mThm), ("theorems_with_value", mThmWith), ("bodies_loaded", bodiesLoaded),
      ("imports", names (md.imports.map (·.module)))]
    for ci in md.constants do
      let n := ci.name
      -- the memo only saves work; dropping it between declarations never changes a result, and bounds memory
      if walk.final.size > memoCap then walk := { walk with final := {} }
      let ((ax, _), w') := (axiomsOf env n 0).run walk
      walk := w'
      let hasValue := (ci.value? (allowOpaque := true)).isSome
      match ci with
      | .thmInfo _ => if hasValue then thmWith := thmWith + 1 else thmWithout := thmWithout + 1
      | .defnInfo _ => if hasValue then defWith := defWith + 1 else defWithout := defWithout + 1
      | _ => pure ()
      let sig := ci.type.dbgToString
      emit <| Json.mkObj [("record", "decl"), ("name", n.toString), ("module", mod.toString),
        ("kind", kindOf ci), ("type_sig", (sig.take sigMax).toString), ("type_sig_len", sig.length),
        ("type_refs", names ci.type.getUsedConstants),
        ("proof_refs", names ((ci.value? (allowOpaque := true)).map (·.getUsedConstants) |>.getD #[])),
        ("axioms", names ax), ("has_value", hasValue),
        ("ind_all", match ci with | .inductInfo i => names i.all.toArray | _ => Json.null), ("is_unsafe", ci.isUnsafe), ("is_partial", ci.isPartial),
        ("is_private", isPrivateName n),
        ("extern", if attrs then Json.bool (Lean.isExtern env n) else Json.null),
        ("implemented_by", if attrs then strOpt ((Lean.Compiler.getImplementedBy? env n).map (·.toString)) else Json.null)]
      count := count + 1
    out.flush
    if progress then
      IO.eprintln s!"declindex dump: module {mod}: decls {count}, memo {walk.final.size}, distinct axiom sets {walk.sets.size}"
  emit <| Json.mkObj [("record", "footer"), ("decl_count", count), ("memo_size", walk.final.size),
    ("theorems_with_value", thmWith), ("theorems_without_value", thmWithout),
    ("defs_with_value", defWith), ("defs_without_value", defWithout), ("all_bodies_loaded", !someMissing)]
  -- the file is complete and says what is missing; a non-zero exit tells the runner not to trust it silently
  return (if someMissing then 2 else 0)

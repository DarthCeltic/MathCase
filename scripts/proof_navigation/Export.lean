import Lean
import Std

/- Read-only exporter for the local, pinned Std environment. Only Init and Std declarations.
   "shape" is an abstraction of a kernel type, never used as evidence of equality.
   "method" describes visible term features, not the author's original tactics. -/
open Lean

namespace SteeringExport

def roots : Array String :=
  #["Nat", "Int", "Fin", "Bool", "List", "Array", "Vector", "Option",
    "Prod", "Sum", "Or", "And", "Iff", "Exists", "Function", "Equiv"]

def mathOps : Array String :=
  #["Eq", "HEq", "Ne", "Not", "And", "Or", "Iff", "True", "False", "Exists",
    "LE.le", "LT.lt", "GE.ge", "GT.gt", "Dvd.dvd", "HAdd.hAdd", "HSub.hSub",
    "HMul.hMul", "HDiv.hDiv", "HMod.hMod", "HPow.hPow", "Neg.neg", "OfNat.ofNat",
    "Nat.succ", "Nat.zero", "Membership.mem", "Subset", "ite", "dite"]

def constTag (n : Name) : StateM (Array Name) String := do
  if mathOps.contains n.toString then return n.toString
  let seen ← get
  let i := seen.idxOf n
  if i == seen.size then set (seen.push n)
  return "C" ++ toString i

def binding : BinderInfo → String
  | .default => "e"
  | .implicit => "i"
  | .strictImplicit => "s"
  | .instImplicit => "c"

-- Use de Bruijn indices for binders and first-use ordinals for non-operator
-- constants. Thus two appearances of the same symbol remain linked.
partial def skeleton (e : Expr) : StateM (Array Name) String := do
  match e with
  | .bvar i => return "v" ++ toString i
  | .fvar _ => return "free"
  | .mvar _ => return "meta"
  | .sort l => return if l == Level.zero then "Prop" else "Sort"
  | .const n _ => constTag n
  | .app f a => return "(" ++ (← skeleton f) ++ " " ++ (← skeleton a) ++ ")"
  | .lam _ d b bi => return "(lam" ++ binding bi ++ " " ++ (← skeleton d) ++ " " ++ (← skeleton b) ++ ")"
  | .forallE _ d b bi => return "(all" ++ binding bi ++ " " ++ (← skeleton d) ++ " " ++ (← skeleton b) ++ ")"
  | .letE _ t v b _ => return "(let " ++ (← skeleton t) ++ " " ++ (← skeleton v) ++ " " ++ (← skeleton b) ++ ")"
  | .lit (.natVal n) => return "#" ++ toString n
  | .lit (.strVal _) => return "str"
  | .mdata _ a => skeleton a
  | .proj n i a => return "(proj " ++ (← constTag n) ++ " " ++ toString i ++ " " ++ (← skeleton a) ++ ")"

def family (refs : Array String) : String := Id.run do
  if refs.any (fun n => #["Nat.rec", "Nat.recOn", "Nat.strongRecOn", "Nat.brecOn",
      "List.rec", "List.recOn", "List.brecOn", "WellFounded.fix"].contains n) then
    return "induction"
  if refs.any (fun n => n == "funext" || n == "propext" || n.endsWith ".ext") then
    return "extensionality"
  if refs.any (fun n => n == "False.elim" || n == "Classical.byContradiction") then
    return "contradiction"
  if refs.any (fun n => n.endsWith ".casesOn" || n == "Or.elim" || n == "Or.rec") then
    return "cases"
  if refs.any (fun n => #["Eq.rec", "Eq.ndrec", "Eq.mp", "Eq.mpr", "Eq.subst", "congrArg"].contains n) then
    return "rewrite"
  if refs.any (fun n => n.endsWith ".trans" || n == "Iff.mp" || n == "Iff.mpr") then
    return "composition"
  return "direct"

def theoremRef (env : Environment) (n : Name) : Bool :=
  match env.find? n with
  | some (.thmInfo _) => true
  | _ => false

-- Restrict to the modules a plain "import Std" file gets. The meta-only
-- exporter itself imports Lean and therefore sees a much larger environment.
partial def reachable (env : Environment) (seen : NameSet) (n : Name) : NameSet :=
  if seen.contains n then seen else
  match env.getModuleIdx? n with
  | none => seen
  | some i => env.header.moduleData[i]!.imports.foldl
      (fun acc imp => reachable env acc imp.module) (seen.insert n)

set_option maxHeartbeats 0 in
run_cmd Lean.Elab.Command.liftTermElabM do
  let env ← getEnv
  let imports := reachable env (reachable env {} `Init) `Std
  let modules := env.header.moduleNames
  let mut names : Array Name := #[]
  for (n, ci) in env.constants do
    let .thmInfo _ := ci | continue
    if ci.isUnsafe || n.isInternalDetail || !(roots.contains n.getRoot.toString) then continue
    let some idx := env.getModuleIdxFor? n | continue
    let src := modules[idx]!
    unless imports.contains src && (src.getRoot == `Init || src.getRoot == `Std) do continue
    if ci.type.approxDepth.toNat > 45 || ci.type.sizeWithoutSharing > 220 then continue
    names := names.push n
  let mut grouped : Std.HashMap String Nat := {}
  let mut total := 0
  -- Optional, declared additions for a new exploratory index. Always sample
  -- the same base first. Named extras must pass the identical source filters.
  let extra := (← IO.getEnv "MATHCASE_STD_EXTRAS").getD ""
  let mut pending := ((extra.splitOn ",").filter (· != "")).eraseDups
  if pending.length > 32 then throwError "At most 32 extra declarations"
  for n in names.qsort Name.lt do
    if total >= 3500 && pending.isEmpty then break
    let bucket := n.getRoot.toString
    let num := grouped.getD bucket 0
    let sampled := total < 3500 && num < 360
    if !sampled && !pending.contains n.toString then continue
    let some (.thmInfo v) := env.find? n | continue
    let some idx := env.getModuleIdxFor? n | continue
    let symbols := v.value.getUsedConstants.qsort Name.lt
    let deps := (symbols.filter (theoremRef env)).map (fun d => d.toString)
    let refs := symbols.map (fun d => d.toString)
    let axioms ← Lean.collectAxioms n
    let ty := toString (← Lean.Meta.ppExpr v.type)
    if ty.length > 420 then continue
    let shape : String := (skeleton v.type).run' #[]
    let entry := Json.mkObj [
      ("id", toJson n.toString), ("module", toJson modules[idx]!.toString),
      ("type", toJson ty), ("shape", toJson shape), ("deps", toJson deps),
      ("symbols", toJson refs), ("axioms", toJson (axioms.map (fun d => d.toString))),
      ("method", toJson (family refs))]
    IO.println entry.compress
    pending := pending.erase n.toString
    if sampled then
      grouped := grouped.insert bucket (num + 1)
      total := total + 1
  unless pending.isEmpty do throwError "Requested declarations unavailable: {pending}"

end SteeringExport

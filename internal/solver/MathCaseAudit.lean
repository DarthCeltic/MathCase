import Lean
open Lean Meta

-- Inspect serialized attributes without loading environment extensions. Loading
-- extensions can execute imported initializers, so it is forbidden here.
def checkSubmittedModule (env : Environment) : Except String Unit := do
  let some idx := env.getModuleIdx? `MathCaseSubmitted | throw "SUBMISSION_MODULE_MISSING"
  let some data := env.header.moduleData[idx.toNat]? | throw "SUBMISSION_MODULE_MISSING"
  for n in data.constNames do
    if hasInitAttr env n || isIOUnitInitFn env n then throw "DEPENDENCY_INIT"
    if isExtern env n then throw "DEPENDENCY_EXTERN"
    if (Compiler.getImplementedBy? env n).isSome then throw "DEPENDENCY_IMPLEMENTED_BY"

partial def checkDeps (env : Environment) (todo : List Name) (seen : NameSet) : Except String Unit := do
  match todo with
  | [] => return ()
  | n :: rest =>
    if seen.contains n then return ← checkDeps env rest seen
    let seen := seen.insert n
    let some idx := env.getModuleIdxFor? n | return ← checkDeps env rest seen
    let modName := env.header.moduleNames[idx.toNat]!
    if modName != `MathCaseSubmitted then return ← checkDeps env rest seen
    -- Check submitted declarations. The pinned toolchain and library modules
    -- contain legitimate externs and are part of the trusted snapshot.
    if (Compiler.getImplementedBy? env n).isSome then throw "DEPENDENCY_IMPLEMENTED_BY"
    if isExtern env n then throw "DEPENDENCY_EXTERN"
    if hasInitAttr env n || isIOUnitInitFn env n then throw "DEPENDENCY_INIT"
    let some info := env.find? n | throw "DEPENDENCY_MISSING"
    if info.isUnsafe || info.isPartial then throw "DEPENDENCY_UNSAFE_OR_PARTIAL"
    match info with
    | .axiomInfo _ => throw "DEPENDENCY_AXIOM"
    | .opaqueInfo _ => throw "DEPENDENCY_OPAQUE"
    | .thmInfo _ => pure ()
    | _ => throw "DEPENDENCY_NOT_THEOREM"
    return ← checkDeps env (info.getUsedConstantsAsSet.toList ++ rest) seen

def mathcaseAudit (args : List String) : IO Unit := do
  initSearchPath (← findSysroot)
  let some target := args.head? | throw <| IO.userError "TARGET_ARGUMENT_MISSING"
  if target != "mathcaseNatAddAssoc" && target != "mathcase_candidate" then
    throw <| IO.userError "TARGET_ARGUMENT_INVALID"
  let name := target.toName
  let allowed := args.tail
  let env ← importModules (loadExts := false) #[{ module := `MathCaseTrusted }, { module := `MathCaseSubmitted }] {}
  let reject := fun (reason : String) => do
    -- A missing target has no axiom set to report. For an existing target,
    -- report the observed set even when another check rejects it.
    let axioms : Option (Array String) ← if (env.find? name).isSome then
      (MetaM.run' do
        let names ← collectAxioms name
        pure (some (names.map Name.toString))).toIO'
          { fileName := "<trusted-check>", fileMap := default } { env := env }
    else pure none
    IO.println (Json.mkObj [("status", toJson "REJECT"), ("reason", toJson reason),
      ("axioms", toJson axioms)]).compress
  match checkSubmittedModule env with
  | .error why => return ← reject why
  | .ok _ => pure ()
  let some trustedIdx := env.getModuleIdxFor? `MathCaseTrusted.target | return ← reject "TRUSTED_TARGET_MISSING"
  if env.header.moduleNames[trustedIdx.toNat]! != `MathCaseTrusted then return ← reject "TRUSTED_TARGET_ORIGIN"
  let some info := env.find? name | return ← reject "TARGET_MISSING"
  let some idx := env.getModuleIdxFor? name | return ← reject "TARGET_ORIGIN"
  if env.header.moduleNames[idx.toNat]! != `MathCaseSubmitted then return ← reject "TARGET_ORIGIN"
  match info with
  | .thmInfo _ => pure ()
  | _ => return ← reject "TARGET_NOT_THEOREM"
  let (same, axioms) ← (MetaM.run' do
    let same ← isDefEq info.type (mkConst `MathCaseTrusted.target)
    let axioms ← collectAxioms name
    pure (same, axioms)).toIO' { fileName := "<trusted-check>", fileMap := default } { env := env }
  if !same then return ← reject "TYPE_MISMATCH"
  let names := axioms.map Name.toString
  if !names.all (fun n => allowed.contains n) then
    IO.println (Json.mkObj [("status", toJson "REJECT"), ("reason", toJson "AXIOM_POLICY"), ("axioms", toJson names)]).compress
    return
  match checkDeps env [name] {} with
  | .error why => return ← reject why
  | .ok _ => pure ()
  IO.println (Json.mkObj [("status", toJson "ACCEPT"), ("axioms", toJson names)]).compress

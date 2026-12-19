open Lean Elab Command

syntax "#mathcase_expr_metrics " ident : command
syntax "#mathcase_proof_dependencies " ident : command

private structure ExprShape where
  nodes : Nat
  depth : Nat
  applications : Nat
  lambdas : Nat
  forallExpressions : Nat
  letExpressions : Nat
  metadata : Nat
  projections : Nat
  boundVariables : Nat
  freeVariables : Nat
  metavariables : Nat
  sorts : Nat
  constants : Nat
  literals : Nat
  deriving Inhabited

private def emptyExprShape : ExprShape := {
  nodes := 0
  depth := 0
  applications := 0
  lambdas := 0
  forallExpressions := 0
  letExpressions := 0
  metadata := 0
  projections := 0
  boundVariables := 0
  freeVariables := 0
  metavariables := 0
  sorts := 0
  constants := 0
  literals := 0
}

private def addExprShape (left right : ExprShape) : ExprShape := {
  nodes := left.nodes + right.nodes
  depth := max left.depth right.depth
  applications := left.applications + right.applications
  lambdas := left.lambdas + right.lambdas
  forallExpressions := left.forallExpressions + right.forallExpressions
  letExpressions := left.letExpressions + right.letExpressions
  metadata := left.metadata + right.metadata
  projections := left.projections + right.projections
  boundVariables := left.boundVariables + right.boundVariables
  freeVariables := left.freeVariables + right.freeVariables
  metavariables := left.metavariables + right.metavariables
  sorts := left.sorts + right.sorts
  constants := left.constants + right.constants
  literals := left.literals + right.literals
}

private def combineExprChildren (kind : String) (children : List ExprShape) : ExprShape :=
  let combined := children.foldl addExprShape emptyExprShape
  let countKind := fun target => if kind == target then 1 else 0
  {
    combined with
    nodes := combined.nodes + 1
    depth := combined.depth + 1
    applications := combined.applications + countKind "applications"
    lambdas := combined.lambdas + countKind "lambdas"
    forallExpressions := combined.forallExpressions + countKind "forall_expressions"
    letExpressions := combined.letExpressions + countKind "let_expressions"
    metadata := combined.metadata + countKind "metadata"
    projections := combined.projections + countKind "projections"
    boundVariables := combined.boundVariables + countKind "bound_variables"
    freeVariables := combined.freeVariables + countKind "free_variables"
    metavariables := combined.metavariables + countKind "metavariables"
    sorts := combined.sorts + countKind "sorts"
    constants := combined.constants + countKind "constants"
    literals := combined.literals + countKind "literals"
  }

private partial def exprShape : Expr → ExprShape
  | .app fn arg => combineExprChildren "applications" [exprShape fn, exprShape arg]
  | .lam _ type body _ => combineExprChildren "lambdas" [exprShape type, exprShape body]
  | .forallE _ type body _ => combineExprChildren "forall_expressions" [exprShape type, exprShape body]
  | .letE _ type value body _ => combineExprChildren "let_expressions" [exprShape type, exprShape value, exprShape body]
  | .mdata _ body => combineExprChildren "metadata" [exprShape body]
  | .proj _ _ body => combineExprChildren "projections" [exprShape body]
  | .bvar _ => combineExprChildren "bound_variables" []
  | .fvar _ => combineExprChildren "free_variables" []
  | .mvar _ => combineExprChildren "metavariables" []
  | .sort _ => combineExprChildren "sorts" []
  | .const _ _ => combineExprChildren "constants" []
  | .lit _ => combineExprChildren "literals" []

private structure ConstantOccurrences where
  name : Name
  count : Nat

private def addConstantOccurrences (name : Name) (count : Nat) : List ConstantOccurrences → List ConstantOccurrences
  | [] => [{ name := name, count := count }]
  | current :: rest =>
      if current.name == name then
        { current with count := current.count + count } :: rest
      else
        current :: addConstantOccurrences name count rest

-- Traverse every expression edge. Shared subexpressions count once per
-- occurrence in the expression tree; no referenced declaration body is opened.
private partial def collectExprConstants (expr : Expr) (counts : List ConstantOccurrences := []) : List ConstantOccurrences :=
  match expr with
  | .app fn arg => collectExprConstants arg (collectExprConstants fn counts)
  | .lam _ type body _ => collectExprConstants body (collectExprConstants type counts)
  | .forallE _ type body _ => collectExprConstants body (collectExprConstants type counts)
  | .letE _ type value body _ => collectExprConstants body (collectExprConstants value (collectExprConstants type counts))
  | .mdata _ body => collectExprConstants body counts
  | .proj _ _ body => collectExprConstants body counts
  | .const name _ => addConstantOccurrences name 1 counts
  | .bvar _ | .fvar _ | .mvar _ | .sort _ | .lit _ => counts

private structure ProofDependencyReference where
  name : String
  declarationTypeOccurrences : Nat
  proofValueOccurrences : Nat
  totalOccurrences : Nat
  resolution : String
  declarationKind : String

private def proofDependencyReferenceJson (reference : ProofDependencyReference) : Json := Json.mkObj [
  ("name", toJson reference.name),
  ("declaration_type_occurrences", toJson reference.declarationTypeOccurrences),
  ("proof_value_occurrences", toJson reference.proofValueOccurrences),
  ("total_occurrences", toJson reference.totalOccurrences),
  ("resolution", toJson reference.resolution),
  ("declaration_kind", toJson reference.declarationKind)
]

private def occurrenceCount (name : Name) (counts : List ConstantOccurrences) : Nat :=
  match counts.find? (fun item => item.name == name) with
  | some item => item.count
  | none => 0

private def declarationKind (info : ConstantInfo) : String :=
  match info with
  | .axiomInfo _ => "axiom"
  | .defnInfo _ => "definition"
  | .thmInfo _ => "theorem"
  | .opaqueInfo _ => "opaque"
  | .quotInfo _ => "quotient"
  | .inductInfo _ => "inductive"
  | .ctorInfo _ => "constructor"
  | .recInfo _ => "recursor"

private def proofDependencyPayload (declaration : Name) (typeCounts valueCounts : List ConstantOccurrences) : CommandElabM Json := do
  let allCounts := valueCounts.foldl (fun acc item => addConstantOccurrences item.name item.count acc) typeCounts
  let env ← getEnv
  let references ← allCounts.mapM fun item => do
    let resolutionAndKind := match env.find? item.name with
      | some info => ("RESOLVED", declarationKind info)
      | none => ("UNRESOLVED", "UNKNOWN")
    pure {
      name := item.name.toString
      declarationTypeOccurrences := occurrenceCount item.name typeCounts
      proofValueOccurrences := occurrenceCount item.name valueCounts
      totalOccurrences := item.count
      resolution := resolutionAndKind.1
      declarationKind := resolutionAndKind.2
    }
  let unresolved := references.filter (fun reference => reference.resolution == "UNRESOLVED")
  pure <| Json.mkObj [
    ("schema", toJson "mathcase-proof-dependencies-v1"),
    ("declaration", toJson declaration.toString),
    ("traversal_scope", toJson "declaration_type_and_stored_proof_value; recursive_core_expr_edges_including_binder_and_let_type_annotations; no_transitive_declaration_bodies"),
    ("declaration_type_occurrence_count", toJson (typeCounts.foldl (fun total item => total + item.count) 0)),
    ("proof_value_occurrence_count", toJson (valueCounts.foldl (fun total item => total + item.count) 0)),
    ("total_occurrence_count", toJson (allCounts.foldl (fun total item => total + item.count) 0)),
    ("unique_reference_count", toJson references.length),
    ("references", toJson (references.map proofDependencyReferenceJson)),
    ("unresolved_entries", toJson (unresolved.map proofDependencyReferenceJson)),
    ("transitive_bodies_expanded", toJson false),
    ("necessity_claim", toJson false),
    ("interpretation", toJson "Direct constants appearing in this freshly elaborated declaration type and proof value; occurrence is not necessity or causal contribution.")
  ]

elab_rules : command
  | `(#mathcase_expr_metrics $decl:ident) => do
      let constInfo ← liftTermElabM fun _ => getConstInfo decl.getId
      -- Theorem values are opaque by default; expose the stored proof body for measurement.
      unless constInfo.hasValue true do
        throwErrorAt decl "declaration has no elaborated value"
      let value := constInfo.value! true
      let shape := exprShape value
      let nodeKinds := Json.mkObj [
        ("applications", toJson shape.applications),
        ("lambdas", toJson shape.lambdas),
        ("forall_expressions", toJson shape.forallExpressions),
        ("let_expressions", toJson shape.letExpressions),
        ("metadata", toJson shape.metadata),
        ("projections", toJson shape.projections),
        ("bound_variables", toJson shape.boundVariables),
        ("free_variables", toJson shape.freeVariables),
        ("metavariables", toJson shape.metavariables),
        ("sorts", toJson shape.sorts),
        ("constants", toJson shape.constants),
        ("literals", toJson shape.literals)
      ]
      let payload := Json.mkObj [
        ("schema", toJson "mathcase-lean-expr-metrics-v2"),
        ("declaration", toJson decl.getId.toString),
        ("core_expr_nodes", toJson shape.nodes),
        ("core_expr_depth", toJson shape.depth),
        ("core_expr_nodes_by_kind", nodeKinds),
        ("binder_nodes", toJson (shape.lambdas + shape.forallExpressions)),
        ("constant_reference_nodes", toJson shape.constants)
      ]
      logInfoAt decl m!"MATHCASE_EXPR_METRICS {payload.compress}"
  | `(#mathcase_proof_dependencies $decl:ident) => do
      let constInfo ← liftTermElabM fun _ => getConstInfo decl.getId
      unless constInfo.hasValue true do
        throwErrorAt decl "declaration has no elaborated value"
      let typeCounts := collectExprConstants constInfo.type
      let valueCounts := collectExprConstants (constInfo.value! true)
      let payload ← proofDependencyPayload decl.getId typeCounts valueCounts
      logInfoAt decl m!"MATHCASE_PROOF_DEPENDENCIES_V1 {payload.compress}"

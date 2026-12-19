param()

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$problemPath = Join-Path $repoRoot "config/local-computation/two-congruence-example.json"
$rightsPath = Join-Path $repoRoot "data/local/config/local-computation-rights/two-congruence-owner-authorization.json"
$stageRoot = Join-Path $repoRoot "data/local/staging/two-congruence-example"
$storeRoot = Join-Path $repoRoot "data/local/dossier-store"
$caseId = "two-congruence-example"
$problemId = "two-congruence-example"
$snapshotPath = Join-Path $stageRoot "m0-catalog.snapshot.json"
$snapshotReference = "data/local/staging/two-congruence-example/m0-catalog.snapshot.json"
$draftPath = Join-Path $stageRoot "catalog-draft.json"
$dossierDraftPath = Join-Path $stageRoot "case-init-dossier.json"

if (-not (Test-Path -LiteralPath $problemPath -PathType Leaf)) { throw "The tracked first-party problem definition is missing." }
if (-not (Test-Path -LiteralPath $rightsPath -PathType Leaf)) { throw "The private owner authorization evidence is missing. No M0 record was created." }
$problemBytes = [IO.File]::ReadAllBytes($problemPath)
$problemHash = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($problemBytes)).ToLowerInvariant()
$problem = Get-Content -LiteralPath $problemPath -Raw | ConvertFrom-Json
$rights = Get-Content -LiteralPath $rightsPath -Raw | ConvertFrom-Json
if ($rights.schema_version -ne "mathcase-owner-local-computation-authorization-v1" -or $rights.status -ne "AUTHORIZED" -or
    $rights.case_id -ne $caseId -or $rights.problem_id -ne $problemId -or $rights.source_sha256 -ne $problemHash -or
    (($rights.allowed_uses | Sort-Object) -join ",") -ne "LOCAL_COMPUTATION,LOCAL_STORAGE" -or
    $rights.owner_identity_status -ne "USER_ASSERTED_UNVERIFIED" -or $rights.public_export -ne $false -or
    $rights.proof_execution -ne $false -or $rights.provider_input -ne $false -or $rights.training_use -ne $false) {
  throw "The owner authorization does not bind this exact case with only the approved local scope."
}
if ($problem.schema_version -ne "mathcase-local-computation-problem-v1" -or $problem.case_id -ne $caseId -or $problem.problem_id -ne $problemId -or $problem.tool_id -ne "two-congruence") {
  throw "The tracked local-computation definition has an unsupported identity or tool."
}
$caseDirectory = Join-Path $storeRoot ("cases\" + $caseId)
if (Test-Path -LiteralPath $caseDirectory -PathType Container) {
  throw "The case already has an M8 dossier. Reopen it from the Case Desk instead of recreating its admission."
}
New-Item -ItemType Directory -Path $stageRoot -Force | Out-Null
$now = [DateTimeOffset]::UtcNow.ToString("o")
$draft = [ordered]@{
  schema_version = "mathcase-catalog-draft-v1"
  captured_at = $now
  sources = @([ordered]@{
    id = "two-congruence-original"
    url = "local://mathcase-authored/two-congruence-example"
    item_locator = "Exact owner-authored local arithmetic exercise: two-congruence-example"
    source_lane = "MATHCASE_AUTHORED"
    revision = "owner-authored-2026-10-25"
    retrieved_at = $now
    content_sha256 = $problemHash
    author_or_rights_holder = "MathCase"
    license = "OWNER_AUTHORIZATION_LOCAL_ONLY"
    terms_note = "The recorded source-use scope permits only local storage and local exact computation for this exact exercise. No provider input, proof execution, training, derivative corpus, or public export is authorized. Owner identity is not cryptographically verified by this evidence file."
    attribution = "Original exercise authored for this local MathCase case."
    allowed_uses = @("LOCAL_STORAGE", "LOCAL_COMPUTATION")
    rights_reviewer_id = "owner"
    rights_reviewed_at = $now
    rights_evidence_id = "two-congruence-owner-authorization"
    rights_status = "CLEARED"
  })
  problems = @([ordered]@{
    id = $problem.problem_id
    kind = "LOCAL_ARITHMETIC_TASK"
    local_computation_spec = [ordered]@{ tool_id = $problem.tool_id; inputs = $problem.inputs }
    title = $problem.title
    informal_statement = $problem.statement
    status = "UNASSESSED"
    source_ids = @("two-congruence-original")
    statement_audit = [ordered]@{ passed = $false }
  })
}
$draftJson = $draft | ConvertTo-Json -Depth 20
[IO.File]::WriteAllText($draftPath, $draftJson + "`n", [Text.UTF8Encoding]::new($false))
Push-Location $repoRoot
try {
  go run ./cmd/mathcase catalog-build --draft $draftPath --output $snapshotPath
  if ($LASTEXITCODE -ne 0) { throw "M0 catalog build failed with exit code $LASTEXITCODE." }
  go run ./cmd/mathcase catalog-validate --snapshot $snapshotPath | Out-Null
  if ($LASTEXITCODE -ne 0) { throw "M0 catalog validation failed with exit code $LASTEXITCODE." }
  $caseDossier = Join-Path $stageRoot "case-init-dossier.json"
  go run ./cmd/mathcase case-init --snapshot $snapshotPath --snapshot-reference $snapshotReference --problem-id $problemId --case-id $caseId --created-at $now --output $caseDossier
  if ($LASTEXITCODE -ne 0) { throw "M0 case initialization failed with exit code $LASTEXITCODE." }
  go run ./cmd/mathcase dossier-store --dossier $caseDossier --store-root $storeRoot
  if ($LASTEXITCODE -ne 0) { throw "M8 immutable dossier storage failed with exit code $LASTEXITCODE." }
} finally { Pop-Location }

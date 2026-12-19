$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$ownerHeldTests = @(
    'TestDossierSignatureBindsDigestAndTrustedSigner',
    'TestDossierSignatureRejectsInvalidMetadataAndUnreadyDossier',
    'TestStoreImmutableSignatureIsIdempotentAndRejectsReplacement',
    'TestDossierVerifyRefusesUnsignedDraftBeforeSignatureValidation',
    'TestM8SigningAndSignedStorageRequireReopenedEvidence',
    'TestOverCeilingM7ReceiptIsAuditableButRefusedForAuditAndSignedVerify'
) | Sort-Object
$skipPattern = '^(?:' + ($ownerHeldTests -join '|') + ')(/|$)'

Push-Location $repoRoot
try {
    if (-not (Get-Command go -ErrorAction SilentlyContinue)) {
        throw 'Go is unavailable; no test command was started.'
    }

    $packages = @(go list ./...)
    if ($LASTEXITCODE -ne 0) {
        throw "Go source-package inventory failed with exit code $LASTEXITCODE; the suite was not started."
    }
    $ownerLocalPackages = @($packages | Where-Object { $_ -match '/data/local/' } | Sort-Object -Unique)
    $sourcePackages = @($packages | Where-Object { $_ -notmatch '/data/local/' } | Sort-Object -Unique)
    if ($sourcePackages.Count -eq 0) {
        throw 'Go source-package inventory was empty after excluding ignored local verification artifacts; the suite was not started.'
    }

    $listed = @(go test -list $skipPattern $sourcePackages)
    if ($LASTEXITCODE -ne 0) {
        throw "Go test-root inventory failed with exit code $LASTEXITCODE; the suite was not started."
    }

    $matchedHeldRoots = @($listed | Where-Object { $_ -match '^Test' } | Sort-Object -Unique)
    if (($matchedHeldRoots -join "`n") -ne ($ownerHeldTests -join "`n")) {
        throw "Exact owner-held exclusion preflight failed. Expected: $($ownerHeldTests -join ', '); found: $($matchedHeldRoots -join ', '). The suite was not started."
    }

    Write-Output ('Verified owner-held test inventory: ' + ($matchedHeldRoots -join ', '))
    Write-Output ('Excluded by owner hold (not run): ' + ($ownerHeldTests -join ', '))
    Write-Output ('Excluded ignored owner-local data packages: ' + $(if ($ownerLocalPackages.Count -gt 0) { $ownerLocalPackages -join ', ' } else { 'none' }))
    Write-Output ('Source packages qualified: ' + $sourcePackages.Count)
    & go test -count=1 -skip $skipPattern $sourcePackages
    $suiteExitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}

exit $suiteExitCode

# M5 retrieval evaluation

`mathcase retrieve-evaluate` measures one ranked retrieval result against human relevance judgments for the exact candidate pool. It does not create judgments or establish theorem equivalence.

## Inputs and binding

Run `retrieve-local` first. The evaluation command then takes the same M0 snapshot and request, the raw proof root, the exact `retrieve-local` output file, a judgment manifest, and an evidence directory:

```powershell
go run ./cmd/mathcase retrieve-evaluate `
  --snapshot <catalog.snapshot.json> `
  --request <retrieval-request-v2.json> `
  --proof-root <proof-root> `
  --retrieval-output <retrieval-output-v2.json> `
  --judgments <human-judgments.json> `
  --evidence-root <judgment-evidence-dir> `
  --output <new-evaluation.json>
```

The judgment manifest schema is `mathcase-retrieval-judgments-v1`. It binds `query_problem_id`, `retrieval_request_sha256`, `retrieval_output_sha256`, and `catalog_snapshot_sha256` to the exact input bytes and M0 digest. It also supplies `top_k` and exactly one label for every theorem in the request's `corpus`, including candidates that were not returned or were filtered by the retrieval route:

```json
{
  "schema_version": "mathcase-retrieval-judgments-v1",
  "query_problem_id": "query-id",
  "retrieval_request_sha256": "<sha256>",
  "retrieval_output_sha256": "<sha256>",
  "catalog_snapshot_sha256": "<sha256>",
  "top_k": 5,
  "judgments": [
    {
      "theorem_id": "candidate-id",
      "relevance": 2,
      "evidence_id": "review-candidate-id",
      "evidence_sha256": "<sha256>"
    }
  ]
}
```

Relevance is graded from 0 (not relevant) through 3 (strongly relevant); 1 or above counts as relevant for precision and recall. Each evidence artifact is named `<evidence_id>.json` and uses schema `mathcase-retrieval-judgment-evidence-v1`. It records the query and candidate IDs, exact request/output/snapshot digests, reviewer ID, review time, grade, rationale, and the query/candidate M0 source IDs. The command checks every evidence file's bytes against its hash and checks those source IDs against M0.

Before scoring, the command reruns retrieval against the supplied M0 snapshot and bounded local proof files and requires an exact match with the supplied `retrieve-local` output. Existing files are never overwritten.

## Metrics and limits

- **Precision@k:** relevant returned candidates among the first k, divided by k.
- **Recall@k:** relevant returned candidates among the first k, divided by all relevant candidates in the full request pool.
- **MRR:** reciprocal rank of the first relevant returned candidate, or 0 when none appears.
- **NDCG@k:** graded ranking quality through k, using gain `2^relevance - 1` and logarithmic rank discount.

The result is per query; it is not an aggregate benchmark. Reviewer IDs and rationales are recorded but are not cryptographically authenticated. A completed metrics file is measurement evidence, not a passed M5 quality gate or a V1-V7 case receipt. No human-labeled M5 benchmark is currently available, so no retrieval-quality result has been produced.

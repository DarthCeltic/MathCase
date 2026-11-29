# MathCase public question catalog

Fetch the [v1 catalog](https://raw.githubusercontent.com/DarthCeltic/MathCase/main/research/public-question-catalog-v1/catalog.json) with an ordinary HTTP GET. It is a public JSON file with no API key. Filter `questions` locally by `subject`, `problem_type`, `status`, or `keywords`.

```sh
curl -fsSL https://raw.githubusercontent.com/DarthCeltic/MathCase/main/research/public-question-catalog-v1/catalog.json
```

## Fields

- Each question has a stable `id`, a short question and example, a `subject`, and a `problem_type`. Status is `answered`, `partially-answered`, or `open` for the question as worded.
- `evidence.kind` names the method. Read `evidence.summary`, `evidence.scope`, and `evidence.source` together when presenting a result. A proof, one exact example, and a search that reached a limit support different conclusions.
- `approaches` suggests next steps, with a reason and a public link for each. If an optional `site_path` appears, it is for the MathCase website to use when it serves that activity. Clients can always use the external `url`.
- `credit.citation` gives the repository citation. Use the corresponding paper or source record to cite an individual result. `contribute` links to the collaborator call, question form, and contribution guide.

This is a curated entry point into the [proof library](../knowledge-graph-v1/README.md). The feed publishes catalog records. Clients supply their own search and decide what to investigate.

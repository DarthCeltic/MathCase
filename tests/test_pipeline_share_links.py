"""Every board link a pipeline or plain question emits is one the board can read."""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from mathcase.connect import fraction_server, pipeline, projection
from mathcase.connect.answer_printout import render_printout

ROOT = Path(__file__).resolve().parents[1]
BOARD = pipeline.BOARD_URL
BOARD_TOKEN_LIMIT = 12_000  # decodePipelineShare refuses a longer token


def _decode_with_the_board(urls: list[str]) -> list[str | None]:
    """The claim visitor/workbench.js reads from each link, using its own decoder."""
    source = (ROOT / "visitor" / "workbench.js").read_text(encoding="utf-8")
    start = source.index("function decodePipelineShare()")
    decoder = source[start:source.index("\n}\n", start) + 3]
    script = (
        "const sharedNotChecked = claim => claim;\n" + decoder +
        "const urls = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
        "process.stdout.write(JSON.stringify(urls.map(url => { globalThis.location = { hash: new URL(url).hash }; "
        "return decodePipelineShare(); })));\n"
    )
    run = subprocess.run(["node", "-e", script], input=json.dumps(urls), capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def _questions() -> list[str]:
    contract = json.loads((ROOT / "config" / "plain_question_contract.json").read_text(encoding="utf-8"))
    questions = [row["question"] for row in contract["questions"]]
    questions += [f"How many primes are below 10^{power}?" for power in range(8, 41)]
    questions.append("How many primes are below 999999999999?")
    longest = "How many primes are below 10^27?"
    questions.append(longest + " " * (pipeline.MAX_CLAIM_CHARS - len(longest) - 1) + "?")
    questions.append("Is 91 prime? " + "é" * (pipeline.MAX_CLAIM_CHARS - 13))
    return questions


@unittest.skipUnless(shutil.which("node"), "Node.js is needed to run the board's decoder")
class PipelineShareLinkTests(unittest.TestCase):
    def test_every_pipeline_link_decodes_to_its_claim(self):
        results = [pipeline.start_pipeline(question)["data"] for question in _questions()]
        urls = [data["board_url"] for data in results]
        for data, url, decoded in zip(results, urls, _decode_with_the_board(urls)):
            claim = data["pipeline"]["claim"]
            with self.subTest(claim=claim[:60]):
                self.assertEqual(decoded, claim)
                token = url.split("#pipeline=", 1)[1]
                payload = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
                self.assertLessEqual(len(token), 7_000 if "formalization" in payload else BOARD_TOKEN_LIMIT)

    def test_every_plain_question_link_decodes(self):
        results = [fraction_server.mathcase_plain_question(question) for question in _questions()]
        linked = [data for data in (result.get("data", {}) for result in results)
                  if data.get("board_url", "").startswith(BOARD + "#") or "?pipeline-id=" in data.get("board_url", "")]
        self.assertGreater(len(linked), 100)
        for data, decoded in zip(linked, _decode_with_the_board([data["board_url"] for data in linked])):
            with self.subTest(url=data["board_url"][:80]):
                self.assertIsNotNone(decoded)

    def test_the_length_limit_counts_as_the_board_counts(self):
        # A character outside the basic plane is two units to the board and one to Python.
        claims = ["\U0001F600" * count for count in (1999, 2000, 2001)]
        urls = [projection.claim_share_url(BOARD, claim) for claim in claims]
        self.assertEqual([url is None for url in urls], [False, False, True])
        self.assertEqual(_decode_with_the_board(urls[:2]), claims[:2])

    def test_the_printout_keeps_the_board_link_when_the_full_link_is_too_long(self):
        result = pipeline.start_pipeline("How many primes are below 10^40?")
        self.assertIn(f"**Board:** [Open the MathCase board]({BOARD}#pipeline=", render_printout(result))

    def test_a_question_too_long_for_any_link_gets_the_plain_board_and_says_so(self):
        result = pipeline.start_pipeline("Is 91 prime? " + "中" * (pipeline.MAX_CLAIM_CHARS - 13))
        self.assertEqual(result["data"]["board_url"], BOARD)
        self.assertIn(
            f"**Board:** [Open the MathCase board]({BOARD}) — the question was too long to carry in a link.",
            render_printout(result),
        )


if __name__ == "__main__":
    unittest.main()

"""Use only generated arithmetic inputs, with a separately specified answer."""
import json
import tempfile
import unittest
from pathlib import Path

from mathcase.client import CaseLog, ClientRefusal, ReceiptClient, formal_claim
from mathcase.connect import catalog, projection, structured_math


class FidelityMatrix(unittest.IsolatedAsyncioTestCase):
    async def test_outer_fields_cannot_contradict_the_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            log = CaseLog(Path(temp) / "cases.db")
            try:
                args = {"kind": "evaluate", "problem": "1+2", "answer": "7"}
                tool = "mathcase_check_math"
                for key, altered in (("scope", "all claims"), ("verdict", "STRUCTURED_TRUE"),
                                     ("receipt_sha256", "0"*64), ("canonical_problem", "edited")):
                    async def changed(name, params):
                        result = structured_math.check_math(**params)
                        result["data"][key] = altered
                        return {"structuredContent": result}
                    with self.subTest(key=key), self.assertRaises(ClientRefusal) as failure:
                        await ReceiptClient(changed, log, local=True).check(
                            project="examples", task="outer", claim=formal_claim(tool, args),
                            tool=tool, arguments=args)
                    self.assertEqual(failure.exception.field, key)
                self.assertEqual(log.db.execute("SELECT count(*) FROM captures").fetchone()[0], 0)
            finally:
                log.close()

    async def test_object_forwarding_and_rejection_matrix(self):
        forwarded = []

        async def invoke(name, args):
            if name == "mathcase_check_math":
                result = structured_math.check_math(**args)
                result["data"]["engine_revision"] = projection.ENGINE_REVISION
            else:
                self.assertEqual(name, "mathcase_replay")
                self.assertIs(type(args["packet"]), dict)
                forwarded.append(args["packet"])
                report = {}
                result = catalog.replay(args["packet"], report)
                result["data"]["replay_report"] = {
                    "engine_revision": projection.ENGINE_REVISION,
                    "recomputed": bool(report.get("recomputed")),
                }
            return {"structuredContent": result}

        with tempfile.TemporaryDirectory() as temp:
            log = CaseLog(Path(temp) / "cases.db")
            try:
                client = ReceiptClient(invoke, log, local=True)
                samples = [("evaluate", f"{n}*{n}+1", str(n*n+1+(n%2)), "false" if n%2 else "true")
                           for n in range(43)]
                samples.extend(("identity", f"{x}/{x}", "1", "true") for x in "xyzt")
                ids = []
                for kind, problem, answer, truth in samples:
                    args = {"kind": kind, "problem": problem, "answer": answer}
                    claim = formal_claim("mathcase_check_math", args)
                    row = await client.check(project="examples", task="matrix", claim=claim,
                                             tool="mathcase_check_math", arguments=args)
                    self.assertEqual(row["replay_outcome"], "match")
                    self.assertEqual(row["claim_truth"], truth)
                    self.assertEqual(row["domain_argument_required"], kind == "identity")
                    self.assertTrue(row["recomputed"])
                    ids.append(row["reference"])
                    original = log.resolve(ids[-1], "examples", "matrix")
                    self.assertEqual(forwarded[-1], original["receipt"])
                self.assertEqual(len(set(ids)), 47)
                for i, field in enumerate(["scope"] * 6 + ["string"] * 2 + ["canonical_problem", "receipt_sha256"]):
                    capture = log.resolve(ids[i], "examples", "matrix")
                    claim = capture["claim"]
                    if field == "string":
                        capture = json.dumps(capture)
                    elif field == "receipt_sha256":
                        capture[field] = "0" * 64
                    else:
                        capture["receipt"][field] = "edited"
                    with self.assertRaises(ClientRefusal):
                        await client.replay(reference=ids[i], project="examples", task="matrix",
                                            claim=claim, packet=capture)
                self.assertEqual(len(forwarded), 47)
                for ref in ids[:10]:
                    saved = log.resolve(ref, "examples", "matrix")
                    row = await client.replay(reference=ref, project="examples", task="matrix",
                                              claim=saved["claim"])
                    self.assertEqual(row["replay_outcome"], "match")
                self.assertEqual(len(forwarded), 57)
            finally:
                log.close()

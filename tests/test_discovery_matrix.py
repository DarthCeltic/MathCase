import unittest

from mathcase.discovery.contract import Candidate, Outcome, SCHEMA, Verdict
from mathcase.discovery.matrix import FrozenCorpus, run_matrix
from mathcase.discovery.proposers import CallableProposer, ScriptedProposer


class MemoryLedger:
    def __init__(self):
        self.entries = []

    def append(self, kind, record):
        if kind == "note" and (set(record) != {"schema", "kind", "problem_id", "text"}
                              or record["schema"] != SCHEMA or record["kind"] != kind):
            raise ValueError("invalid note")
        self.entries.append({"kind": kind, "record": dict(record)})
        return str(len(self.entries))

    def records(self, kind=None):
        return [e for e in self.entries if kind is None or e["kind"] == kind]

    def verify(self):
        return True


class TestOracle:
    oracle_id = "test-oracle"

    def __init__(self, problem):
        self.problem_id = problem["problem_id"]

    def parse(self, proposal):
        if proposal.text == "invalid":
            return None
        if proposal.text == "parse error":
            raise ValueError("detail")
        return Candidate(self.problem_id, proposal.text, proposal.proposer_id,
                         proposal.round)

    def evaluate(self, candidate):
        if candidate.body == "oracle error":
            raise RuntimeError("detail")
        if candidate.body == "good":
            return Verdict(Outcome.PASS_CANDIDATE, self.oracle_id, 1.0)
        return Verdict(Outcome.FAIL, self.oracle_id, 0.25)

    def known_good(self):
        return ["good"]

    def known_bad(self):
        return ["bad"]


def corpus():
    return FrozenCorpus([{"problem_id": "a", "statement": "first"},
                         {"problem_id": "b", "statement": "second"}])


class MatrixTests(unittest.TestCase):
    def test_snapshot_and_digest_are_stable(self):
        source = [{"problem_id": "a", "statement": "first", "tags": ["x"]}]
        frozen = FrozenCorpus(source)
        original = frozen.digest
        source[0]["tags"].append("y")
        frozen.problems[0]["tags"].append("z")
        self.assertEqual(frozen.problems[0]["tags"], ["x"])
        self.assertEqual(frozen.digest, original)
        self.assertEqual(original, FrozenCorpus(
            [{"tags": ["x"], "statement": "first", "problem_id": "a"}]).digest)
        with self.assertRaises(AttributeError):
            frozen.digest = "other"
        with self.assertRaises(ValueError):
            FrozenCorpus(["a", "a"])

    def test_budget_and_resume_do_not_repeat_cells(self):
        calls = []
        def answer(brief, temperature, seed):
            calls.append((brief, temperature, seed))
            return "good" if seed % 2 == 0 else "bad"
        p = CallableProposer("p", answer, 1, 0.5)
        ledger = MemoryLedger()
        first = run_matrix(corpus(), [p], TestOracle, 1, 2, 1, ledger)
        self.assertTrue(first["stopped"])
        self.assertEqual(first["reason"], "budget")
        self.assertEqual(first["cost_units"], 1.0)
        self.assertEqual(len(calls), 2)
        second = run_matrix(corpus(), [p], TestOracle, 1, 2, 2, ledger)
        self.assertFalse(second["stopped"])
        self.assertEqual(second["cost_units"], 2.0)
        self.assertEqual([b for b, _, _ in calls], ["first", "first", "second", "second"])
        third = run_matrix(corpus(), [p], TestOracle, 1, 2, 2, ledger)
        self.assertEqual(third, second)
        self.assertEqual(len(calls), 4)

    def test_same_brief_and_seeds_for_each_proposer(self):
        calls = {"p": [], "q": []}
        def make(name):
            def answer(brief, temperature, seed):
                calls[name].append((brief, temperature, seed))
                return "good"
            return CallableProposer(name, answer, 0, 0)
        result = run_matrix(corpus(), [make("p"), make("q")], TestOracle,
                            2, 2, 0, MemoryLedger())
        self.assertEqual(calls["p"], calls["q"])
        self.assertEqual(result["cells"]["p"]["a"]["outcome"], "pass_candidate")
        self.assertEqual(result["cells"]["p"]["a"]["duplicates"], 3)

    def test_oracle_factory_runs_once_per_problem(self):
        built = []
        def make(problem):
            built.append(problem["problem_id"])
            return TestOracle(problem)
        a = ScriptedProposer("p", ["good"])
        b = ScriptedProposer("q", ["bad"])
        run_matrix(corpus(), [a, b], make, 1, 1, 0, MemoryLedger())
        self.assertEqual(built, ["a", "b"])

    def test_failures_and_invalid_are_separate(self):
        p = ScriptedProposer("p", ["invalid", "oracle error", "bad"])
        result = run_matrix(FrozenCorpus({"a": "first"}), [p], TestOracle,
                            1, 4, 0, MemoryLedger())["cells"]["p"]["a"]
        self.assertEqual(result["counts"], {"fail": 1, "invalid": 1})
        self.assertEqual(result["infrastructure"],
                         {"blocked_environment": 1, "not_attempted": 1})
        self.assertEqual(result["outcome"], "not_attempted")

    def test_duplicate_calls_still_cost(self):
        p = CallableProposer("p", lambda *args: "good", 0, 0.1)
        ledger = MemoryLedger()
        cell = run_matrix(FrozenCorpus({"a": "first"}), [p], TestOracle,
                          2, 2, 0.4, ledger)["cells"]["p"]["a"]
        self.assertEqual(cell["duplicates"], 3)
        self.assertEqual(cell["cost_units"], 0.4)
        self.assertEqual(cell["counts"], {"pass_candidate": 1})

    def test_unknown_cost_and_bounds(self):
        class Unbounded:
            proposer_id = "p"
            cost_tier = 0
            def propose(self, *args):
                raise AssertionError("must not be called")
        result = run_matrix(corpus(), [Unbounded()], TestOracle, 1, 1, 1,
                            MemoryLedger())
        self.assertEqual(result["reason"], "unknown_cost")
        with self.assertRaises(ValueError):
            run_matrix(corpus(), [], TestOracle, 17, 1, 0, MemoryLedger())
        with self.assertRaises(ValueError):
            run_matrix(corpus(), [], TestOracle, 1, 41, 0, MemoryLedger())
        with self.assertRaises(ValueError):
            run_matrix(corpus(), [], TestOracle, 1, 1, -1, MemoryLedger())

    def test_script_starts_fresh_per_cell(self):
        p = ScriptedProposer("p", ["good", "bad"])
        result = run_matrix(corpus(), [p], TestOracle, 1, 2, 0, MemoryLedger())
        self.assertEqual(result["cells"]["p"]["a"]["counts"],
                         {"fail": 1, "pass_candidate": 1})
        self.assertEqual(result["cells"]["p"]["a"], result["cells"]["p"]["b"])

    def test_oracle_factory_failure_is_infrastructure(self):
        def fail(problem):
            raise RuntimeError("detail")
        result = run_matrix(corpus(), [ScriptedProposer("p", [])], fail,
                            1, 1, 0, MemoryLedger())
        self.assertEqual(result["cells"]["p"]["a"]["infrastructure"],
                         {"blocked_environment": 1})

    def test_invalid_oracle_identity_is_infrastructure(self):
        result = run_matrix(corpus(), [ScriptedProposer("p", [])], lambda p: object(),
                            1, 1, 0, MemoryLedger())
        self.assertEqual(result["cells"]["p"]["a"]["infrastructure"],
                         {"blocked_environment": 1})

    def test_bound_violation_stops(self):
        from mathcase.discovery.contract import Proposal
        calls = []
        class Incorrect:
            proposer_id = "p"
            cost_tier = 0
            cost_per_call = 0
            def propose(self, brief, temperature, seed, round):
                calls.append(seed)
                return Proposal("p", round, temperature, seed, "good", cost_units=1)
        result = run_matrix(corpus(), [Incorrect()], TestOracle, 4, 2, 0,
                            MemoryLedger())
        self.assertEqual(result["reason"], "cost_bound_exceeded")
        self.assertEqual(result["cost_units"], 1.0)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()

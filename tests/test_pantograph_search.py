import asyncio
import hashlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

# These tests need the Python interface of Pantograph at the commit pinned in sandbox/pantograph/Dockerfile.
# Without it they are skipped here and say so; the "MathCase verification" workflow checks that commit out,
# sets MATHCASE_REQUIRE_PANTOGRAPH and so runs them for real (a missing interface then fails instead of skipping).
if importlib.util.find_spec("pantograph") is None and not os.environ.get("MATHCASE_REQUIRE_PANTOGRAPH"):
    raise unittest.SkipTest("PyPantograph is not installed; the verification workflow runs this file with the pinned source")

import scripts.pantograph_search as pantograph_search
from scripts.pantograph_search import (
    INITIAL_GOAL_TIMEOUT_SECONDS,
    PhaseDiagnostics,
    SEARCH_TIMEOUT_SECONDS,
    SERVER_STARTUP_TIMEOUT_SECONDS,
    SERVER_SHUTDOWN_GRACE_SECONDS,
    SERVER_TIMEOUT_SECONDS,
    LEAN_ENVIRONMENT_TIMEOUT_SECONDS,
    measured_context_manager,
    sanitize_diagnostic_detail,
    apply_tactic_to_search_goal,
    resolve_lean_path,
    start_pantograph_server,
    start_search_goal,
    tactics_for_goal,
)


def goal(target, variables=()):
    return SimpleNamespace(target=target, variables=list(variables))


def variable(name, type_text):
    return SimpleNamespace(name=name, t=type_text)


class PantographSearchStrategyTests(unittest.TestCase):
    def test_formats_nested_goal_proofs_with_indentation_and_bullets(self):
        tree = pantograph_search.ProofBlock((
            pantograph_search.ProofAction(
                "intros n h",
            ),
            pantograph_search.ProofAction(
                "rcases h with hleft | hright",
                (
                    pantograph_search.ProofBlock((
                        pantograph_search.ProofAction("have h0 : True := by\n  trivial\nexact h0"),
                    )),
                    pantograph_search.ProofBlock((
                        pantograph_search.ProofAction("exact hright"),
                    )),
                ),
            ),
        ))
        self.assertEqual(
            pantograph_search.format_proof(tree),
            "by\n"
            "  intros n h\n"
            "  rcases h with hleft | hright\n"
            "  ·\n"
            "    have h0 : True := by\n"
            "      trivial\n"
            "    exact h0\n"
            "  ·\n"
            "    exact hright",
        )

    def test_appends_proof_steps_to_the_selected_branch_only(self):
        tree = pantograph_search.ProofBlock((
            pantograph_search.ProofAction(
                "cases h",
                (pantograph_search.ProofBlock(), pantograph_search.ProofBlock()),
            ),
        ))
        updated = pantograph_search._append_proof_action(
            tree,
            ((0, 1),),
            pantograph_search.ProofAction("exact hright"),
        )
        self.assertEqual(tree.actions[0].branches[1].actions, ())
        self.assertEqual(
            updated.actions[0].branches[1].actions,
            (pantograph_search.ProofAction("exact hright"),),
        )

    def test_startup_has_a_separate_allowance_from_tactic_calls(self):
        self.assertEqual(SERVER_STARTUP_TIMEOUT_SECONDS, 480)
        self.assertEqual(INITIAL_GOAL_TIMEOUT_SECONDS, 25)
        self.assertEqual(SEARCH_TIMEOUT_SECONDS, 25)
        self.assertEqual(SERVER_TIMEOUT_SECONDS, 4)
        self.assertEqual(LEAN_ENVIRONMENT_TIMEOUT_SECONDS, 25)

    def test_initial_goal_elaboration_has_its_own_limit_then_tactic_limit(self):
        class TrackingServer:
            timeout = SERVER_STARTUP_TIMEOUT_SECONDS

            def goal_start(self, statement):
                self.statement = statement
                self.timeout_seen_at_goal_start = self.timeout
                return "root-goal"

        server = TrackingServer()
        self.assertEqual(start_search_goal(server, "True"), "root-goal")
        self.assertEqual(server.timeout_seen_at_goal_start, INITIAL_GOAL_TIMEOUT_SECONDS)
        self.assertEqual(server.timeout, SERVER_TIMEOUT_SECONDS)
        self.assertEqual(server.statement, "True")

    def test_lean_environment_resolution_uses_its_declared_timeout(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            lean_path = root / "resolved-lean-path"
            lean_path.mkdir()
            (lean_path / "Plausible.olean").write_bytes(b"synthetic runtime module")
            (root / "lake-manifest.json").write_text(json.dumps({"packages": []}), encoding="utf-8")
            (root / "lakefile.toml").write_text('name = "synthetic"\n', encoding="utf-8")
            completed = __import__("subprocess").CompletedProcess([], 0, stdout=f"{lean_path}\n", stderr="")
            with mock.patch.object(pantograph_search.subprocess, "run", return_value=completed) as run:
                self.assertEqual(
                    resolve_lean_path(root),
                    (str(lean_path), (("pantograph_bootstrap_olean", lean_path / "Plausible.olean", True),)),
                )
        self.assertEqual(run.call_args.kwargs["timeout"], LEAN_ENVIRONMENT_TIMEOUT_SECONDS)

    def test_lean_environment_uses_pinned_cached_build_paths_without_lake(self):
        with tempfile.TemporaryDirectory() as temp:
            # the function names paths by their canonical spelling, so the test starts from that spelling too
            root = Path(temp).resolve()
            project_build = root / ".lake" / "build" / "lib" / "lean"
            package_build = root / ".lake" / "packages" / "mathlib" / ".lake" / "build" / "lib" / "lean"
            plausible_build = root / ".lake" / "packages" / "plausible" / ".lake" / "build" / "lib" / "lean"
            project_build.mkdir(parents=True)
            package_build.mkdir(parents=True)
            plausible_build.mkdir(parents=True)
            (plausible_build / "Plausible.olean").write_bytes(b"synthetic runtime module")
            (root / "lake-manifest.json").write_text(
                json.dumps({"packages": [{"name": "mathlib"}, {"name": "plausible"}]}),
                encoding="utf-8",
            )
            expected = pantograph_search.os.pathsep.join((str(project_build), str(package_build), str(plausible_build)))
            with mock.patch.object(
                pantograph_search.subprocess,
                "run",
                side_effect=AssertionError("Lake should not run when pinned build caches exist"),
            ) as run:
                self.assertEqual(resolve_lean_path(root), (expected, (("pantograph_bootstrap_olean", plausible_build / "Plausible.olean", True),)))
            run.assert_not_called()

    def test_phase_budget_contract_is_exact_and_rejects_boolean_values(self):
        contract = pantograph_search.phase_budget_contract()
        self.assertTrue(pantograph_search.valid_phase_budget_contract(contract))
        malformed = dict(contract)
        malformed["search_seconds"] = 30
        self.assertFalse(pantograph_search.valid_phase_budget_contract(malformed))
        malformed = dict(contract)
        malformed["search_seconds"] = True
        self.assertFalse(pantograph_search.valid_phase_budget_contract(malformed))

    def test_main_refuses_unpinned_phase_budget_contract(self):
        request = {
            "statement": "True",
            "max_nodes": 8,
            "max_depth": 4,
            "lean_project_root": "not-opened",
            "imports": ["Init"],
            "phase_budgets": pantograph_search.phase_budget_contract(),
            "retrieval_hints": [],
            "retrieval_output_sha256": "",
            "source_declaration_hints": [],
            "source_context_sha256": "",
        }
        request["phase_budgets"]["search_seconds"] = 24
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            mock.patch.object(pantograph_search.sys, "stdin", SimpleNamespace(buffer=io.BytesIO(json.dumps(request).encode()))),
            mock.patch.object(pantograph_search.sys, "stdout", stdout),
            mock.patch.object(pantograph_search.sys, "stderr", stderr),
            mock.patch.object(pantograph_search, "resolve_lean_bin_dir") as resolve_toolchain,
        ):
            self.assertEqual(pantograph_search.main(), 2)
        resolve_toolchain.assert_not_called()
        self.assertIn("phase budget contract", stderr.getvalue())

    def test_manual_search_resumes_sibling_goals_before_solved_check(self):
        class State:
            def __init__(self, goals):
                self.goals = goals

            @property
            def is_solved(self):
                return not self.goals

        class TrackingServer:
            def goal_tactic(self, state, tactic, *, site):
                self.sites.append(site)
                if tactic == "rfl":
                    # Manual mode's old path hid the dormant successor goal.
                    return State(["successor"] if site.auto_resume else [])
                return State([])

        server = TrackingServer()
        server.sites = []
        two_goals = State(["zero", "successor"])
        after_zero = apply_tactic_to_search_goal(server, two_goals, "rfl")
        self.assertFalse(after_zero.is_solved)
        self.assertEqual(after_zero.goals, ["successor"])
        self.assertEqual(server.sites[-1].goal_id, 0)
        self.assertTrue(server.sites[-1].auto_resume)

        after_successor = apply_tactic_to_search_goal(server, after_zero, "successor-proof")
        self.assertTrue(after_successor.is_solved)

    def test_prioritizes_tactics_from_the_current_target(self):
        self.assertEqual(tactics_for_goal(goal("True"))[0], "trivial")
        self.assertEqual(tactics_for_goal(goal("p ∧ q"))[0], "constructor")
        self.assertEqual(tactics_for_goal(goal("p ∨ q"))[:2], ("left", "right"))
        self.assertEqual(tactics_for_goal(goal("n = n"))[0], "rfl")

    def test_prioritizes_matching_local_hypothesis(self):
        tactics = tactics_for_goal(goal("p", [variable("h", "p")]))
        self.assertEqual(tactics[0], "assumption")
        self.assertNotIn("cases h", tactics)

    def test_generates_bounded_cases_from_decomposable_hypotheses(self):
        tactics = tactics_for_goal(goal("q", [variable("h", "p ∧ q")]))
        self.assertEqual(tactics[0], "cases h")

    def test_builds_existential_parity_witness_from_local_equalities(self):
        existential_goal = goal(
            "a + b = 2 * (x + y)",
            [
                variable("a", "Int"),
                variable("b", "Int"),
                variable("x", "Int"),
                variable("h_a", "a = 2 * x"),
                variable("y", "Int"),
                variable("h_b", "b = 2 * y"),
            ],
        )
        tactics = tactics_for_goal(existential_goal)
        self.assertIn("rw [h_a, h_b]", tactics)
        self.assertIn("ring", tactics)

        witness_goal = goal(
            "∃ z : Int, a + b = 2 * z",
            [
                variable("a", "Int"),
                variable("b", "Int"),
                variable("x", "Int"),
                variable("h_a", "a = 2 * x"),
                variable("y", "Int"),
                variable("h_b", "b = 2 * y"),
            ],
        )
        self.assertIn("use x + y", tactics_for_goal(witness_goal))

    def test_generates_safe_rcases_for_existential_hypotheses(self):
        tactics = tactics_for_goal(
            goal("q", [variable("h", "∃ x : Int, p x"), variable("x", "Int")])
        )
        self.assertIn("rcases h with ⟨x_1, h_h⟩", tactics)

    def test_recognizes_pretty_printed_existentials_without_inferred_types(self):
        tactics = tactics_for_goal(
            goal("q", [variable("h", "∃ x, p x"), variable("x", "Int")])
        )
        self.assertIn("rcases h with ⟨x_1, h_h⟩", tactics)

    def test_renames_pantograph_inaccessible_local_identifiers(self):
        tactics = tactics_for_goal(
            goal(
                "∃ m, n✝ = 2 * m + 1",
                [
                    variable("n✝", "Int"),
                    variable("a✝", "∃ k, n✝ ^ 2 = 2 * k + 1"),
                ],
            )
        )
        self.assertEqual(tactics[0], "rename_i n a")

    def test_names_leading_quantifiers_and_implication_hypotheses(self):
        tactics = tactics_for_goal(
            goal(
                "∀ n : Int, (∃ k : Int, n ^ 2 = 2 * k + 1) → ∃ m : Int, n = 2 * m + 1"
            )
        )
        self.assertEqual(tactics[0], "intros n h")

    def test_generates_safe_rcases_for_disjunction_hypotheses(self):
        tactics = tactics_for_goal(
            goal("q", [variable("h_mod2_cases", "n % 2 = 0 ∨ n % 2 = 1")])
        )
        self.assertIn(
            "rcases h_mod2_cases with h_h_mod2_cases_left | h_h_mod2_cases_right",
            tactics,
        )

    def test_prioritizes_checked_parity_square_witness_templates(self):
        even = tactics_for_goal(
            goal("∀ n : Int, (∃ k : Int, n = 2 * k) → ∃ m : Int, n ^ 2 = 2 * m")
        )
        self.assertEqual(
            even[0],
            "intro n h\ncases h with\n| intro k hk =>\n  refine ⟨2 * k ^ 2, ?_⟩\n  rw [hk]\n  simp [Int.pow_succ, Int.mul_comm, Int.mul_left_comm, Int.mul_assoc]",
        )
        unsupported = tactics_for_goal(
            goal("∀ n : Int, (∃ k : Int, n ^ 2 = 2 * k + 1) → ∃ m : Int, n = 2 * m + 1")
        )
        self.assertNotIn("Int.pow_succ", unsupported[0])

    def test_builds_reusable_integer_mod_two_split_for_odd_witness_goals(self):
        tactics = tactics_for_goal(
            goal("∃ m, n = 2 * m + 1", [variable("n", "Int")])
        )
        split = next(tactic for tactic in tactics if "Int.emod_nonneg" in tactic)
        self.assertIn("Int.emod_lt_of_pos", split)
        self.assertIn("Int.emod_add_mul_ediv", split)
        self.assertIn("h_mod2_cases", split)
        self.assertNotIn("use n / 2", split)

    def test_uses_quotient_witness_and_even_normalization_after_mod_two_split(self):
        odd = tactics_for_goal(
            goal(
                "∃ m, n = 2 * m + 1",
                [
                    variable("n", "Int"),
                    variable("h_mod", "n % 2 = 1"),
                    variable("h_div", "n % 2 + 2 * (n / 2) = n"),
                ],
            )
        )
        self.assertTrue(any(tactic.startswith("refine ⟨n / 2") for tactic in odd))

        even = tactics_for_goal(
            goal(
                "∃ m, n = 2 * m + 1",
                [
                    variable("n", "Int"),
                    variable("k", "Int"),
                    variable("h_mod", "n % 2 = 0"),
                    variable("h_div", "n % 2 + 2 * (n / 2) = n"),
                    variable("h_square", "n ^ 2 = 2 * k + 1"),
                ],
            )
        )
        self.assertTrue(
            any(
                "rw [h_even_representation] at h_square" in tactic
                and "simp [Int.pow_succ" in tactic
                for tactic in even
            )
        )

    def test_focuses_odd_integer_witness_search_and_avoids_repeating_mod_two_split(self):
        with_existential = tactics_for_goal(
            goal(
                "∃ m, n = 2 * m + 1",
                [variable("n", "Int"), variable("h", "∃ k, n ^ 2 = 2 * k + 1")],
            )
        )
        self.assertEqual(with_existential[0], "rcases h with ⟨k, h_h⟩")

        with_remainder = tactics_for_goal(
            goal(
                "∃ m, n = 2 * m + 1",
                [variable("n", "Int"), variable("h_even", "n % 2 = 0")],
            )
        )
        self.assertFalse(any("Int.emod_nonneg" in tactic for tactic in with_remainder))

    def test_orders_algebraic_tactics_from_target_shape(self):
        equation = tactics_for_goal(goal("a + b = b + a"))
        self.assertEqual(equation[0], "rfl")
        self.assertLess(equation.index("ring"), equation.index("simp_all"))

        linear_equation = tactics_for_goal(goal("n + m = m + n", [variable("n", "Nat"), variable("m", "Nat")]))
        self.assertLess(linear_equation.index("omega"), linear_equation.index("ring"))

        inequality = tactics_for_goal(goal("n + 1 ≤ m", [variable("n", "Nat"), variable("m", "Nat")]))
        self.assertLess(inequality.index("omega"), inequality.index("trivial"))

        real_inequality = tactics_for_goal(goal("x ≤ y", [variable("x", "Real"), variable("y", "Real")]))
        self.assertLess(real_inequality.index("linarith"), real_inequality.index("trivial"))

        numeric = tactics_for_goal(goal("2 + 2 = 4"))
        self.assertLess(numeric.index("norm_num"), numeric.index("trivial"))

    def test_tries_division_definition_normalization_before_broad_search(self):
        tactics = tactics_for_goal(
            goal("∀ (G : Type) [DivInvMonoid G] (x y : G), x * (1 / y) = x / y")
        )
        self.assertLess(tactics.index("simp [div_eq_mul_inv]"), tactics.index("simp"))

    def test_tries_retrieved_equalities_as_simp_rules(self):
        tactics = tactics_for_goal(goal("n + 0 = n"), ("Nat.add_zero",))
        self.assertIn("simp [Nat.add_zero]", tactics)

    def test_prioritizes_source_context_declaration_hints_before_general_search(self):
        tactics = tactics_for_goal(goal("P"), (), ("PinnedNamespace.theorem",))
        self.assertEqual(tactics[:2], ("exact PinnedNamespace.theorem", "apply PinnedNamespace.theorem"))

    def test_rejects_unsafe_local_names_for_generated_tactics(self):
        tactics = tactics_for_goal(goal("q", [variable("h; exact True.intro", "p ∧ q")]))
        self.assertNotIn("cases h; exact True.intro", tactics)


class PantographPhaseDiagnosticTests(unittest.TestCase):
    def test_phase_events_bind_request_and_sanitize_failure_details(self):
        statement = "∀ n : Nat, n = n"
        project = r"C:\private\lean-project"
        request_digest = hashlib.sha256(b"exact synthetic request").hexdigest()
        stream = io.StringIO()
        diagnostics = PhaseDiagnostics(request_digest, stream=stream)
        diagnostics.set_redactions(statement=statement, project_root=__import__("pathlib").Path(project))

        with self.assertRaisesRegex(RuntimeError, "server startup failed"):
            with diagnostics.phase("pantograph_server_startup"):
                raise RuntimeError(f"server startup failed for {statement} at {project} api_key=secret-value")

        events = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual([event["event"] for event in events], ["started", "failed"])
        self.assertEqual({event["request_sha256"] for event in events}, {request_digest})
        failure = events[-1]
        self.assertEqual(failure["exception_class"], "RuntimeError")
        self.assertNotIn(statement, failure["exception_detail"])
        self.assertNotIn(project, failure["exception_detail"])
        self.assertIn("api_key=<redacted>", failure["exception_detail"])
        self.assertLessEqual(len(failure["exception_detail"]), 240)
        self.assertEqual(diagnostics.last_failed_phase, "pantograph_server_startup")

    def test_phase_log_hard_cap_reserves_failure_and_teardown_events(self):
        stream = io.StringIO()
        diagnostics = PhaseDiagnostics("a" * 64, stream=stream, max_events=7)
        for attempt in range(5):
            diagnostics.event("first_tactic" if attempt == 0 else "tactic_call", "returned", attempt=attempt + 1)
        diagnostics.event("first_tactic", "failed", exception_class="RuntimeError")
        diagnostics.event("pantograph_server_teardown", "started")
        diagnostics.event("pantograph_server_teardown", "completed")

        events = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual(len(events), 7)
        self.assertLessEqual(len(events), diagnostics.max_events)
        self.assertEqual(sum(event["event"] == "truncated" for event in events), 1)
        self.assertIn(("first_tactic", "failed"), [(event["phase"], event["event"]) for event in events])
        self.assertIn(("pantograph_server_teardown", "started"), [(event["phase"], event["event"]) for event in events])
        self.assertIn(("pantograph_server_teardown", "completed"), [(event["phase"], event["event"]) for event in events])
        self.assertEqual(events[-1]["event"], "completed")

    def test_phase_log_clamps_requested_budget_to_reservation_minimum(self):
        diagnostics = PhaseDiagnostics("a" * 64, stream=io.StringIO(), max_events=2)
        self.assertEqual(diagnostics.max_events, 5)
        self.assertEqual(
            diagnostics.regular_event_limit,
            1,
        )

    def test_phase_log_reserves_unscoped_bridge_error_after_saturation(self):
        stream = io.StringIO()
        diagnostics = PhaseDiagnostics("d" * 64, stream=stream, max_events=6)
        diagnostics.event("first_tactic", "started", attempt=1)
        diagnostics.event("first_tactic", "returned", attempt=1)
        diagnostics.event("tactic_call", "started", attempt=2)
        diagnostics.event("bridge_error", "emitted", failure_phase="unscoped", exception_class="RuntimeError")
        diagnostics.event("pantograph_server_teardown", "started")
        diagnostics.event("pantograph_server_teardown", "completed")

        events = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual(len(events), 6)
        self.assertLessEqual(len(events), diagnostics.max_events)
        self.assertEqual(sum(event["event"] == "truncated" for event in events), 1)
        self.assertIn(("bridge_error", "emitted"), [(event["phase"], event["event"]) for event in events])
        self.assertIn(("pantograph_server_teardown", "completed"), [(event["phase"], event["event"]) for event in events])

    def test_measured_context_manager_records_startup_and_teardown(self):
        stream = io.StringIO()
        diagnostics = PhaseDiagnostics("b" * 64, stream=stream)

        class FakeServerContext:
            def __enter__(self):
                return "fake-server"

            def __exit__(self, exc_type, exc, traceback):
                return False

        with measured_context_manager(FakeServerContext, diagnostics, "pantograph_server") as server:
            self.assertEqual(server, "fake-server")

        events = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual(
            [(event["phase"], event["event"]) for event in events],
            [
                ("pantograph_server_startup", "started"),
                ("pantograph_server_startup", "completed"),
                ("pantograph_server_teardown", "started"),
                ("pantograph_server_teardown", "completed"),
            ],
        )

    def test_measured_context_manager_records_startup_failure_without_exit(self):
        stream = io.StringIO()
        diagnostics = PhaseDiagnostics("c" * 64, stream=stream)

        class FailingServerContext:
            def __enter__(self):
                raise RuntimeError("startup failed")

            def __exit__(self, exc_type, exc, traceback):
                raise AssertionError("exit must not run when enter fails")

        with self.assertRaisesRegex(RuntimeError, "startup failed"):
            with measured_context_manager(FailingServerContext, diagnostics, "pantograph_server"):
                self.fail("startup failure should not yield")

        events = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual(
            [(event["phase"], event["event"]) for event in events],
            [("pantograph_server_startup", "started"), ("pantograph_server_startup", "failed")],
        )

    def test_server_startup_failure_closes_the_child_and_preserves_phase_trace(self):
        stream = io.StringIO()
        diagnostics = PhaseDiagnostics("e" * 64, stream=stream)

        class ChildProcess:
            def __init__(self):
                self.returncode = None
                self.terminate_calls = 0
                self.kill_calls = 0
                self.wait_calls = 0

            def terminate(self):
                self.terminate_calls += 1

            def kill(self):
                self.kill_calls += 1
                self.returncode = -9

            async def wait(self):
                self.wait_calls += 1
                await asyncio.sleep(0)
                if self.terminate_calls:
                    self.returncode = -15
                return self.returncode

        child = ChildProcess()

        class UnreadyServer:
            instances = []

            def __init__(self, **kwargs):
                self.kwargs = kwargs
                self.close_calls = 0
                self.proc = child
                self.__class__.instances.append(self)

            async def restart_async(self):
                raise RuntimeError("Server failed to emit ready signal in time")

            def _close(self):
                self.close_calls += 1
                self.proc.terminate()
                self.proc = None

        with self.assertRaisesRegex(RuntimeError, "ready signal"):
            with measured_context_manager(
                lambda: start_pantograph_server(UnreadyServer, diagnostics, timeout=20),
                diagnostics,
                "pantograph_server",
            ):
                self.fail("unready server must not be yielded")

        self.assertEqual(len(UnreadyServer.instances), 1)
        server = UnreadyServer.instances[0]
        self.assertIs(server.kwargs["_sync_init"], False)
        self.assertEqual(server.close_calls, 1)
        self.assertEqual(child.terminate_calls, 1)
        self.assertEqual(child.wait_calls, 1)
        self.assertEqual(child.returncode, -15)
        self.assertEqual(child.kill_calls, 0)
        events = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual(
            [(event["phase"], event["event"]) for event in events],
            [
                ("pantograph_server_startup", "started"),
                ("pantograph_server_teardown", "started"),
                ("pantograph_server_teardown", "completed"),
                ("pantograph_server_startup", "failed"),
            ],
        )

    def test_server_startup_cleanup_kills_child_if_termination_wait_expires(self):
        stream = io.StringIO()
        diagnostics = PhaseDiagnostics("f" * 64, stream=stream)

        class ChildProcess:
            def __init__(self):
                self.returncode = None
                self.terminate_calls = 0
                self.kill_calls = 0
                self.wait_calls = 0

            def terminate(self):
                self.terminate_calls += 1

            def kill(self):
                self.kill_calls += 1
                self.returncode = -9

            async def wait(self):
                self.wait_calls += 1
                if not self.kill_calls:
                    await asyncio.sleep(1)
                return self.returncode

        child = ChildProcess()

        class UnreadyServer:
            def __init__(self, **kwargs):
                self.proc = child

            async def restart_async(self):
                raise RuntimeError("Server failed to emit ready signal in time")

            def _close(self):
                self.proc.terminate()
                self.proc = None

        with mock.patch.object(pantograph_search, "SERVER_SHUTDOWN_GRACE_SECONDS", 0.001):
            with mock.patch.object(pantograph_search, "SERVER_SHUTDOWN_KILL_WAIT_SECONDS", 0.1):
                with self.assertRaisesRegex(RuntimeError, "ready signal"):
                    start_pantograph_server(UnreadyServer, diagnostics, timeout=20)

        self.assertEqual(child.terminate_calls, 1)
        self.assertEqual(child.kill_calls, 1)
        self.assertEqual(child.returncode, -9)
        self.assertEqual(child.wait_calls, 2)

    def test_server_startup_ready_and_options_ack_share_one_wall_deadline(self):
        class ControlledClock:
            def __init__(self):
                self.current = 100.0

            def monotonic(self):
                return self.current

            def advance(self, seconds):
                self.current += seconds

        clock = ControlledClock()
        options_ack_timeouts = []

        class ChildProcess:
            def __init__(self):
                self.returncode = None
                self.terminate_calls = 0

            def terminate(self):
                self.terminate_calls += 1

            def kill(self):
                self.returncode = -9

            async def wait(self):
                if self.terminate_calls:
                    self.returncode = -15
                return self.returncode

        child = ChildProcess()

        class SlowHandshakeServer:
            def __init__(self, **kwargs):
                self.timeout = kwargs["timeout"]
                self.proc = child
                self.close_calls = 0

            async def restart_async(self):
                await asyncio.sleep(0)
                clock.advance(0.012)

            async def run_async(self, command, payload):
                self.asserted_command = command
                options_ack_timeouts.append(self.timeout)
                acknowledgement_duration = 0.009
                clock.advance(acknowledgement_duration)
                if acknowledgement_duration > self.timeout:
                    raise TimeoutError("options acknowledgement exceeded its remaining startup budget")
                return {}

            def _close(self):
                self.close_calls += 1
                child.terminate()
                self.proc = None

        with mock.patch.object(pantograph_search.time, "monotonic", side_effect=clock.monotonic):
            with mock.patch.object(pantograph_search, "SERVER_SHUTDOWN_GRACE_SECONDS", 0.05):
                with self.assertRaises(TimeoutError):
                    start_pantograph_server(
                        SlowHandshakeServer,
                        PhaseDiagnostics("1" * 64, stream=io.StringIO()),
                        timeout=0.02,
                        options={"automaticMode": False},
                    )

        self.assertEqual(len(options_ack_timeouts), 1)
        self.assertGreater(options_ack_timeouts[0], 0)
        self.assertLess(options_ack_timeouts[0], 0.02)
        self.assertEqual(child.terminate_calls, 1)
        self.assertEqual(child.returncode, -15)

    def test_server_startup_rejects_nonempty_options_ack_and_reaps_child(self):
        class ChildProcess:
            def __init__(self):
                self.returncode = None
                self.terminate_calls = 0

            def terminate(self):
                self.terminate_calls += 1

            def kill(self):
                self.returncode = -9

            async def wait(self):
                if self.terminate_calls:
                    self.returncode = -15
                return self.returncode

        child = ChildProcess()

        class BadAckServer:
            def __init__(self, **kwargs):
                self.timeout = kwargs["timeout"]
                self.proc = child

            async def restart_async(self):
                return None

            async def run_async(self, command, payload):
                return {"error": "option rejected"}

            def _close(self):
                child.terminate()
                self.proc = None

        with self.assertRaisesRegex(RuntimeError, "options acknowledgement"):
            start_pantograph_server(
                BadAckServer,
                PhaseDiagnostics("2" * 64, stream=io.StringIO()),
                timeout=1,
                options={"automaticMode": False},
            )
        self.assertEqual(child.terminate_calls, 1)
        self.assertEqual(child.returncode, -15)

    def test_diagnostic_detail_redacts_statement_and_paths(self):
        statement = "theorem localOnly : True"
        project = __import__("pathlib").Path(r"C:\private\lean-project")
        detail = sanitize_diagnostic_detail(
            RuntimeError(f"bad state for {statement} at {project}"),
            statement=statement,
            project_root=project,
        )
        self.assertNotIn(statement, detail)
        self.assertNotIn(str(project), detail)

    def test_main_emits_request_bound_search_and_server_teardown_phases(self):
        request = json.dumps({
            "statement": "True",
            "max_nodes": 8,
            "max_depth": 4,
            "lean_project_root": "project",
            "imports": ["Init"],
            "phase_budgets": pantograph_search.phase_budget_contract(),
            "retrieval_hints": [],
            "retrieval_output_sha256": "",
            "source_declaration_hints": [],
            "source_context_sha256": "",
        }).encode("utf-8")
        stdout = io.StringIO()
        stderr = io.StringIO()

        class FakeGoal:
            target = "True"
            variables = []

            def __str__(self):
                return "Goal(True)"

        class FakeGoalState:
            def __init__(self, solved):
                self.is_solved = solved
                self.goals = [] if solved else [FakeGoal()]

        class FakeServer:
            def __init__(self, **kwargs):
                self.timeout = kwargs["timeout"]

            async def restart_async(self):
                return None

            async def run_async(self, command, payload):
                return {}

            def _close(self):
                return None

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, traceback):
                return False

            def goal_start(self, statement):
                self.statement = statement
                return FakeGoalState(False)

            def goal_tactic(self, state, tactic, site):
                self.tactic = tactic
                return FakeGoalState(True)

            async def goal_tactic_async(self, state, tactic, site):
                self.tactic = tactic
                return FakeGoalState(True)

        original_identity = pantograph_search._RUNTIME_IDENTITY
        try:
            with tempfile.TemporaryDirectory() as temp:
                project = Path(temp) / "project"
                project.mkdir()
                (project / "lean-toolchain").write_text("leanprover/lean4:v4.33.1\n", encoding="utf-8")
                (project / "lakefile.toml").write_text('name = "synthetic"\n', encoding="utf-8")
                request = request.replace(b'"project"', json.dumps(str(project)).encode("utf-8"))
                fake_stdin = SimpleNamespace(buffer=io.BytesIO(request))
                with (
                    mock.patch.object(pantograph_search.sys, "stdin", fake_stdin),
                    mock.patch.object(pantograph_search.sys, "stdout", stdout),
                    mock.patch.object(pantograph_search.sys, "stderr", stderr),
                    mock.patch.object(pantograph_search, "resolve_lean_bin_dir", return_value=Path(temp)),
                    mock.patch.object(pantograph_search, "resolve_lean_path", return_value=("/synthetic/lean/path", ())),
                    mock.patch.object(pantograph_search, "capture_runtime_identity", return_value=None),
                    mock.patch.object(pantograph_search, "Server", FakeServer),
                ):
                    self.assertEqual(pantograph_search.main(), 0)
        finally:
            pantograph_search._RUNTIME_IDENTITY = original_identity

        response = json.loads(stdout.getvalue())
        self.assertEqual(response["status"], "solved")
        self.assertEqual(response["proof"], "by\n  trivial")
        events = [json.loads(line) for line in stderr.getvalue().splitlines() if line.startswith("{")]
        self.assertTrue(events)
        self.assertEqual({event["request_sha256"] for event in events}, {hashlib.sha256(request).hexdigest()})
        phase_events = [(event["phase"], event["event"]) for event in events]
        self.assertIn(("phase_budget_contract", "accepted"), phase_events)
        for required in [
            ("lean_environment_resolution", "started"),
            ("runtime_identity_capture", "completed"),
            ("pantograph_server_startup", "completed"),
            ("first_goal_creation", "completed"),
            ("first_tactic", "started"),
            ("first_tactic", "returned"),
            ("pantograph_server_teardown", "completed"),
        ]:
            self.assertIn(required, phase_events)

    def test_main_records_sanitized_goal_creation_failure_and_server_teardown(self):
        statement = "theorem localOnly : True"
        stdout = io.StringIO()
        stderr = io.StringIO()

        class FakeServer:
            def __init__(self, **kwargs):
                self.timeout = kwargs["timeout"]

            async def restart_async(self):
                return None

            async def run_async(self, command, payload):
                return {}

            def _close(self):
                return None

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, traceback):
                return False

            def goal_start(self, received_statement):
                raise RuntimeError(f"failed to initialize {received_statement} in {project}")

        original_identity = pantograph_search._RUNTIME_IDENTITY
        try:
            with tempfile.TemporaryDirectory() as temp:
                project = Path(temp) / "private-project"
                project.mkdir()
                (project / "lean-toolchain").write_text("leanprover/lean4:v4.33.1\n", encoding="utf-8")
                (project / "lakefile.toml").write_text('name = "synthetic"\n', encoding="utf-8")
                request = json.dumps({
                    "statement": statement,
                    "max_nodes": 8,
                    "max_depth": 4,
                    "lean_project_root": str(project),
                    "imports": ["Init"],
                    "phase_budgets": pantograph_search.phase_budget_contract(),
                    "retrieval_hints": [],
                    "retrieval_output_sha256": "",
                    "source_declaration_hints": [],
                    "source_context_sha256": "",
                }).encode("utf-8")
                fake_stdin = SimpleNamespace(buffer=io.BytesIO(request))
                with (
                    mock.patch.object(pantograph_search.sys, "stdin", fake_stdin),
                    mock.patch.object(pantograph_search.sys, "stdout", stdout),
                    mock.patch.object(pantograph_search.sys, "stderr", stderr),
                    mock.patch.object(pantograph_search, "resolve_lean_bin_dir", return_value=Path(temp)),
                    mock.patch.object(pantograph_search, "resolve_lean_path", return_value=("/synthetic/lean/path", ())),
                    mock.patch.object(pantograph_search, "capture_runtime_identity", return_value=None),
                    mock.patch.object(pantograph_search, "Server", FakeServer),
                ):
                    self.assertEqual(pantograph_search.main(), 0)
        finally:
            pantograph_search._RUNTIME_IDENTITY = original_identity

        response = json.loads(stdout.getvalue())
        self.assertEqual(response["status"], "error")
        self.assertEqual(response["error_class"], "RuntimeError")
        events = [json.loads(line) for line in stderr.getvalue().splitlines() if line.startswith("{")]
        failure = next(event for event in events if event.get("phase") == "first_goal_creation" and event.get("event") == "failed")
        self.assertEqual(failure["exception_class"], "RuntimeError")
        self.assertNotIn(statement, failure["exception_detail"])
        self.assertNotIn(str(project), failure["exception_detail"])
        self.assertIn(("pantograph_server_teardown", "completed"), [(event["phase"], event["event"]) for event in events])

    def test_search_deadline_starts_after_setup_and_initial_goal_and_still_bounds_search(self):
        class FakeClock:
            now = 0.0

            def __call__(self):
                return self.now

        class FakeGoal:
            target = "True"
            variables = []

            def __str__(self):
                return "Goal(True)"

        class FakeServer:
            instances = []

            def __init__(self, *, mode, **kwargs):
                self.mode = mode
                self.timeout = kwargs["timeout"]
                self.startup_timeout = self.timeout
                self.exit_calls = []
                self.__class__.instances.append(self)

            async def restart_async(self):
                return None

            async def run_async(self, command, payload):
                return {}

            def _close(self):
                return None

            def __enter__(self):
                if self.mode == "slow_setup":
                    clock.now = 140.0
                return self

            def __exit__(self, exc_type, exc, traceback):
                self.exit_calls.append((exc_type, exc))
                return False

            def goal_start(self, statement):
                if self.mode == "slow_setup":
                    clock.now = 180.0
                self.timeout_seen_at_goal_start = self.timeout
                return SimpleNamespace(is_solved=False, goals=[FakeGoal()])

            def goal_tactic(self, state, tactic, site):
                if self.mode == "late_solved":
                    clock.now += 2.0
                solved = self.mode in {"slow_setup", "late_solved"}
                return SimpleNamespace(is_solved=solved, goals=[] if solved else [FakeGoal()])

            async def goal_tactic_async(self, state, tactic, site):
                if self.mode == "malformed_server_error_near_deadline":
                    clock.now = 0.99
                    raise pantograph_search.ServerError("malformed protocol response")
                if self.mode == "server_timeout_near_deadline":
                    clock.now = 0.99
                    try:
                        raise asyncio.TimeoutError("server response timed out")
                    except asyncio.TimeoutError as cause:
                        raise pantograph_search.ServerError("server response timed out") from cause
                return self.goal_tactic(state, tactic, site)

        modes = (
            "slow_setup",
            "search_expires",
            "late_solved",
            "malformed_server_error_near_deadline",
            "server_timeout_near_deadline",
        )
        for mode in modes:
            with self.subTest(mode=mode):
                clock = FakeClock()
                FakeServer.instances = []
                stdout = io.StringIO()
                stderr = io.StringIO()
                original_identity = pantograph_search._RUNTIME_IDENTITY
                try:
                    with tempfile.TemporaryDirectory() as temp:
                        project = Path(temp) / "project"
                        project.mkdir()
                        (project / "lean-toolchain").write_text("leanprover/lean4:v4.33.1\n", encoding="utf-8")
                        (project / "lakefile.toml").write_text('name = "synthetic"\n', encoding="utf-8")
                        with mock.patch.object(pantograph_search, "SEARCH_TIMEOUT_SECONDS", 1):
                            request = json.dumps({
                                "statement": "True",
                                "max_nodes": 8,
                                "max_depth": 4,
                                "lean_project_root": str(project),
                                "imports": ["Init"],
                                "phase_budgets": pantograph_search.phase_budget_contract(),
                                "retrieval_hints": [],
                                "retrieval_output_sha256": "",
                                "source_declaration_hints": [],
                                "source_context_sha256": "",
                            }).encode("utf-8")
                            fake_stdin = SimpleNamespace(buffer=io.BytesIO(request))
                            with (
                                mock.patch.object(pantograph_search.sys, "stdin", fake_stdin),
                                mock.patch.object(pantograph_search.sys, "stdout", stdout),
                                mock.patch.object(pantograph_search.sys, "stderr", stderr),
                                mock.patch.object(pantograph_search, "resolve_lean_bin_dir", return_value=Path(temp)),
                                mock.patch.object(pantograph_search, "resolve_lean_path", return_value=("/synthetic/lean/path", ())),
                                mock.patch.object(pantograph_search, "capture_runtime_identity", return_value=None),
                                mock.patch.object(pantograph_search, "Server", side_effect=lambda **kwargs: FakeServer(mode=mode, **kwargs)),
                                mock.patch.object(pantograph_search, "tactics_for_goal", side_effect=lambda goal_value, retrieval_hints=(), source_declaration_hints=(): (setattr(clock, "now", 2.0) or ("rfl",)) if mode == "search_expires" else ("rfl",)),
                                mock.patch.object(pantograph_search.time, "monotonic", side_effect=clock),
                            ):
                                self.assertEqual(pantograph_search.main(), 0)
                finally:
                    pantograph_search._RUNTIME_IDENTITY = original_identity

                output_lines = stdout.getvalue().splitlines()
                self.assertEqual(len(output_lines), 1)
                response = json.loads(output_lines[0])
                expected_status = (
                    "solved" if mode == "slow_setup"
                    else "error" if mode == "malformed_server_error_near_deadline"
                    else "unsolved"
                )
                self.assertEqual(response["status"], expected_status)
                if mode in {"search_expires", "late_solved", "server_timeout_near_deadline"}:
                    self.assertEqual(response["metrics"]["stop_reason"], "time_limit")
                elif mode == "slow_setup":
                    self.assertEqual(response["metrics"]["stop_reason"], "solved")
                else:
                    self.assertEqual(response["metrics"]["stop_reason"], "server_error")
                    self.assertEqual(response["error_class"], "ServerError")
                self.assertEqual(len(FakeServer.instances), 1)
                expected_exit = (
                    (pantograph_search.ServerError, FakeServer.instances[0].exit_calls[0][1])
                    if mode == "malformed_server_error_near_deadline"
                    else (None, None)
                )
                self.assertEqual(FakeServer.instances[0].exit_calls, [expected_exit])
                self.assertEqual(FakeServer.instances[0].startup_timeout, SERVER_STARTUP_TIMEOUT_SECONDS)
                self.assertEqual(FakeServer.instances[0].timeout_seen_at_goal_start, INITIAL_GOAL_TIMEOUT_SECONDS)
                events = [json.loads(line) for line in stderr.getvalue().splitlines() if line.startswith("{")]
                phase_events = [(event["phase"], event["event"]) for event in events]
                expirations = [event for event in events if event.get("event") == "expired"]
                self.assertEqual(
                    len(expirations),
                    1 if mode in {"search_expires", "late_solved", "server_timeout_near_deadline"} else 0,
                    events,
                )
                if expirations:
                    if mode == "late_solved":
                        expected_checkpoint = "tactic_return"
                    elif mode == "server_timeout_near_deadline":
                        expected_checkpoint = "tactic_server_timeout"
                    else:
                        expected_checkpoint = "tactic_loop"
                    self.assertEqual(expirations[0].get("checkpoint"), expected_checkpoint)
                if mode == "late_solved":
                    self.assertIn(("first_tactic", "discarded_after_deadline"), phase_events)
                    discarded = next(
                        event for event in events
                        if event.get("phase") == "first_tactic"
                        and event.get("event") == "discarded_after_deadline"
                    )
                    self.assertIs(discarded.get("solved"), True)
                if mode == "server_timeout_near_deadline":
                    self.assertIn(("first_tactic", "timed_out"), phase_events)
                if mode != "malformed_server_error_near_deadline":
                    self.assertNotIn("server_error", response["metrics"]["stop_reason"])
                self.assertIn(("pantograph_server_teardown", "completed"), [(event["phase"], event["event"]) for event in events])


if __name__ == "__main__":
    unittest.main()

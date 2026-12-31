"""Guard the Render blueprint against a container that never runs start-render.sh."""

from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch

from mathcase.connect import registered_replay


ROOT = Path(__file__).resolve().parents[1]


class RenderManifestTests(unittest.TestCase):
    def test_main_host_uses_render_entrypoint_and_required_settings(self):
        text = (ROOT / "render.yaml").read_text(encoding="utf-8")
        required = {
            "runtime": r"runtime:\s*docker",
            "plan": r"plan:\s*starter",
            "branch": r"branch:\s*main",
            "auto_deploy": r"autoDeployTrigger:\s*commit\b",
            "context": r"dockerContext:\s*\.",
            "dockerfile": r"dockerfilePath:\s*\./deploy/mcp-http/Dockerfile",
            "command": r"dockerCommand:\s*/app/start-render\.sh",
            "health": r"healthCheckPath:\s*/healthz",
            "disk": r"disk:\s*\n\s*name:\s*mathcase-pipeline\s*\n\s*mountPath:\s*/var/lib/mathcase\s*\n\s*sizeGB:\s*1",
            "toolset": r"key:\s*MATHCASE_MCP_TOOLSET\s*\n\s*value:\s*extended",
            "pipeline_store": r"key:\s*MATHCASE_PIPELINE_STORE\s*\n\s*value:\s*/var/lib/mathcase/pipeline",
            "debug_token": r"key:\s*MATHCASE_DEBUG_TOKEN\s*\n\s*generateValue:\s*true",
        }
        for name, pattern in required.items():
            with self.subTest(name=name):
                self.assertRegex(text, re.compile(pattern))

    def test_image_contains_pinned_lean_core_and_store_entrypoint(self):
        dockerfile = (ROOT / "deploy" / "mcp-http" / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("lean-${LEAN_VERSION}-linux.tar.zst", dockerfile)
        self.assertIn("890afd185370f85666025b883914ab4f4b339136f8c96167b69cfb62aecaf235", dockerfile)
        self.assertIn("lean --version", dockerfile)
        self.assertIn("lean --stdin </dev/null", dockerfile)
        self.assertIn("/var/lib/mathcase/pipeline", dockerfile)

    def test_image_fetches_the_pinned_formal_index_into_the_directory_the_service_reads(self):
        from mathcase.connect import research_evidence

        dockerfile = (ROOT / "deploy" / "mcp-http" / "Dockerfile").read_text(encoding="utf-8")
        directory = research_evidence.FORMAL_INDEX_DIRECTORY.as_posix()
        fetch = "r.fetch_formal_index(Path(r.FORMAL_INDEX_DIRECTORY))"
        self.assertEqual(dockerfile.count(fetch), 1)
        self.assertIn("chmod -R a+rX " + directory, dockerfile)
        # The fetch runs after the code that defines it is copied in, and before the
        # service drops to its non-root user; a failed fetch fails the build.
        self.assertLess(dockerfile.index("COPY mathcase/ mathcase/"), dockerfile.index(fetch))
        self.assertLess(dockerfile.index(fetch), dockerfile.index("USER 1000:1000"))
        workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
        self.assertIn('"status":"fetched"', workflow)

    def test_image_carries_the_scripts_of_exactly_the_packages_the_host_runs_live(self):
        # Build the file tree the Dockerfile copies (the reproduction files only), point the replay
        # adapter at it, and ask which packages it then calls live. A live package whose script is
        # missing from the image used to fail on the host with "could not be normalized".
        dockerfile = (ROOT / "deploy" / "mcp-http" / "Dockerfile").read_text(encoding="utf-8")
        sources = []
        for line in dockerfile.splitlines():
            match = re.match(r"COPY\s+(?:--\S+\s+)*(.+)$", line.strip())
            if match:
                sources.extend(match.group(1).split()[:-1])
        with tempfile.TemporaryDirectory() as raw:
            image = Path(raw)
            for source in sources:
                path = ROOT / source
                if source.startswith("reproduction/") and path.is_file():
                    (image / source).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(path, image / source)
            with patch.object(registered_replay, "ROOT", image):
                live = {package_id for package_id in registered_replay.FLAGSHIPS if registered_replay.is_live(package_id)}
                self.assertTrue((image / "reproduction" / "riemann-source-audit-v1" / "check_sources.py").is_file())
        self.assertEqual(
            live,
            {"ising-fixed-density-log-concavity-v1", "ramsey-r66-paley101-v1", "riemann-source-audit-v1"},
        )
        ignore = (ROOT / "deploy" / "mcp-http" / "Dockerfile.dockerignore").read_text(encoding="utf-8")
        self.assertIn("!reproduction/riemann-source-audit-v1/check_sources.py", ignore)

    def test_host_image_reads_the_saved_associativity_trace_and_refuses_missing_inputs(self):
        from mathcase.connect import fraction_server, recorded_lean

        recipe = ROOT / "deploy/mcp-http/Dockerfile"
        allowed = set(recipe.with_suffix(".dockerignore").read_text(encoding="utf-8").splitlines())
        packet = "proofs/r0b/teaching-trace-v1/"
        with tempfile.TemporaryDirectory() as raw:
            # Copy only trace inputs named in both the context allowlist and the image recipe.
            image = Path(raw)
            for line in recipe.read_text(encoding="utf-8").splitlines():
                if line.startswith("COPY ") and line.split()[-1] == packet:
                    for source in line.split()[1:-1]:
                        if "!" + source in allowed:
                            shutil.copyfile(ROOT / source, image / Path(source).name)
            with patch.object(recorded_lean, "RECEIPT", image / "trace-receipt.json"):
                def read():
                    return fraction_server.mathcase_get_evidence("r0b-nat-add-assoc-v1")

                result = read()
                self.assertIn("data", result, result.get("code"))
                self.assertEqual(result["data"]["lean_status"], "NOT_RUN_ON_HOST")
                self.assertEqual(len(result["data"]["trace_receipt"]["runs"]["R0bTrace.lean"]["checkpoints"]), 3)
                for name in ("public-r0b-receipt.json", "MathCaseR0b.lean.stdout.jsonl"):
                    with self.subTest(missing=name):
                        (image / name).unlink()
                        try:
                            refused = read()
                            self.assertTrue(refused["refused"])
                            self.assertEqual(refused["code"], "LEAN_TRACE_UNAVAILABLE")
                        finally:
                            shutil.copyfile(ROOT / packet / name, image / name)

    def test_host_verification_workflow_waits_for_render_commit(self):
        workflow = (ROOT / ".github" / "workflows" / "verify-host.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_run:", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("vars.MATHCASE_HOST_AUTODEPLOY", workflow)
        self.assertIn('== \'on\'', workflow)
        self.assertIn("github.event_name == 'workflow_dispatch'", workflow)
        self.assertIn("github.event_name == 'workflow_run'", workflow)
        self.assertIn("github.sha", workflow)
        self.assertIn("workflows: [Public tests]", workflow)
        self.assertIn("github.event.workflow_run.head_sha", workflow)
        self.assertIn("https://mathcase-mcp.onrender.com/healthz", workflow)
        self.assertIn("Render did not serve", workflow)
        self.assertIn("verify_hosted.py", workflow)

    def test_host_verification_runs_every_six_hours_without_the_autodeploy_variable(self):
        workflow = (ROOT / ".github" / "workflows" / "verify-host.yml").read_text(encoding="utf-8")
        self.assertIn("schedule:", workflow)
        self.assertRegex(workflow, r"cron: '\d+ \*/6 \* \* \*'")
        scheduled = workflow.split("\n  scheduled:\n", 1)[1]
        self.assertIn("if: github.event_name == 'schedule'", scheduled)
        self.assertNotIn("MATHCASE_HOST_AUTODEPLOY", scheduled)
        self.assertIn("deploy/mcp-http/verify_hosted.py https://mathcase-mcp.onrender.com/mcp", scheduled)
        # The scheduled run is not the post-merge run: the first job must never fire for it.
        first_job = workflow.split("\n  scheduled:\n", 1)[0]
        self.assertNotIn("github.event_name == 'schedule'", first_job)


if __name__ == "__main__":
    unittest.main()

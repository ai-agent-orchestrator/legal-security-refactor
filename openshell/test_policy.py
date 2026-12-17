"""Policy-as-code checks for the one OpenShell sandbox (problem 2: egress and read-only files).

The policy is fixed when the sandbox is created, so a mistake here would ship silently.
These checks fail the image build instead.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

import yaml

POLICY = yaml.safe_load((Path(__file__).with_name("policy.yaml")).read_text(encoding="utf-8"))


def under(path: str, parent: str) -> bool:
    return path == parent or path.startswith(parent.rstrip("/") + "/")


class SandboxPolicyTests(unittest.TestCase):
    def test_no_outbound_network_rule_exists(self):
        # Egress allow-list: empty. The model, if one is ever attached, is reached only through
        # OpenShell's inference.local gateway, which needs no network rule and holds the key itself.
        self.assertEqual(POLICY["network_policies"], {})

    def test_only_tmp_is_writable(self):
        files = POLICY["filesystem_policy"]
        self.assertEqual(sorted(files["read_write"]), ["/dev/null", "/tmp"])
        self.assertFalse(files["include_workdir"])

    def test_application_and_runtime_are_read_only(self):
        read_only = POLICY["filesystem_policy"]["read_only"]
        for path in ("/opt/legal", "/opt/java", "/usr", "/etc"):
            self.assertIn(path, read_only)
        writable = POLICY["filesystem_policy"]["read_write"]
        self.assertFalse([p for p in read_only for w in writable if under(p, w) or under(w, p)])

    def test_sandbox_refuses_to_start_without_landlock_and_runs_unprivileged(self):
        self.assertEqual(POLICY["landlock"]["compatibility"], "hard_requirement")
        self.assertEqual((POLICY["process"]["run_as_user"], POLICY["process"]["run_as_group"]),
                         ("10001", "10001"))


# Pinned so that the one-box default cannot change unnoticed. Line endings are normalized.
DEFAULT_POLICY_SHA256 = "07fd610a0bc4fdd7dcf1c4925f4b0305a05b30acefaf1ff1f41669fe088ab084"


def load(name):
    return yaml.safe_load(Path(__file__).with_name(name).read_text(encoding="utf-8"))


class TwoBoxPolicyTests(unittest.TestCase):
    def test_web_and_ai_keep_landlock_and_uid(self):
        for name in ("policy-web.yaml", "policy-ai.yaml"):
            with self.subTest(name=name):
                box = load(name)
                self.assertEqual(box["landlock"], POLICY["landlock"])
                self.assertEqual(box["process"], POLICY["process"])
                self.assertEqual(box["network_policies"], {})

    def test_web_and_ai_read_write_only_tmp(self):
        for name in ("policy-web.yaml", "policy-ai.yaml"):
            with self.subTest(name=name):
                self.assertEqual(load(name)["filesystem_policy"], POLICY["filesystem_policy"])

    def test_default_policy_unchanged(self):
        text = Path(__file__).with_name("policy.yaml").read_text(encoding="utf-8")
        self.assertEqual(sha256(text.encode("utf-8")).hexdigest(), DEFAULT_POLICY_SHA256)


class CheckoutFileTests(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def read(self, name):
        return (self.ROOT / name).read_text(encoding="utf-8")

    def test_verify_script_has_no_policy_set(self):
        self.assertNotRegex(self.read("openshell/verify.sh"), r"policy\s+(set|update)")

    def test_verify_script_cleans_up_sandbox(self):
        script = self.read("openshell/verify.sh")
        self.assertIn("trap cleanup EXIT", script)
        self.assertIn('openshell sandbox delete "$NAME"', script)

    def test_verify_reads_security_events_from_application_json(self):
        shell = shutil.which("sh")
        if shell is None:
            self.skipTest("POSIX shell is required")
        script = self.read("openshell/verify.sh")
        function = re.search(r"(?ms)^audit_chain\(\) \{\n.*?^\}", script)
        self.assertIsNotNone(function)

        def record(event, previous):
            payload = {"event": event, "prev": previous}
            canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
            payload["hash"] = sha256((previous + canonical).encode()).hexdigest()
            return payload

        start = record("chain_start", "0" * 64)
        event = record("security", start["hash"])
        with tempfile.TemporaryDirectory() as directory:
            app_log = Path(directory, "app.log")
            command = 'inside() { cat "$APP_LOG"; }\n' + function.group(0) + "\naudit_chain\n"
            env = {**os.environ, "WORK": directory, "APP_LOG": str(app_log)}
            for lines, expected in (([start, event], 0), ([start], 1)):
                app_log.write_text("uvicorn startup\n" + "".join(json.dumps(line) + "\n" for line in lines),
                                   encoding="utf-8")
                run = subprocess.run([shell], input=command, text=True, capture_output=True,
                                     env=env, cwd=self.ROOT, timeout=5)
                self.assertEqual(run.returncode, expected, run.stderr)

    def test_every_from_is_digest_pinned(self):
        source = self.read("Dockerfile")
        stages = set(re.findall(r"(?m)^FROM \S+ AS (\S+)", source))
        contexts = {"legal_source", "fastapi_source"}
        images = re.findall(r"(?m)^(?:FROM |COPY --from=)(\S+)", source)
        external = [image for image in images if image not in stages | contexts]
        self.assertEqual(len(external), 6, external)
        for image in external:
            with self.subTest(image=image):
                self.assertRegex(image, r":[^@]+@sha256:[0-9a-f]{64}$")

    def test_actions_pinned_by_sha(self):
        workflows = sorted((self.ROOT / ".github" / "workflows").glob("*.yml"))
        used = [name for path in workflows
                for name in re.findall(r"\buses:\s*(\S+)", path.read_text(encoding="utf-8"))]
        self.assertTrue(used)
        for name in used:
            with self.subTest(action=name):
                self.assertRegex(name, r"@[0-9a-f]{40}$")


class StartAppSourceTests(unittest.TestCase):
    @unittest.skipIf(shutil.which("sh") is None, "needs a POSIX shell")
    def test_start_web_requires_ai_url(self):
        dockerfile = Path(__file__).resolve().parents[1] / "Dockerfile"
        match = re.search(r"(?ms)<<'START_WEB' /opt/legal/start-web\n(.*?)^START_WEB$",
                          dockerfile.read_text(encoding="utf-8"))
        self.assertIsNotNone(match)
        environment = {key: value for key, value in os.environ.items() if key != "LEGAL_AI_URL"}
        for extra in ({}, {"LEGAL_AI_URL": ""}):
            result = subprocess.run([shutil.which("sh")], input=match.group(1).encode("utf-8"),
                                    env=environment | extra, capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 2, result.stderr.decode(errors="replace"))

    def test_start_app_real_model_sets_b_values(self):
        dockerfile = Path(__file__).resolve().parents[1] / "Dockerfile"
        source = dockerfile.read_text(encoding="utf-8")
        match = re.search(r"(?ms)^COPY[^\n]*<<'START_APP' /opt/legal/start-app\n(.*?)^START_APP$", source)
        self.assertIsNotNone(match, "Dockerfile must contain the start-app heredoc")
        script = match.group(1)
        shell = shutil.which("sh")
        if shell is not None:
            result = subprocess.run([shell, "-n"], input=script.encode("utf-8"),
                                    capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        # Source assertions also run on Windows without a POSIX shell.
        setup = script.split(" -m uvicorn ", 1)[0]
        self.assertIn("--real-model", setup)
        self.assertRegex(setup, r"\bexit\s+2\b")
        self.assertRegex(setup, r"\bFAKE_LLM=true\b")
        for assignment in (
            "FAKE_LLM=false", "OPENAI_BASE_URL=https://inference.local/v1",
            'GENERATION_CONCURRENT="$slots"', 'GENERATION_WAITERS="$((slots * 2))"', "GENERATION_WAIT_SECONDS=8",
            "OPENAI_TIMEOUT_SECONDS=15", "GENERATION_TIMEOUT_SECONDS=18",
        ):
            with self.subTest(assignment=assignment):
                self.assertRegex(setup, re.escape(assignment) + r"(?=[\s'\";]|$)")
        # Slots come from LEGAL_GENERATION_SLOTS and default to 4 until a real-model run measures more.
        self.assertIn('slots="${LEGAL_GENERATION_SLOTS:-4}"', setup)
        self.assertRegex(setup, r"\bREQUIRE_SESSION_ID=true\b")
        # The AI box keeps no intake: client text lives only in the web side's records.
        self.assertRegex(setup, r"\bINTAKE_STORE_ENABLED=false\b")
        # The audit signing key reaches only the AI side; the web keys reach only Spring.
        self.assertNotRegex(script, r"(?m)^JWT_SECRET=\S+ (exec )?/opt/java")
        self.assertIn("28000", setup)
        self.assertIn("-Dlegal.guidance.timeout-ms=", script)

    @unittest.skipIf(shutil.which("sh") is None or shutil.which("base64") is None, "needs a POSIX shell")
    def test_web_store_keeps_records_only_with_both_settings(self):
        source = (Path(__file__).resolve().parents[1] / "Dockerfile").read_text(encoding="utf-8")
        match = re.search(r"(?ms)<<'WEB_STORE' /opt/legal/web-store\n(.*?)^WEB_STORE$", source)
        self.assertIsNotNone(match, "Dockerfile must contain the web-store heredoc")
        for launcher in ("START_APP", "START_WEB"):
            body = re.search(rf"(?ms)<<'{launcher}' .*?\n(.*?)^{launcher}$", source).group(1)
            with self.subTest(launcher=launcher):
                self.assertIn(". /opt/legal/web-store", body)
                self.assertIn('JWT_SECRET="$web_jwt_secret"', body)
                self.assertIn('${web_db_url:+"-Dspring.datasource.url=$web_db_url"}', body)
        probe = match.group(1) + '\nprintf "%s|%s" "$web_db_url" "${#web_jwt_secret}"\n'
        base = {key: value for key, value in os.environ.items()
                if key not in ("LEGAL_DB_PATH", "LEGAL_JWT_SECRET")}

        def run(**extra):
            return subprocess.run([shutil.which("sh"), "-eu"], input=probe.encode("utf-8"),
                                  env=base | extra, capture_output=True, timeout=5)

        demo = run()
        self.assertEqual(demo.returncode, 0, demo.stderr)
        self.assertTrue(demo.stdout.decode().startswith("|"))
        self.assertIn(b"WARNING demo mode", demo.stderr)
        kept = run(LEGAL_DB_PATH="/data/legal", LEGAL_JWT_SECRET="QUJD" * 11)
        self.assertEqual(kept.returncode, 0, kept.stderr)
        self.assertTrue(kept.stdout.decode().startswith("jdbc:h2:file:/data/legal;"))
        self.assertNotIn(b"WARNING", kept.stderr)
        for bad in ({"LEGAL_JWT_SECRET": "c2hvcnQ="}, {"LEGAL_DB_PATH": "relative/db"},
                    {"LEGAL_DB_PATH": "/data/a;INIT=RUNSCRIPT FROM 'x'"}):
            with self.subTest(bad=bad):
                self.assertEqual(run(**bad).returncode, 2)


def load_tests(loader, tests, pattern):
    # fastapi-test copies only policy.yaml and this module, before legal-app
    # creates start-app. Run the source check in checkout discovery, not in
    # the policy-only Docker fixture where the launcher source is unavailable.
    suite = loader.loadTestsFromTestCase(SandboxPolicyTests)
    suite.addTests(loader.loadTestsFromTestCase(TwoBoxPolicyTests))
    if Path(__file__).resolve().parent != Path("/tmp/sandbox-policy"):
        suite.addTests(loader.loadTestsFromTestCase(StartAppSourceTests))
        suite.addTests(loader.loadTestsFromTestCase(CheckoutFileTests))
    return suite


if __name__ == "__main__":
    unittest.main()

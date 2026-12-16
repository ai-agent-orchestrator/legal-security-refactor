"""Policy-as-code checks for the one OpenShell sandbox (problem 2: egress and read-only files).

The policy is fixed when the sandbox is created, so a mistake here would ship silently.
These checks fail the image build instead.
"""
from pathlib import Path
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


if __name__ == "__main__":
    unittest.main()

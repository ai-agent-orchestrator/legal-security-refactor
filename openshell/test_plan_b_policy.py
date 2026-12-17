import unittest

from render_plan_b import render
from test_policy import POLICY, load


class PlanBSplitPolicyTest(unittest.TestCase):
    def test_scope_and_baseline(self):
        web, ai = render(load("policy-web.yaml"), load("policy-ai.yaml"),
                         ("ai.private.test", "10.22.4.25"), ("redis.private.test", "10.22.4.26"), "10.22.4.27")
        self.assertEqual(web["filesystem_policy"], POLICY["filesystem_policy"])
        self.assertEqual(ai["filesystem_policy"], POLICY["filesystem_policy"])
        self.assertEqual(web["network_policies"]["legal_ai"]["endpoints"], [{
            "host": "ai.private.test", "port": 8000, "protocol": "tcp", "allowed_ips": ["10.22.4.25/32"],
        }])
        self.assertEqual([(e["host"], e["port"], e["allowed_ips"])
                          for e in ai["network_policies"]["legal_dependencies"]["endpoints"]],
                         [("redis.private.test", 6379, ["10.22.4.26/32"]),
                          ("inference.local", 443, ["10.22.4.27/32"])])
        self.assertEqual(POLICY["network_policies"], {})

    def test_invalid_hosts_and_non_private_addresses_are_refused(self):
        for host, ip in (("*.private.test", "10.0.0.1"), ("ai.private.test", "127.0.0.1"),
                         ("ai.private.test", "8.8.8.8"), ("ai.private.test", "169.254.169.254")):
            with self.subTest(host=host, ip=ip), self.assertRaises(ValueError):
                render(load("policy-web.yaml"), load("policy-ai.yaml"),
                       (host, ip), ("redis.private.test", "10.0.0.2"), None)

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest


VERIFIER = Path(__file__).with_name("verify_audit_chain.py")
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}
HIDDEN_TEXT = "합성 원문 010-0000-0000"
HIDDEN_SESSION = "private-session"
PRODUCER = """
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from app.security.context import Envelope, RequestContext
from app.security.session_actions import audit_line

def log(value):
    context = RequestContext.create("private-session", "test:1", "guidance")
    envelope = Envelope.bind(context, "합성 원문 010-0000-0000")
    audit_line(envelope, stage="input", reason="TEST_REASON", outcome="RECORDED")
"""


class AuditChainTest(unittest.TestCase):
    def records(self, *, threaded=False):
        if threaded:
            workload = """
barrier = Barrier(20)
def concurrent_log(value):
    barrier.wait()
    log(value)
with ThreadPoolExecutor(max_workers=20) as pool:
    list(pool.map(concurrent_log, range(20)))
"""
        else:
            workload = """
for index in range(3):
    log(index)
"""
        result = subprocess.run([sys.executable, "-c", PRODUCER + workload],
                                check=True, capture_output=True, encoding="utf-8", env=ENV)
        return result.stdout.splitlines()

    def verify(self, lines):
        return subprocess.run([sys.executable, str(VERIFIER)], input="\n".join(lines) + "\n",
                              capture_output=True, encoding="utf-8", env=ENV)

    def test_chain_verifies(self):
        lines = self.records()
        self.assertEqual(json.loads(lines[0])["event"], "chain_start")
        self.assertEqual(json.loads(lines[0])["prev"], "0" * 64)
        result = self.verify(["ordinary log line", *lines, '{"event":"other"}'])
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_edit_one_line_detected(self):
        lines = self.records()
        changed = json.loads(lines[1])
        changed["reasonCode"] = "EDITED"
        lines[1] = json.dumps(changed)
        result = self.verify(lines)
        self.assertEqual(result.returncode, 1)
        self.assertIn("2", result.stderr)

    def test_deleted_line_detected(self):
        lines = self.records()
        for index in (0, 2):
            with self.subTest(index=index):
                result = self.verify(lines[:index] + lines[index + 1:])
                self.assertEqual(result.returncode, 1)

    def test_no_raw_text_in_any_field(self):
        lines = self.records()
        for line in lines:
            self.assertNotIn(HIDDEN_TEXT, line)
            self.assertNotIn("010-0000-0000", line)
            self.assertNotIn(HIDDEN_SESSION, line)
        self.assertRegex(json.loads(lines[1])["session"], r"^[a-f0-9]{12}$")

    def test_threads_keep_chain(self):
        lines = self.records(threaded=True)
        self.assertEqual(len(lines), 21)
        result = self.verify(lines)
        self.assertEqual(result.returncode, 0, result.stderr)

"""Signed audit chains, log anchors for the audit file, and audit failures that do not fail a request."""
import base64
import json
import logging
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from app.security.operations_audit import OperationsAudit

VERIFIER = Path(__file__).with_name("verify_audit_chain.py")
KEY = base64.b64encode(b"k" * 32).decode()
OTHER_KEY = base64.b64encode(b"o" * 32).decode()
PRODUCER = """
from app.security.context import Envelope, RequestContext
from app.security.session_actions import audit_line
for index in range(3):
    context = RequestContext.create("private-session", "test:1", "guidance")
    audit_line(Envelope.bind(context, "합성 원문"), stage="input", reason="TEST_REASON", outcome="RECORDED")
"""


def env(key):
    values = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    values.pop("AUDIT_HMAC_KEY", None)
    if key:
        values["AUDIT_HMAC_KEY"] = key
    return values


class SignedLogChainTest(unittest.TestCase):
    def produce(self, key):
        return subprocess.run([sys.executable, "-c", PRODUCER], check=True, capture_output=True,
                              encoding="utf-8", env=env(key)).stdout.splitlines()

    def verify(self, lines, key):
        return subprocess.run([sys.executable, str(VERIFIER)], input="\n".join(lines) + "\n",
                              capture_output=True, encoding="utf-8", env=env(key)).returncode

    def test_signed_chain_needs_the_same_key(self):
        lines = self.produce(KEY)
        self.assertIs(json.loads(lines[0])["signed"], True)
        self.assertEqual(self.verify(lines, KEY), 0)
        self.assertEqual(self.verify(lines, OTHER_KEY), 1)
        self.assertEqual(self.verify(lines, None), 1)

    def test_a_forged_unsigned_chain_fails_where_a_key_is_set(self):
        forged = self.produce(None)
        self.assertIs(json.loads(forged[0])["signed"], False)
        self.assertEqual(self.verify(forged, None), 0)
        self.assertEqual(self.verify(forged, KEY), 1)
        signed = self.produce(KEY)
        self.assertEqual(self.verify(signed + forged, KEY), 1)

    def test_an_edited_signed_line_fails_even_with_a_recomputed_plain_hash(self):
        lines = self.produce(KEY)
        record = json.loads(lines[1])
        record["reasonCode"] = "EDITED"
        lines[1] = json.dumps(record)
        self.assertEqual(self.verify(lines, KEY), 1)

    def test_a_bad_key_stops_the_producer(self):
        result = subprocess.run([sys.executable, "-c", PRODUCER], capture_output=True, encoding="utf-8",
                                env=env(base64.b64encode(b"short").decode()))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("at least 32 bytes", result.stderr)


class SignedOperationsFileTest(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.path = Path(self.directory.name) / "ops.sqlite"
        self.key = base64.b64decode(KEY)

    def tearDown(self):
        self.directory.cleanup()

    def test_anchor_in_the_log_catches_a_cut_tail(self):
        with self.assertLogs("legal.audit", level=logging.INFO) as logs:
            audit = OperationsAudit(self.path, self.key)
            for index in range(5):
                audit.record("security", reasonCode="TEST")
        anchors = [json.loads(line.split(":", 2)[2]) for line in logs.output]
        last = (anchors[-1]["rows"], anchors[-1]["digest"])
        self.assertEqual(audit.verify(last), 5)
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM audit WHERE id > 3")
        self.assertEqual(audit.verify(), 3)
        with self.assertRaisesRegex(ValueError, "missing"):
            audit.verify(last)

    def test_rewriting_the_file_needs_the_key(self):
        audit = OperationsAudit(self.path, self.key)
        audit.record("security", reasonCode="TEST")
        with sqlite3.connect(self.path) as db:
            payload = '{"event":"security","reasonCode":"EDITED"}'
            from hashlib import sha256
            db.execute("UPDATE audit SET payload = ?, digest = ? WHERE id = 1",
                       (payload, sha256(("0" * 64 + payload).encode()).hexdigest()))
        with self.assertRaisesRegex(ValueError, "row 1"):
            audit.verify()

    def test_signed_and_unsigned_files_do_not_mix(self):
        OperationsAudit(self.path, self.key).record("security", reasonCode="TEST")
        with self.assertRaisesRegex(ValueError, "signed"):
            OperationsAudit(self.path, None)
        other = Path(self.directory.name) / "plain.sqlite"
        OperationsAudit(other, None).record("security", reasonCode="TEST")
        with self.assertRaisesRegex(ValueError, "start a new file"):
            OperationsAudit(other, self.key)

    def test_background_writer_keeps_order_and_closes(self):
        audit = OperationsAudit(self.path, self.key, background=True)
        for index in range(50):
            audit.record("security", reasonCode=f"R{index}")
        audit.flush()
        self.assertEqual(audit.verify(), 50)
        audit.close()
        self.assertFalse(audit._writer.is_alive())

    def test_background_writer_survives_a_locked_file(self):
        audit = OperationsAudit(self.path, self.key, background=True)
        with mock.patch.object(audit, "_write", side_effect=sqlite3.OperationalError("locked")):
            with self.assertLogs("app.security.operations_audit", level=logging.ERROR):
                audit.record("security", reasonCode="TEST")
                audit.flush()
        self.assertEqual(audit.dropped, 1)
        audit.record("security", reasonCode="AFTER")
        audit.flush()
        self.assertEqual(audit.verify(), 1)
        audit.close()


class AuditFailureDoesNotFailTheRequestTest(unittest.TestCase):
    def test_a_storage_error_is_logged_not_raised(self):
        from app.security.context import Envelope, RequestContext
        from app.security.session_actions import SessionRiskActions
        store = mock.Mock()
        store.blocked.return_value = True
        operations = mock.Mock()
        operations.record.side_effect = sqlite3.OperationalError("disk I/O error")
        operations.append.side_effect = sqlite3.OperationalError("disk I/O error")
        actions = SessionRiskActions(store, operations)
        envelope = Envelope.bind(RequestContext.create("s", "test:1", "guidance"), "합성")
        with self.assertLogs("app.security.session_actions", level=logging.ERROR):
            self.assertEqual(actions.check_session_risk(envelope).reason_code, "DYNAMIC_SESSION_BLOCKED")
            actions.record_risk_event(envelope, stage="output", reason="LEAK")


if __name__ == "__main__":
    unittest.main()

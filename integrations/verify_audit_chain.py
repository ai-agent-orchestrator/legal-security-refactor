"""Verify security audit records from standard input.

With AUDIT_HMAC_KEY set, every chain must be signed with that key, so an unsigned or forged
chain_start, or an edited line, fails. Without it only unsigned chains can be checked.
"""

import base64
import binascii
from hashlib import sha256
import hmac
import json
import os
import sys


def load_key() -> bytes | None:
    raw = os.environ.get("AUDIT_HMAC_KEY", "").strip()
    if not raw:
        return None
    try:
        key = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ValueError("AUDIT_HMAC_KEY must be base64") from error
    if len(key) < 32:
        raise ValueError("AUDIT_HMAC_KEY must decode to at least 32 bytes")
    return key


def verify(lines, key: bytes | None = None) -> None:
    previous = None
    signed = False
    last_line = 0
    for last_line, line in enumerate(lines, 1):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(record, dict) or record.get("event") not in ("security", "chain_start"):
            continue
        if record["event"] == "chain_start":
            previous = "0" * 64
            signed = record.get("signed") is True
            if key is not None and not signed:
                raise ValueError(f"line {last_line}: unsigned chain start where a signed chain is required")
            if key is None and signed:
                raise ValueError(f"line {last_line}: signed chain; set AUDIT_HMAC_KEY to verify it")
        if previous is None or record.get("prev") != previous:
            raise ValueError(f"line {last_line}: invalid previous hash or missing chain start")
        claimed = record.pop("hash", None)
        canonical = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        data = (previous + canonical).encode("utf-8")
        expected = hmac.new(key, data, sha256).hexdigest() if signed else sha256(data).hexdigest()
        if not isinstance(claimed, str) or not hmac.compare_digest(claimed, expected):
            raise ValueError(f"line {last_line}: invalid record hash")
        previous = expected
    if previous is None:
        raise ValueError(f"line {max(1, last_line)}: no audit chain found")


def main() -> int:
    try:
        verify((line.decode("utf-8", errors="replace") for line in sys.stdin.buffer), load_key())
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

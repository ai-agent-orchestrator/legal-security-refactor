"""Verify security audit records from standard input."""

from hashlib import sha256
import json
import sys


def verify(lines) -> None:
    previous = None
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
        if previous is None or record.get("prev") != previous:
            raise ValueError(f"line {last_line}: invalid previous hash or missing chain start")
        claimed = record.pop("hash", None)
        canonical = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        expected = sha256((previous + canonical).encode("utf-8")).hexdigest()
        if claimed != expected:
            raise ValueError(f"line {last_line}: invalid record hash")
        previous = expected
    if previous is None:
        raise ValueError(f"line {max(1, last_line)}: no audit chain found")


def main() -> int:
    try:
        verify(line.decode("utf-8", errors="replace") for line in sys.stdin.buffer)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

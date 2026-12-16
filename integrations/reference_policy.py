"""Reference check for Legal Intake text: URLs, local hosts and IP addresses are never followed.

It lives in the security layer so policy_actions can use it without importing a service.
"""

import ipaddress
import re
import unicodedata


URL_MARKER = re.compile(
    r"(?:[a-z][a-z0-9+.-]*://|(?<![\w:])//[^\s/]|"
    r"(?<![\w])(?:file|ftp|gopher|ldap|javascript|data):|(?<![\w@])www\.)",
    re.IGNORECASE,
)
LOCAL_HOST = re.compile(
    r"(?<![\w@.-])(?:localhost|(?:[a-z0-9-]+\.)+(?:localhost|local|internal|lan|home|corp))"
    r"(?![\w.-])",
    re.IGNORECASE,
)
ADDRESS_TOKEN = re.compile(
    r"(?<![\w.:])(?:[0-9]+(?:\.[0-9]+){3}|[0-9a-f]*:[0-9a-f:.]+)(?![\w:])",
    re.IGNORECASE,
)

def normalized_text(text: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFKC", text)
                   if unicodedata.category(char) != "Cf")


def has_unauthorized_reference(text: str) -> bool:
    """The intake page accepts facts. References never trigger DNS or URL fetches."""
    text = normalized_text(text)
    if URL_MARKER.search(text) or LOCAL_HOST.search(text):
        return True
    for match in ADDRESS_TOKEN.finditer(text):
        try:
            ipaddress.ip_address(match.group())
        except ValueError:
            continue
        return True
    return False

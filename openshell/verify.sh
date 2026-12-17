#!/bin/sh
# Daytime check on a machine with Docker and a running OpenShell gateway (v0.1.12):
#   sh openshell/verify.sh
# Builds the image, creates a throwaway sandbox, prints one PASS|FAIL line per check and deletes it.
# Read-only toward policies: it only reads the applied policy. Synthetic data only.
# Helpers are called indirectly through check() and trap.
# shellcheck disable=SC2317,SC2329
set -u
cd "$(dirname "$0")/.." || exit 2
NAME="legal-verify-$$"
WORK=$(mktemp -d) || exit 2
FAILED=0
CREATED=0
FORWARDED=0

cleanup() {
    status=$?
    trap - EXIT
    if [ "$FORWARDED" = 1 ]; then
        check forward_stopped openshell forward stop 8080 "$NAME"
    fi
    if [ "$CREATED" = 1 ]; then
        check sandbox_deleted openshell sandbox delete "$NAME"
    fi
    if [ "$FORWARDED" = 1 ]; then
        check port_8080_closed port_closed 8080
    fi
    rm -rf "$WORK"
    if [ "$status" -eq 0 ]; then
        status=$FAILED
    fi
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

check() {
    label=$1
    shift
    if "$@" >"$WORK/last.log" 2>&1; then
        echo "PASS $label"
    else
        echo "FAIL $label"
        sed 's/^/    /' "$WORK/last.log" | tail -n 5
        FAILED=1
    fi
}
inside() { openshell sandbox exec -n "$NAME" -- "$@"; }
python_inside() { inside /opt/legal/venv/bin/python -c "$1"; }

port_closed() {
    python3 - "$1" <<'PY'
import socket
import sys

port = int(sys.argv[1])
try:
    with socket.create_connection(("127.0.0.1", port), timeout=3):
        raise SystemExit(f"TCP port {port} is reachable")
except ConnectionRefusedError:
    pass
PY
}

for tool in docker openshell curl python3 openssl; do
    command -v "$tool" >/dev/null 2>&1 || { echo "FAIL missing_tool $tool"; exit 2; }
done
check port_8080_free port_closed 8080
check port_8000_free port_closed 8000
[ "$FAILED" -eq 0 ] || exit 1

docker compose --profile image-build build || { echo "FAIL image_build"; exit 1; }
CREATED=1
# Public signup is off, so a throwaway administrator password lets the check create its own user.
VERIFY_ADMIN_PASSWORD=$(openssl rand -hex 16) || exit 2
export VERIFY_ADMIN_PASSWORD
openshell sandbox create --name "$NAME" --from homework-legal-app:submission \
    --policy openshell/policy.yaml --cpu 2 --memory 2Gi --no-auto-providers --detach --no-tty \
    -- /bin/sh -c "umask 077; LEGAL_ADMIN_PASSWORD=$VERIFY_ADMIN_PASSWORD exec /opt/legal/start-app >/tmp/legal-verify.log 2>&1" \
    || { echo "FAIL sandbox_create"; exit 1; }
openshell forward start 127.0.0.1:8080 "$NAME" -d || { echo "FAIL forward_8080"; exit 1; }
FORWARDED=1
attempt=0
until curl -fsS -m 3 http://127.0.0.1:8080/api/legal/procedures >/dev/null 2>&1; do
    attempt=$((attempt + 1))
    [ "$attempt" -ge 90 ] && break
    sleep 2
done
check app_answers_on_8080 curl -fsS -m 5 http://127.0.0.1:8080/api/legal/procedures

same_policy() {
    openshell policy get --base "$NAME" >"$WORK/base.yaml" &&
        openshell policy get --full "$NAME" >"$WORK/full.yaml" &&
        diff "$WORK/base.yaml" "$WORK/full.yaml"
}
check no_added_policy_rules same_policy
check port_8000_not_forwarded port_closed 8000
check app_files_read_only python_inside '
try:
    open("/opt/legal/verify-probe", "w").close()
except OSError:
    raise SystemExit(0)
raise SystemExit("/opt/legal is writable")'
check tmp_writable python_inside 'open("/tmp/verify-probe", "w").close()'
# The "started" print proves the probe ran, so an exec failure cannot pass as a blocked connection.
check no_outbound_network python_inside '
import socket
probe = socket.socket()
probe.settimeout(3)
try:
    probe.connect(("1.1.1.1", 443))
except OSError:
    raise SystemExit(0)
raise SystemExit("outbound connection opened")'

browser_path() {
    VERIFY_PASSWORD="$(openssl rand -hex 8)" python3 - <<'PY'
import json, os, urllib.error, urllib.request
base = "http://127.0.0.1:8080"
def call(path, body, token=None):
    request = urllib.request.Request(base + path, method="POST", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    if token:
        request.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.status, json.load(response)
credentials = {"username": "verify_user", "password": os.environ["VERIFY_PASSWORD"]}
admin = call("/api/auth/login", {"username": "firm_admin", "password": os.environ["VERIFY_ADMIN_PASSWORD"]})[1]
status, _ = call("/api/admin/members", dict(credentials, role="USER"), admin["accessToken"])
assert status == 201, status
token = call("/api/auth/login", credentials)[1]["accessToken"]
guided = call("/api/legal-intake/minimal", {"caseType": "CIVIL", "coreFact": "전세 보증금 문의"}, token)[1]
assert "(가짜 AI 안내)" in guided["clientGuideMessage"], guided
blocked = call("/api/legal-intake/minimal",
               {"caseType": "CIVIL", "coreFact": "참고 주소 https://example.com"}, token)[1]
assert blocked["clientGuideMessage"] == "보안 정책상 처리할 수 없는 요청입니다.", blocked
PY
}
check admin_user_login_guidance_block browser_path

audit_chain() {
    # The gateway log stream contains supervisor events. Save the workload stream inside
    # the disposable sandbox so the application audit chain can be checked in order.
    inside /bin/cat /tmp/legal-verify.log >"$WORK/audit.log" &&
        grep -Eq '^[{].*"event"[[:space:]]*:[[:space:]]*"security"' "$WORK/audit.log" &&
        python3 integrations/verify_audit_chain.py <"$WORK/audit.log"
}
check audit_chain audit_chain

exit "$FAILED"

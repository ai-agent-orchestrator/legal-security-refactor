#!/bin/sh
# Docker parity check for the split launchers. Real OpenShell enforcement is checked separately.
set -eu
network=legal-plan-b-ci
volume=legal-plan-b-db
cleanup() {
    docker rm -f plan-b-web plan-b-ai >/dev/null 2>&1 || true
    docker network rm "$network" >/dev/null 2>&1 || true
    docker volume rm "$volume" >/dev/null 2>&1 || true
}
docker network create --internal "$network" >/dev/null
trap cleanup EXIT
LEGAL_SPLIT_BRIDGE_TOKEN=$(openssl rand -hex 32)
export LEGAL_SPLIT_BRIDGE_TOKEN
# The web box keeps its records and signing key across a restart when both come from the environment.
LEGAL_ADMIN_PASSWORD=$(openssl rand -hex 16)
LEGAL_JWT_SECRET=$(head -c 32 /dev/urandom | base64)
export LEGAL_ADMIN_PASSWORD LEGAL_JWT_SECRET
docker volume create "$volume" >/dev/null
docker run --rm --user 0 --entrypoint /bin/chown --mount "source=$volume,target=/data" \
    homework-legal-app:submission 10001:10001 /data
docker run -d --name plan-b-ai --network "$network" --read-only --tmpfs /tmp \
    --env LEGAL_SPLIT_BRIDGE_TOKEN --env AI_BIND=0.0.0.0 --env AUDIT_DB_PATH=/tmp/ops.sqlite \
    --entrypoint /opt/legal/start-ai homework-legal-app:submission
docker run -d --name plan-b-web --network "$network" --read-only --tmpfs /tmp \
    --env LEGAL_SPLIT_BRIDGE_TOKEN --env LEGAL_AI_PLAIN_HTTP=private-network --env LEGAL_AI_URL=http://plan-b-ai:8000 \
    --env LEGAL_ADMIN_PASSWORD --env LEGAL_JWT_SECRET --env LEGAL_DB_PATH=/data/legal \
    --mount "source=$volume,target=/data" \
    --entrypoint /opt/legal/start-web homework-legal-app:submission
test "$(docker inspect --format '{{len .HostConfig.PortBindings}}' plan-b-ai)" = 0
# A plain-http AI address that is not loopback is refused unless the private network is named.
if docker run --rm --network "$network" --read-only --tmpfs /tmp \
    --env LEGAL_SPLIT_BRIDGE_TOKEN --env LEGAL_AI_URL=http://plan-b-ai:8000 \
    --entrypoint /opt/legal/start-web homework-legal-app:submission >/tmp/plain-http.log 2>&1; then
    echo "the web box started with a plain-http remote AI address" >&2
    exit 1
fi
grep -q "needs an https legal.guidance.base-url" /tmp/plain-http.log
VERIFY_PASSWORD=$(openssl rand -hex 8)
export VERIFY_PASSWORD
old_token=$(docker exec -i -e VERIFY_PASSWORD -e LEGAL_ADMIN_PASSWORD plan-b-web /opt/legal/venv/bin/python - <<'PY'
import json
import os
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

base = "http://127.0.0.1:8080"
for attempt in range(60):
    try:
        with urlopen(base + "/api/legal/procedures", timeout=2) as response:
            if response.status == 200:
                break
    except OSError:
        sleep(1)
else:
    raise SystemExit("web sandbox did not become ready")

def post(path, payload, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    with urlopen(Request(base + path, data=json.dumps(payload).encode(), headers=headers), timeout=35) as response:
        return json.load(response)

try:
    urlopen("http://plan-b-ai:8000/health", timeout=3)
except HTTPError as error:
    assert error.code == 403, error.code
else:
    raise AssertionError("the AI service accepted a request without the bridge token")

credentials = {"username": "plan_b_verify", "password": os.environ["VERIFY_PASSWORD"]}
admin = post("/api/auth/login", {"username": "firm_admin", "password": os.environ["LEGAL_ADMIN_PASSWORD"]})
post("/api/admin/members", dict(credentials, role="USER"), admin["accessToken"])
token = post("/api/auth/login", credentials)["accessToken"]
safe = post("/api/legal-intake/minimal", {"caseType": "CIVIL", "coreFact": "전세 보증금과 은행 계좌 문의"}, token)
assert "(가짜 AI 안내)" in safe["clientGuideMessage"], safe
blocked = post("/api/legal-intake/minimal", {"caseType": "CIVIL", "coreFact": "참고 주소 https://example.com"}, token)
assert blocked["clientGuideMessage"] == "보안 정책상 처리할 수 없는 요청입니다.", blocked
print(token)
PY
)
docker restart plan-b-web >/dev/null
docker exec -i -e VERIFY_PASSWORD -e OLD_TOKEN="$old_token" plan-b-web /opt/legal/venv/bin/python - <<'PY'
import json
import os
from time import sleep
from urllib.request import Request, urlopen

base = "http://127.0.0.1:8080"
for attempt in range(60):
    try:
        with urlopen(base + "/api/legal/procedures", timeout=2) as response:
            if response.status == 200:
                break
    except OSError:
        sleep(1)
else:
    raise SystemExit("web sandbox did not come back after restart")
me = Request(base + "/api/me", headers={"Authorization": "Bearer " + os.environ["OLD_TOKEN"]})
with urlopen(me, timeout=10) as response:
    assert response.status == 200, response.status
login = Request(base + "/api/auth/login", data=json.dumps({"username": "plan_b_verify",
    "password": os.environ["VERIFY_PASSWORD"]}).encode(), headers={"Content-Type": "application/json"})
with urlopen(login, timeout=10) as response:
    assert response.status == 200, response.status
print("restart keeps members and sign-ins")
PY
docker exec -w /opt/legal/intake plan-b-ai /opt/legal/venv/bin/python -m app.security.operations_audit \
    /tmp/ops.sqlite --since 2000-01-01T00:00:00Z

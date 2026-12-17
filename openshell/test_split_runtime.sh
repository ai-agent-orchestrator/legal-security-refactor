#!/bin/sh
# Docker parity check for the split launchers. Real OpenShell enforcement is checked separately.
set -eu
network=legal-plan-b-ci
cleanup() {
    docker rm -f plan-b-web plan-b-ai >/dev/null 2>&1 || true
    docker network rm "$network" >/dev/null 2>&1 || true
}
docker network create --internal "$network" >/dev/null
trap cleanup EXIT
LEGAL_SPLIT_BRIDGE_TOKEN=$(openssl rand -hex 32)
export LEGAL_SPLIT_BRIDGE_TOKEN
docker run -d --name plan-b-ai --network "$network" --read-only --tmpfs /tmp \
    --env LEGAL_SPLIT_BRIDGE_TOKEN --env AI_BIND=0.0.0.0 --env AUDIT_DB_PATH=/tmp/ops.sqlite \
    --entrypoint /opt/legal/start-ai homework-legal-app:submission
docker run -d --name plan-b-web --network "$network" --read-only --tmpfs /tmp \
    --env LEGAL_SPLIT_BRIDGE_TOKEN --env LEGAL_AI_URL=http://plan-b-ai:8000 \
    --entrypoint /opt/legal/start-web homework-legal-app:submission
test "$(docker inspect --format '{{len .HostConfig.PortBindings}}' plan-b-ai)" = 0
docker exec -i -e VERIFY_PASSWORD="$(openssl rand -hex 8)" plan-b-web /opt/legal/venv/bin/python - <<'PY'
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
post("/api/auth/signup", credentials)
token = post("/api/auth/login", credentials)["accessToken"]
safe = post("/api/legal-intake/minimal", {"caseType": "CIVIL", "coreFact": "전세 보증금과 은행 계좌 문의"}, token)
assert "(가짜 AI 안내)" in safe["clientGuideMessage"], safe
blocked = post("/api/legal-intake/minimal", {"caseType": "CIVIL", "coreFact": "참고 주소 https://example.com"}, token)
assert blocked["clientGuideMessage"] == "보안 정책상 처리할 수 없는 요청입니다.", blocked
PY
docker exec -w /opt/legal/intake plan-b-ai /opt/legal/venv/bin/python -m app.security.operations_audit \
    /tmp/ops.sqlite --since 2000-01-01T00:00:00Z

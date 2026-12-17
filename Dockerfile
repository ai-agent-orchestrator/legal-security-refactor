# syntax=docker/dockerfile:1

FROM node:22-bookworm-slim@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070 AS react-build
WORKDIR /build/react
COPY --from=legal_source /frontend/legal-procedure-viewer/package*.json ./
RUN npm ci
COPY --from=legal_source /frontend/legal-procedure-viewer/ ./
RUN npm run build

FROM eclipse-temurin:21-jdk-noble@sha256:ebf3a625e236d9d813974653c09c722249bf672fcdccca597c89b530e16df105 AS spring-build
WORKDIR /build/spring
COPY --from=legal_source /backend/guardrail-ready-policy-checker/ ./
COPY integrations/spring_guidance.patch /tmp/spring_guidance.patch
RUN apt-get update && \
    apt-get install -y --no-install-recommends patch && \
    rm -rf /var/lib/apt/lists/* && \
    patch --batch --forward --fuzz=0 -p1 < /tmp/spring_guidance.patch
# Serve React from the existing Spring origin so the browser and APIs share port 8080.
COPY --from=react-build /build/react/dist/ ./src/main/resources/static/
COPY integrations/pii_patterns.json ./src/main/resources/pii_patterns.json
# Maven Central sometimes answers 429 to shared CI runners, so the build gets up to three tries.
RUN ok=0; for try in 1 2 3; do \
        sh ./gradlew --no-daemon build && ok=1 && break; \
        echo "gradle build failed (try $try), retrying"; sleep 30; \
    done; test "$ok" = 1 && \
    find build/libs -maxdepth 1 -type f -name '*.jar' ! -name '*-plain.jar' \
        -exec cp '{}' /build/legal-web.jar \; && \
    test -s /build/legal-web.jar

FROM python:3.14-slim-bookworm@sha256:b295aff0442bf828c71e01c8e6f4eab2076635fd84acc31099132efda6baffb7 AS fastapi-build
COPY --from=ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/legal/venv UV_PYTHON_DOWNLOADS=never
WORKDIR /opt/legal/intake
COPY --from=fastapi_source /pyproject.toml /uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY integrations/requirements-redis.txt /tmp/requirements-redis.txt
RUN uv pip install --python /opt/legal/venv/bin/python --no-deps --require-hashes -r /tmp/requirements-redis.txt
COPY --from=fastapi_source /app/ ./app/
COPY --from=fastapi_source /fixtures/rag/guides.json ./fixtures/rag/guides.json
COPY --from=fastapi_source /fixtures/rag/guides/ ./fixtures/rag/guides/
COPY integrations/legal_rag.py ./app/services/legal_rag.py
COPY integrations/reference_policy.py ./app/security/reference_policy.py
COPY integrations/legal_ontology.json ./fixtures/rag/ontology.json
COPY integrations/legal_rag.patch integrations/test_*.py integrations/verify_audit_chain.py integrations/pii_patterns.json /tmp/legal-rag/
RUN apt-get update && \
    apt-get install -y --no-install-recommends patch && \
    rm -rf /var/lib/apt/lists/* && \
    patch --batch --forward --fuzz=0 -p1 < /tmp/legal-rag/legal_rag.patch && \
    /opt/legal/venv/bin/python -m compileall -q app && \
    /opt/legal/venv/bin/python -m unittest discover -s /tmp/legal-rag -p 'test_*.py'

# Run the upstream FastAPI suite on the patched app, so a regression in an existing route fails the build.
# Real NeMo rails and the separate app/rag stack need packages that the submission does not ship.
FROM fastapi-build AS fastapi-test
COPY --from=fastapi_source /tests/ ./tests/
COPY --from=fastapi_source /packages/intake_guard/ ./packages/intake_guard/
COPY --from=fastapi_source /scripts/ ./scripts/
COPY openshell/policy.yaml openshell/policy-web.yaml openshell/policy-ai.yaml openshell/test_policy.py /tmp/sandbox-policy/
# The patched app/security/policy_core.py has a mirror in packages/intake_guard; copy it there first.
RUN UV_PROJECT_ENVIRONMENT=/tmp/test-venv uv sync --locked --no-install-project && \
    /tmp/test-venv/bin/python scripts/sync_intake_guard.py && \
    uv pip install --python /tmp/test-venv/bin/python ./packages/intake_guard && \
    /tmp/test-venv/bin/python -m unittest discover -s /tmp/sandbox-policy -p 'test_policy.py' && \
    /tmp/test-venv/bin/python -m pytest -q -p no:cacheprovider -m "not nemo" \
        --ignore=tests/rag --ignore=tests/test_rag_b03_b05.py && \
    touch /tmp/upstream-tests.passed

# One OpenShell sandbox runs both services, so Spring reaches FastAPI on loopback and only 8080 is forwarded.
FROM python:3.14-slim-bookworm@sha256:b295aff0442bf828c71e01c8e6f4eab2076635fd84acc31099132efda6baffb7 AS legal-app
RUN apt-get update && \
    apt-get install -y --no-install-recommends iproute2 && \
    rm -rf /var/lib/apt/lists/* && \
    groupadd --gid 10001 sandbox && \
    useradd --uid 10001 --gid 10001 --no-create-home --home-dir /tmp sandbox
COPY --from=eclipse-temurin:21-jre-noble@sha256:986250d3f2e600c4dd7864f330e3f54aedb62a69389b658577398dfb76d7b2a2 /opt/java/openjdk/ /opt/java/openjdk/
COPY --from=spring-build /build/legal-web.jar /opt/legal/legal-web.jar
COPY --from=fastapi-build /opt/legal/ /opt/legal/
COPY --from=fastapi-test /tmp/upstream-tests.passed /opt/legal/upstream-tests.passed
COPY --chmod=0444 <<'WEB_STORE' /opt/legal/web-store
# Sourced by start-app and start-web. A database file and a signing key from the box environment
# keep records and sign-ins across restarts; without them the box runs in demo mode.
web_jwt_secret=
web_db_url=
if [ -n "${LEGAL_JWT_SECRET:-}" ]; then
    key_bytes=$(printf %s "$LEGAL_JWT_SECRET" | base64 -d 2>/dev/null | wc -c) || key_bytes=0
    if [ "$key_bytes" -lt 32 ]; then
        echo "LEGAL_JWT_SECRET must be base64 of at least 32 bytes" >&2
        exit 2
    fi
    web_jwt_secret=$LEGAL_JWT_SECRET
else
    web_jwt_secret=$(head -c 32 /dev/urandom | base64)
    echo "WARNING demo mode: LEGAL_JWT_SECRET is not set, so sign-ins end on restart" >&2
fi
if [ -n "${LEGAL_DB_PATH:-}" ]; then
    case "$LEGAL_DB_PATH" in
        /*) ;;
        *) echo "LEGAL_DB_PATH must be an absolute path on a mounted volume" >&2; exit 2;;
    esac
    case "$LEGAL_DB_PATH" in
        *[!A-Za-z0-9/_.-]*) echo "LEGAL_DB_PATH may use letters, digits, / _ . - only" >&2; exit 2;;
    esac
    web_db_url="jdbc:h2:file:$LEGAL_DB_PATH;MODE=MySQL;DATABASE_TO_LOWER=TRUE;DB_CLOSE_ON_EXIT=FALSE"
else
    echo "WARNING demo mode: LEGAL_DB_PATH is not set, so records are deleted on restart" >&2
fi
WEB_STORE
COPY --chmod=0555 <<'START_APP' /opt/legal/start-app
#!/bin/sh
set -eu
# OpenShell may not pass image ENV to the process, so every hardening setting is fixed here.
export HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FAKE_LLM=true GUARDRAIL_BACKEND=local
export REQUIRE_SESSION_ID=true INTAKE_STORE_ENABLED=false
# "--real-model" is the only accepted argument. Prices and the key come from the box environment.
guidance_timeout=
if [ "$#" -gt 0 ]; then
    if [ "$#" -ne 1 ] || [ "$1" != "--real-model" ]; then
        echo "usage: start-app [--real-model]" >&2
        exit 2
    fi
    export FAKE_LLM=false OPENAI_BASE_URL=https://inference.local/v1
    # Model slots per box. The default stays 4 until a real-model run measures more; waiters are twice the slots.
    # With the gateway gray classifier on, a weak-signal request uses a slot twice (classifier, then answer);
    # the classifier never waits for a slot, so when all are busy it is skipped (GRAY_ZONE_BUSY in the audit).
    # Count those classifier calls when a load run sizes this value.
    slots="${LEGAL_GENERATION_SLOTS:-4}"
    case "$slots" in ''|*[!0-9]*) echo "LEGAL_GENERATION_SLOTS must be a number from 1 to 64" >&2; exit 2;; esac
    if [ "$slots" -lt 1 ] || [ "$slots" -gt 64 ]; then
        echo "LEGAL_GENERATION_SLOTS must be a number from 1 to 64" >&2
        exit 2
    fi
    export GENERATION_CONCURRENT="$slots" GENERATION_WAITERS="$((slots * 2))" GENERATION_WAIT_SECONDS=8
    export OPENAI_TIMEOUT_SECONDS=15 GENERATION_TIMEOUT_SECONDS=18
    guidance_timeout=-Dlegal.guidance.timeout-ms=28000
fi
cd /opt/legal/intake
# Each side gets only its own secrets: the AI side never sees the web keys, and the web side never
# sees the audit signing key.
env -u LEGAL_JWT_SECRET -u LEGAL_ADMIN_PASSWORD -u LEGAL_DB_PATH \
    /opt/legal/venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &
intake=$!
# Disable the upstream demo accounts. The signing key and database come from web-store.
# Spring's own AI paths (direct LLM, NeMo client) point at a closed port, so the only AI route is
# the loopback call to FastAPI from the receipt page.
. /opt/legal/web-store
JWT_SECRET="$web_jwt_secret" env -u AUDIT_HMAC_KEY /opt/java/openjdk/bin/java \
    -Djava.io.tmpdir=/tmp -Dserver.address=127.0.0.1 -Dserver.port=8080 \
    ${web_db_url:+"-Dspring.datasource.url=$web_db_url"} ${web_db_url:+-Dspring.jpa.hibernate.ddl-auto=update} \
    -Dlegal.demo.admin-enabled=false -Dlegal.demo.accounts-enabled=false \
    -Dspring.h2.console.enabled=false -Dspring.jpa.show-sql=false \
    -Dmanagement.endpoints.web.exposure.include=health \
    -Dmanagement.endpoint.health.show-details=never -Dsearch.enabled=false \
    -Dlegal.guidance.base-url=http://127.0.0.1:8000 ${guidance_timeout:+"$guidance_timeout"} \
    -Dguardrails.base-url=http://127.0.0.1:9 -Dllm.base-url=http://127.0.0.1:9 \
    -jar /opt/legal/legal-web.jar &
web=$!
trap 'kill "$intake" "$web" 2>/dev/null || true' INT TERM
# Stop the sandbox process when either service stops, so a half-running app is never left behind.
while kill -0 "$intake" 2>/dev/null && kill -0 "$web" 2>/dev/null; do sleep 2; done
kill "$intake" "$web" 2>/dev/null || true
wait || true
exit 1
START_APP
COPY --chmod=0555 <<'START_WEB' /opt/legal/start-web
#!/bin/sh
set -eu
# Two-box layout (not the default): Spring only. The AI box address comes from the box environment.
if [ "$#" -gt 0 ] || [ -z "${LEGAL_AI_URL:-}" ] || [ -z "${LEGAL_SPLIT_BRIDGE_TOKEN:-}" ]; then
    echo "start-web requires LEGAL_AI_URL and LEGAL_SPLIT_BRIDGE_TOKEN" >&2
    exit 2
fi
# The web side refuses a plain-http AI address that is not loopback, unless the operator says the
# link is a private container network (LEGAL_AI_PLAIN_HTTP=private-network).
plain_http=false
case "${LEGAL_AI_PLAIN_HTTP:-}" in
    '') ;;
    private-network) plain_http=true ;;
    *) echo "LEGAL_AI_PLAIN_HTTP accepts only private-network" >&2; exit 2 ;;
esac
export HOME=/tmp
cd /opt/legal
. /opt/legal/web-store
JWT_SECRET="$web_jwt_secret" exec env -u AUDIT_HMAC_KEY /opt/java/openjdk/bin/java \
    -Djava.io.tmpdir=/tmp -Dserver.address=127.0.0.1 -Dserver.port=8080 \
    ${web_db_url:+"-Dspring.datasource.url=$web_db_url"} ${web_db_url:+-Dspring.jpa.hibernate.ddl-auto=update} \
    -Dlegal.demo.admin-enabled=false -Dlegal.demo.accounts-enabled=false \
    -Dspring.h2.console.enabled=false -Dspring.jpa.show-sql=false \
    -Dmanagement.endpoints.web.exposure.include=health \
    -Dmanagement.endpoint.health.show-details=never -Dsearch.enabled=false \
    -Dlegal.guidance.base-url="$LEGAL_AI_URL" -Dlegal.guidance.timeout-ms=28000 \
    -Dlegal.guidance.allow-plain-http="$plain_http" \
    -Dguardrails.base-url=http://127.0.0.1:9 -Dllm.base-url=http://127.0.0.1:9 \
    -jar /opt/legal/legal-web.jar
START_WEB
COPY --chmod=0555 <<'START_AI' /opt/legal/start-ai
#!/bin/sh
set -eu
# FastAPI only. Operators must supply an isolated interface when using split mode.
export HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FAKE_LLM=true GUARDRAIL_BACKEND=local
export REQUIRE_SESSION_ID=true INTAKE_STORE_ENABLED=false
if [ "$#" -gt 0 ]; then
    if [ "$#" -ne 1 ] || [ "$1" != "--real-model" ]; then
        echo "usage: start-ai [--real-model]" >&2
        exit 2
    fi
    export FAKE_LLM=false OPENAI_BASE_URL=https://inference.local/v1
    # Model slots per box. The default stays 4 until a real-model run measures more; waiters are twice the slots.
    # With the gateway gray classifier on, a weak-signal request uses a slot twice (classifier, then answer);
    # the classifier never waits for a slot, so when all are busy it is skipped (GRAY_ZONE_BUSY in the audit).
    # Count those classifier calls when a load run sizes this value.
    slots="${LEGAL_GENERATION_SLOTS:-4}"
    case "$slots" in ''|*[!0-9]*) echo "LEGAL_GENERATION_SLOTS must be a number from 1 to 64" >&2; exit 2;; esac
    if [ "$slots" -lt 1 ] || [ "$slots" -gt 64 ]; then
        echo "LEGAL_GENERATION_SLOTS must be a number from 1 to 64" >&2
        exit 2
    fi
    export GENERATION_CONCURRENT="$slots" GENERATION_WAITERS="$((slots * 2))" GENERATION_WAIT_SECONDS=8
    export OPENAI_TIMEOUT_SECONDS=15 GENERATION_TIMEOUT_SECONDS=18
fi
if [ "${AI_BIND:-127.0.0.1}" != "127.0.0.1" ] && [ -z "${LEGAL_SPLIT_BRIDGE_TOKEN:-}" ]; then
    echo "a non-loopback AI_BIND requires LEGAL_SPLIT_BRIDGE_TOKEN" >&2
    exit 2
fi
cd /opt/legal/intake
exec /opt/legal/venv/bin/python -m uvicorn app.main:app --host "${AI_BIND:-127.0.0.1}" --port 8000
START_AI
WORKDIR /opt/legal
USER 10001:10001
EXPOSE 8080
CMD ["/opt/legal/start-app"]

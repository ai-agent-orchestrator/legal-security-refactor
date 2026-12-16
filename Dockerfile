# syntax=docker/dockerfile:1

FROM node:22-bookworm-slim AS react-build
WORKDIR /build/react
COPY --from=legal_source /frontend/legal-procedure-viewer/package*.json ./
RUN npm ci
COPY --from=legal_source /frontend/legal-procedure-viewer/ ./
RUN npm run build

FROM eclipse-temurin:21-jdk-noble AS spring-build
WORKDIR /build/spring
COPY --from=legal_source /backend/guardrail-ready-policy-checker/ ./
# Serve React from the existing Spring origin so the browser and APIs share port 8080.
COPY --from=react-build /build/react/dist/ ./src/main/resources/static/
RUN sh ./gradlew --no-daemon build && \
    find build/libs -maxdepth 1 -type f -name '*.jar' ! -name '*-plain.jar' \
        -exec cp '{}' /build/legal-web.jar \; && \
    test -s /build/legal-web.jar

FROM eclipse-temurin:21-jre-noble AS legal-web
RUN apt-get update && \
    apt-get install -y --no-install-recommends iproute2 && \
    rm -rf /var/lib/apt/lists/* && \
    groupadd --gid 10001 sandbox && \
    useradd --uid 10001 --gid 10001 --no-create-home --home-dir /tmp sandbox
WORKDIR /opt/legal
COPY --from=spring-build /build/legal-web.jar /opt/legal/legal-web.jar
COPY --chmod=0555 <<'START_SPRING' /opt/legal/start-spring
#!/bin/sh
set -eu
# The upstream demo has fixed accounts. Use a fresh signing key for each run.
JWT_SECRET="$(head -c 32 /dev/urandom | base64)"
export JWT_SECRET
exec /opt/java/openjdk/bin/java -Djava.io.tmpdir=/tmp -jar /opt/legal/legal-web.jar
START_SPRING
ENV HOME=/tmp SERVER_ADDRESS=127.0.0.1 SERVER_PORT=8080 \
    SPRING_H2_CONSOLE_ENABLED=false SPRING_JPA_SHOW_SQL=false \
    MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE=health \
    MANAGEMENT_ENDPOINT_HEALTH_SHOW_DETAILS=never SEARCH_ENABLED=false
USER 10001:10001
EXPOSE 8080
CMD ["/opt/legal/start-spring"]

FROM python:3.14-slim-bookworm AS fastapi-build
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/legal/venv UV_PYTHON_DOWNLOADS=never
WORKDIR /opt/legal/intake
COPY --from=fastapi_source /pyproject.toml /uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY --from=fastapi_source /app/ ./app/
COPY --from=fastapi_source /fixtures/rag/guides.json ./fixtures/rag/guides.json
COPY --from=fastapi_source /fixtures/rag/guides/ ./fixtures/rag/guides/
COPY integrations/legal_rag.py ./app/services/legal_rag.py
COPY integrations/legal_rag.patch integrations/test_legal_rag.py /tmp/legal-rag/
RUN apt-get update && \
    apt-get install -y --no-install-recommends patch && \
    rm -rf /var/lib/apt/lists/* && \
    patch --batch --forward --fuzz=0 -p1 < /tmp/legal-rag/legal_rag.patch && \
    /opt/legal/venv/bin/python -m compileall -q app && \
    /opt/legal/venv/bin/python -m unittest discover -s /tmp/legal-rag -p 'test_legal_rag.py'

FROM python:3.14-slim-bookworm AS legal-intake
RUN apt-get update && \
    apt-get install -y --no-install-recommends iproute2 && \
    rm -rf /var/lib/apt/lists/* && \
    groupadd --gid 10001 sandbox && \
    useradd --uid 10001 --gid 10001 --no-create-home --home-dir /tmp sandbox
COPY --from=fastapi-build /opt/legal/ /opt/legal/
WORKDIR /opt/legal/intake
ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    FAKE_LLM=true GUARDRAIL_BACKEND=local
USER 10001:10001
EXPOSE 8000
CMD ["/opt/legal/venv/bin/python", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"]

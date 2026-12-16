# Legal Intake · Codex 인수인계서

계획서: `docs/codex/LEGAL_CODEX_PLAN.md` (이 문서는 요약하지 않고 절만 가리킨다).

## 지금 상태
- 진행 중인 개발 없음. 마지막 개발 = `codex/agentic-rag@9c643a8`(6 layer 튜닝 A안), CI 49730518260 녹색.
- 끝난 것: 차단 결함 4개, 세 보안 문제(간접 인젝션·egress·격리), admin 끄기, R1~R8 튜닝. 시험: FastAPI upstream 216, integrations 27, Spring 282, OpenShell 정책 4.
- 남은 일 = 계획서 단위 L-00~L-13. 결정 = 계획서 I절(D-L1~D-L12, D-S1~D-S5).

## 시작
1. `git fetch origin && git checkout -b night/legal-1217 origin/claude/project-thread-qj39ei` (9c643a8 + 이 문서 2개).
2. 계획서 I → B → D → E → L → M → N 절을 먼저 읽고, L-00부터 `after` 순서대로.
3. 단위마다: 시작 전 확인(P절) → 시험 먼저 → 구현 → `patch_workspace.py save/check/test` → 커밋 1개(L절 형식, 꼬리말 `Co-Authored-By: Codex`) → `git push origin night/legal-1217` → CI 녹색 확인.
4. 밤 끝: N절 양식으로 `docs/nightcoder/review/NIGHT_REPORT_<날짜>.ko.md`.

## 실행 환경 사전 점검 (한 번씩)
| 항목 | 명령 | 안 되면 |
|---|---|---|
| Git | `git --version` | 진행 불가 → REVIEW_QUEUE |
| Python 3.14 + uv | `uv --version` | FastAPI 시험은 Docker 빌드(`docker build --target fastapi-test .`)로 대신 |
| JDK 21 / Gradle 래퍼 | `java -version`, `gradlew.bat --version`(Windows) | Spring 시험은 Docker 빌드(`--target spring-build`)로 대신 |
| Docker | `docker version` | 전체 검사를 CI 결과로 대신, NIGHT_REPORT 미검증에 적음 |
| GitHub 네트워크 | `git ls-remote https://github.com/ai-agent-orchestrator/legal-intake-fastapi-lab` | `init` 불가 → 진행 불가 |
| Maven·PyPI 429 | — | 30초~2분 쉬고 같은 명령 재시도, 미러 금지 |
| Redis | `docker run` 가능 여부 | L-07 Redis 시험은 CI 단계만으로 판정 |
| OpenShell | 없음(정상) | L-12는 스크립트만, 실행은 대표 낮 작업 |

## 낮 작업 (Codex가 하지 않음)
OpenShell 실측 실행(`sh openshell/verify.sh`), 실제 모델 1회 호출(비용 승인 뒤), 박스 2개 전환, 병합(Claude 검수 + 대표 허락 뒤 fast-forward).

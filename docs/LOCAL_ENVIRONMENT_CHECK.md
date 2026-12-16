# 개발 환경 점검: 로컬 구동 검증 (2026-12-16)

대상 코드는 `main`이 아니라 [`night/legal-1217`](https://github.com/ai-agent-orchestrator/legal-security-refactor/tree/night/legal-1217) 브랜치입니다. Windows PC, Docker 없이 확인했습니다.

## 로컬 구동

| 점검 | 왜 | 결과 |
|---|---|---|
| 도구: git 2.55, uv 0.13.16, Node 26.14, Android Studio Java | PC를 옮겨 빠진 도구 확인 | 정상 (`uv`는 새로 설치) |
| 저장소 새로 받기, 패치 적용 | 원본 코드에 변경 입히기 | 완료 |
| AI 서버 (FastAPI, 8000) | 안내 생성·보안 검사 | 가짜 모델로 시작 |
| Spring (8080) | 로그인·접수 | 실행 |
| 화면 (5173) | 눈으로 확인 | 성공 |
| 안내 문구, URL 입력 차단 (화면) | 동작 확인 | 결과 기록 없음 (미확인) |

## 자동 시험

| 점검 | 왜 | 결과 |
|---|---|---|
| FastAPI 기존 시험 | 원래 기능 유지 | 216 통과 |
| 추가한 통합 시험 | 새 기능 동작 | 58 통과 |
| 정책·설정 시험 | 박스 제한, 버전 고정 | 13 통과 |
| 패치 재생성 비교 | 패치와 코드 일치 | 동일 |
| Spring 빌드·시험 | 로그인·접수 | CI 성공 |
| CI 컨테이너 검사 | 외부 통신 차단, 읽기 전용, 사용자 격리 | 통과 ([실행 결과](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49753368021)) |

## 아직 확인 안 된 것

| 항목 | 이유 |
|---|---|
| OpenShell 실측 (`sh openshell/verify.sh`) | OpenShell 환경 필요 |
| 박스 2개 사이 통신 | 허용 문법 실측 필요 |
| 실제 AI 모델 호출 | 비용 승인 필요 |
| L-09~L-13 독립 검수 | 작성자(Claude)와 다른 검토 필요 |

## 실행 명령 (PowerShell 창 3개)

처음 한 번:

```powershell
git clone -b night/legal-1217 https://github.com/ai-agent-orchestrator/legal-security-refactor.git "$HOME\legal-run"
cd "$HOME\legal-run"
uv run --no-project python scripts\patch_workspace.py init
```

창 1 (AI 서버):

```powershell
cd "$HOME\legal-run\.work\fastapi"
uv sync --locked
$env:FAKE_LLM = 'true'
uv run --no-sync python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

창 2 (Spring):

```powershell
cd "$HOME\legal-run\.work\spring\backend\guardrail-ready-policy-checker"
$env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'
.\gradlew.bat bootRun --args="--server.address=127.0.0.1 --legal.guidance.base-url=http://127.0.0.1:8000 --guardrails.base-url=http://127.0.0.1:9 --llm.base-url=http://127.0.0.1:9 --search.enabled=false"
```

창 3 (화면): 처음에는 `npm.cmd ci`를 먼저 실행합니다.

```powershell
cd "$HOME\legal-run\.work\spring\frontend\legal-procedure-viewer"
npm.cmd run dev
```

`http://localhost:5173/intake.html`에서 로컬 데모 계정 `user` / `user123`으로 로그인합니다. 끌 때는 각 창에서 `Ctrl+C`를 누릅니다.

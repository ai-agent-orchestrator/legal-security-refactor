# Legal Intake 보안 리팩터링: 검수 결과와 NemoClaw 리팩터링안

| 항목 | 내용 |
|---|---|
| 대상 | `legal-security-refactor` (옛 이름 homework-legal-security) 기준판 `430dee4` (브랜치 `codex/agentic-rag`) |
| 합쳐지는 코드 | `legal-ai-intake-system@6c0be1a` (React·Spring), `legal-intake-fastapi-lab@c351a65` (FastAPI 보안 파이프라인), `langchain-rag-research-agent` (온톨로지 규칙 모양만 참고) |
| 보안 설계 기준 | `ai-security-architecture@843e0d0` (통제 37개, 12개 영역) |
| 검수 관점 | 수석 소프트웨어 아키텍트 + 시니어 보안 아키텍트, 최소 코딩 원칙 (보안 리팩터링 실습과 공부용) |
| 수정 브랜치 | `claude/project-thread-jea7up` (기준 브랜치 병합은 Cathy 허락 뒤) |
| 수정 커밋 | `fa78e83` 차단 결함 4개, `a4ef038` 나머지 고칠 목록, `4ffe8fb` CI가 잡은 연결 버그 |
| 비용 원칙 | 실제 모델은 한 번도 호출하지 않음. 모든 시험은 가짜 모델(FAKE_LLM) 기준 |

## 0. 한눈에 보기

| 구분 | 고치기 전 (430dee4) | 고친 뒤 (a4ef038) |
|---|---|---|
| 검수 계획서 3장 10개 항목 | 통과 3, 실패 4, 미검증 3 | 통과 7, 실패 0, 미검증 3 |
| 제출 차단 결함 | 4개 | 0개 |
| 아키텍트 추천 점검 21개 | 통과 2, 실패 11, 주의 5, 미검증 3 | 통과·해소 17, 뺀 것 4, 실패 0 |
| 원래 FastAPI 시험 | 1건 회귀(`test_mvp`)가 가려져 있었음 | 216개 통과, 새 시험 7개 통과, CI에서 매번 실행 |
| Spring↔FastAPI 연결 | 없음 | 접수 결과 화면이 같은 박스 안 FastAPI를 loopback으로 호출 |
| OpenShell 박스 | 2개 (서로 못 부름), 8000 포트가 호스트로 열림 | 1개, 8080만 열림, provider 자동 연결 끔, CPU 2·메모리 2Gi 상한 |
| 고정 admin 계정 (security-audit F1) | admin/admin123으로 모든 사용자 분석 기록 조회 가능 | 박스 실행에서는 admin이 아예 없음, admin/admin123은 401 (13장, `f8e83b5`) |

미검증 3개(송신 통제 실측, Landlock 격리 실측, 실제 모델)는 OpenShell 게이트웨이와 Landlock 커널, 그리고 비용 승인이 필요해서 이 환경에서는 돌릴 수 없어요. 8장에 확인 방법을 적어 두었어요.

## 1. 보안 검수 결과 (검수 계획서 3장)

| # | 항목 | 고치기 전 | 근거 (고치기 전) | 고친 뒤 | 근거 (고친 뒤) |
|---|---|---|---|---|---|
| 1 | 기존 화면·API 계약 | 실패 | Spring→FastAPI 연결이 없음. 원래 시험 `test_mvp` 1건이 회귀했는데 Dockerfile이 새 시험 5개만 돌려 가려짐 | 통과 | `spring_guidance.patch`로 연결. 원래 시험 216개를 이미지 빌드 안에서 실행 (`fastapi-test` 단계) |
| 2 | 브라우저 E2E와 접근 권한 | 실패 | FastAPI에 인증·소유자 확인이 없는데 8000이 호스트로 열려 있어 Spring 로그인을 우회. intake_id가 순번이라 남의 사건 조회 가능 | 통과 (컨테이너 안 E2E) | 8000은 127.0.0.1에만 바인드, 포워딩 없음. CI가 토큰 없음→401, 로그인→안내, 위험 입력→차단을 Spring 경유로 확인 |
| 3 | 온톨로지와 출처 | 실패 | 관계가 없고 caseType 필터와 별칭 사전뿐. 보증금 질문에 G01(대여금)이 섞여 나옴 | 통과 | `legal_ontology.json` 개념 10개 (개념→사건유형→안내문). 보증금 질문은 G02만 |
| 4 | 질의 변환과 생성 상한 | 통과 | 재시도 1회, 문단 2개, 7200자 | 통과 | 그대로 유지. 재시도는 온톨로지 개념 이름으로 1회 |
| 5 | PII·인젝션·참조 차단 | 통과 | 시험 5개 통과, skip 없음 | 통과 | 참조 규칙을 보안 계층(`app/security/reference_policy.py`)으로 옮긴 뒤에도 같은 시험 통과 |
| 6 | SSRF·송신 통제 | 미검증 | 정책은 deny-all인데 실행 못 함 | 미검증 (설정은 고침) | `--no-auto-providers` 추가. 실측은 OpenShell에서 `policy get --base`와 `--full` 비교 필요 |
| 7 | 파일·프로세스 격리 | 미검증 | OpenShell + Landlock 커널 필요 | 미검증 (설정은 고침) | 한 박스 한 정책, UID 10001, 앱 디렉터리 읽기 전용, `/tmp`만 쓰기 |
| 8 | 출력 검증과 감사 | 실패 | 출처 목록이 인용이 아니라 검색 전체. 지어낸 인용의 대체 응답에 reasonCode가 없음 | 통과 | 인용한 안내문만 출처로 표시. 지어낸 인용은 `BLOCKED_UNVERIFIED_CITATION`으로 차단하고 위험 기록에 남김 |
| 9 | 실제 모델 서빙 | 미검증 | 비용 때문에 안 돌림 | 미검증 (의도적으로 뺌) | 경로 설계만 남김 (4장 6번) |
| 10 | 최소 변경과 Git 인계 | 통과 | 패치가 fuzz 0으로 붙음 | 통과 | 패치 2개 모두 fuzz 0, 고정 커밋 위에서 적용 |

## 2. 제출 차단 결함 4개와 고친 방법 (`fa78e83`)

| # | 결함 | 왜 막아야 했나 | 어떻게 고쳤나 | 파일 | 재시험 |
|---|---|---|---|---|---|
| 1 | 사건 간 노출·비인가 호출 | `docker-compose.yml` 11행이 FastAPI 8000을 호스트로 포워딩. FastAPI에는 인증이 없어서 Spring 로그인 없이 바로 호출되고, intake_id가 순번이라 남의 사건까지 조회됨 | 8000 포워딩 삭제. FastAPI를 `--host 127.0.0.1`로만 띄움. Spring도 `-Dserver.address=127.0.0.1`, OpenShell forward는 8080만 | `docker-compose.yml`, `Dockerfile` (`start-app`) | CI: `ss -ltnH`로 모든 리슨 주소가 127.0.0.1인지 확인 |
| 2 | 박스 구조 | 박스 2개가 둘 다 deny-all이라 Spring이 FastAPI를 부를 수 없음. 고치려고 정책에 구멍을 뚫으면 격리가 깨짐 | 박스 하나에 두 프로세스를 띄우는 `legal-app` 이미지로 합침. 둘은 loopback으로만 대화. 한쪽이 죽으면 박스 프로세스도 종료 | `Dockerfile` (`legal-app` 단계, `start-app`), `docker-compose.yml` | CI: 두 서비스가 함께 뜨는지, 8080·8000 응답 확인 |
| 3 | 격리 설정 누락 | OpenShell은 이미지 ENV를 넘기지 않을 수 있음 (Cathy 문서 NEMOCLAW_REALITY #15 ⚠️). 그러면 H2 콘솔이 켜지고 검색이 켜지고 0.0.0.0에 바인드됨. provider가 몰래 송신 규칙을 더할 수 있고 CPU·메모리 상한도 없음 | 하드닝 값을 ENV가 아니라 시작 스크립트의 `export`와 `-D` 인자로 고정. 생성 명령에 `--no-auto-providers --cpu 2 --memory 2Gi` 추가. 정책 변경은 `policy add --dry-run`만 쓰고 `policy set`(전체 교체)은 쓰지 않음 | `Dockerfile` (`start-app`), `docker-compose.yml` 주석 명령 | CI: 이미지 ENV 없이 `start-app`을 직접 실행해 `/h2-console`이 200이 아님을 확인 |
| 4 | 기존 API 손상 | 답에 인용이 없어도 출처 목록을 붙여 `test_mvp`가 깨짐. Dockerfile이 새 시험 5개만 돌려 회귀가 가려짐 | 인용한 안내문만 출처로 붙이고, 인용이 없으면 답을 그대로 둠. 원래 시험 전체를 돌리는 `fastapi-test` 단계를 만들고 최종 이미지가 그 결과 파일을 복사하게 해서 건너뛸 수 없게 함 | `integrations/legal_rag.py`, `Dockerfile` (`fastapi-test`) | CI: 원래 시험 216개 통과, 71개는 nemo 표시로 제외 (원래 프로젝트 기준과 같음) |

## 3. 영역별 판단: 땜질, 리팩터, 다시 짜기

/merge에서는 고칠 목록 전에 영역마다 "덧대서 고칠지, 구조를 손볼지, 새로 짤지"를 먼저 정해요. 이번에는 다시 짤 영역이 없었어요.

| 영역 | 판단 | 이유 | 실제로 한 일 |
|---|---|---|---|
| legal_rag 검색·출처 | 리팩터 | 문제는 검색 순서와 출처 규칙이지 전체 구조가 아님. 검색·생성·검사 흐름은 그대로 두고 개념 층만 끼우면 됨 | 온톨로지 개념 매칭 → 그 개념의 안내문 안에서만 검색 → 없으면 개념 이름으로 1회 재검색 |
| Spring↔FastAPI 연결 | 리팩터 | Spring 화면과 계약은 이미 있음. 빠진 건 호출 하나 | `FastApiGuidanceClient` 클래스 1개 + 서비스 1곳 수정 |
| Spring AI 가드·비용과 FastAPI 중복 | 리팩터 (코드는 안 지우고 끔) | AI 경로가 두 개면 어느 쪽 규칙이 적용됐는지 감사할 수 없음. 하지만 남의 원본 코드를 지우면 패치가 커짐 | Spring의 LLM·NeMo 주소를 닫힌 포트(127.0.0.1:9)로 고정. AI 경로는 FastAPI 하나 |
| 보안→서비스 import 역전 | 땜질 | 보안 계층이 서비스 계층 함수를 가져다 쓰면 의존 방향이 거꾸로 됨. 파일 하나 옮기면 끝 | 참조 규칙을 `app/security/reference_policy.py`로 옮기고 양쪽이 그걸 import |
| OpenShell 래퍼 | 땜질 | 정책 파일은 이미 좋음 (deny-all, Landlock 필수). 생성 명령과 박스 수만 문제 | 한 박스, 플래그 3개, 포워딩 1개 |

## 4. 보안 6 layer 평가 (+ OpenShell 격리)

| layer | 장점 | 단점 (고치기 전) | 고친 뒤 |
|---|---|---|---|
| 1. 권한·데이터 경계 | Spring 기본 거부, JWT 키를 실행마다 새로 만듦 | FastAPI 인증 없음, 데모 계정 고정, 설계 #9 PDP/PEP 미적용 | FastAPI는 박스 안 loopback에서만 접근. 세션 ID를 Spring 사용자 이름에서 만들어 사용자마다 고정. 고정 admin은 박스 실행에서 끔 (13장). 일반 데모 계정과 PDP/PEP는 뺌 (9장) |
| 2. 문맥·세션 위험 | 임계 3, 다이제스트로 묶음 | `X-Session-ID`를 클라이언트가 바꾸면 위험 점수가 초기화됨. 메모리라 재시작 시 사라짐 | 세션 ID는 이제 Spring이 정함 (브라우저가 못 바꿈). 메모리 저장은 이번 실습 범위라 유지 |
| 3. 입력 방어 | 표준 라이브러리 규칙, PII 마스킹, 검색 문단도 다시 검사 | IP 정규식 오탐("1.0.0.1"), 규칙 위치가 서비스 계층 | 규칙을 보안 계층으로 이동. Spring도 마스킹한 문장만 FastAPI로 보냄 (이중 마스킹). 오탐은 그대로 둠 (7장) |
| 4. 자원 통제 | 동시 2·대기 4, 예산 예약 후 정산 | 박스 CPU·메모리 상한 없음, Spring 비용 통제와 이중 | `--cpu 2 --memory 2Gi`. Spring AI 경로를 꺼서 비용 통제도 FastAPI 하나 |
| 5. 출력 방어 | 출력 PII 재검사, 인용 검사 | 출처가 검색 전체, 지어낸 인용의 대체 응답에 사유 없음 | 인용한 것만 출처. 지어낸 인용은 차단 + `BLOCKED_UNVERIFIED_CITATION` |
| 6. 위험 기록·감사 | reasonCode 표준 | 메모리 기록뿐, 설계 #6 해시 체인 감사와 지표 없음 | 인용 위반도 위험 기록(`guard.record`)에 남음. 해시 체인은 뺌 (7장) |
| (+) OpenShell 격리 | deny-all, Landlock 필수, UID 10001 | 실행 증거 없음, auto provider, 두 박스가 정책 하나를 같이 씀 | 한 박스 한 정책, auto provider 끔, 자원 상한. 실행 증거는 아직 미검증 |

**총평.** 6 layer의 뼈대(입력→위험→자원→출력→기록)는 교과서적으로 맞아요. 약점은 "layer 사이 경계"에 있었어요. 보안 규칙이 맞아도 FastAPI가 바깥에 열려 있으면 권한 layer 전체를 건너뛸 수 있고, 세션 ID를 브라우저가 정하면 위험 layer가 초기화돼요. 이번 수정은 대부분 새 규칙을 만드는 일이 아니라 **경계를 닫는 일**이었어요.

## 5. NemoClaw 리팩터링안

### 5-1. 무엇을 NemoClaw/OpenShell로 옮기고 무엇을 앱에 남기나

| 책임 | 맡는 곳 | 이유 |
|---|---|---|
| 외부 송신 차단·SSRF | NemoClaw (정책 deny-all) | 앱 정규식은 우회 방법이 많음. 네트워크 자체를 막는 쪽이 확실 |
| 파일·프로세스 격리 | NemoClaw (Landlock, UID 10001, 읽기 전용) | 앱 코드가 뚫려도 피해 범위를 줄임 |
| 모델 키 보관과 모델 경로 | NemoClaw (provider, `inference.local`) | 키가 앱 프로세스 메모리나 이미지에 없어야 유출되지 않음 |
| CPU·메모리 상한 | NemoClaw (`--cpu`, `--memory`) | 앱 안 동시성 제한과 별개로 박스 전체 상한 |
| 로그인·권한 | 앱 (Spring) | 사용자와 사건을 아는 곳은 앱뿐 |
| 입력·출력 검사, PII 마스킹 | 앱 (FastAPI) | 법률 문맥과 개인정보 규칙은 도메인 지식 |
| 세션 위험, 예산 | 앱 (FastAPI) | 요청 단위 판단 |
| URL·IP 참조 차단 | 앱 + NemoClaw 이중 | 네트워크가 막혀도 답변에 외부 링크를 싣는 건 막아야 함 |
| 도구 단계 개인정보 공개·도구 권한 (NemoClaw에 도구가 생길 때) | 앱 (Spring 역할로 도구별 허용, 도구 인자에는 가린 값만) | 박스는 "어디로 나가나"만 알고 "누가 어떤 도구를 써도 되나"는 모름. spring-ai-privacy-guardrails의 도구 권한·공개 방식이 참고 모양 (md ⑤ 1장) |

### 5-2. 리팩터링 순서 (추천안 그대로 진행)

| 순서 | 할 일 | 맡는 곳 | 상태 | 커밋 |
|---|---|---|---|---|
| 1 | 포워딩 정리, 한 박스로 합치기 | NemoClaw | 끝 | `fa78e83` |
| 2 | ENV 고정, `--no-auto-providers`, CPU·메모리 상한, 정책 변경은 `policy add --dry-run`만 | NemoClaw | 끝 | `fa78e83` |
| 3 | Spring→FastAPI 연결, Spring AI 경로 끄기 | 앱 | 끝 | `a4ef038` |
| 4 | 출처를 인용 기준으로, reasonCode 추가, 원래 시험 실행 | 앱 | 끝 | `fa78e83`, `a4ef038` |
| 5 | 온톨로지 (RuleLabeler 모양 재사용) | 앱 | 끝 | `a4ef038` |
| 6 | 실제 모델: `OPENAI_BASE_URL=https://inference.local/v1`, 키는 provider가 보관 | NemoClaw | 뺌 (비용 승인 뒤) | 없음 |

## 6. 최종안

```text
[브라우저 / React]
      |
      v  (호스트에는 127.0.0.1:8080 하나만 포워딩)
+-- OpenShell 샌드박스 1개 (NemoClaw) -----------------------------+
|  정책: 송신 deny-all, provider 자동 연결 끔, Landlock 필수,      |
|        UID 10001, 앱 읽기 전용, /tmp만 쓰기, CPU 2, 메모리 2Gi  |
|                                                                 |
|  Spring :8080 (127.0.0.1)  로그인·권한, 접수 API, 1차 마스킹    |
|      |  loopback POST /api/intakes, /guidance                   |
|      |  세션 ID = 로그인 사용자에서 만든 고정 값                |
|      v                                                          |
|  FastAPI :8000 (127.0.0.1, 포워딩 없음)                         |
|    입력 검사 → 세션 위험 → 예산 → 온톨로지 검색 → 가짜 모델     |
|    → 출력 검사(PII, 참조, 인용) → 위험 기록(reasonCode)         |
+-----------------------------------------------------------------+
      |
      v
[검사된 안내문 + 인용한 출처만]
```

| 결정 | 내용 |
|---|---|
| 실행 단위 | OpenShell 박스 1개, 프로세스 2개, 한쪽이 멈추면 박스도 종료 |
| 외부 노출 | 8080 하나. FastAPI는 바깥에서 닿을 수 없음 |
| AI 경로 | FastAPI 하나. Spring의 자체 LLM·NeMo 경로는 꺼 둠 |
| 근거 | 온톨로지 개념의 안내문에서만 검색, 인용한 것만 출처 |
| 실패 처리 | FastAPI가 꺼져 있거나 오류면 Spring은 기존 정적 안내문으로 대체 (화면이 깨지지 않음) |
| 차단 표시 | FastAPI가 막으면 Spring 화면에도 "보안 정책상 처리할 수 없는 요청입니다." 그대로 |
| 품질 보증 | 이미지 빌드가 원래 시험 216개, RAG 시험 7개, Spring 시험(새 4개 포함)을 통과해야만 완성됨 |
| 모델 | 가짜 모델 고정. 실제 모델은 비용 승인 뒤 `inference.local`로만 |

## 7. 판단 근거와 이유

### 7-1. 왜 "박스 2개"가 아니라 "박스 1개"인가
처음 설계는 Spring 박스와 FastAPI 박스를 따로 두었어요. 박스마다 격리하면 더 안전해 보이지만, 두 박스 모두 송신 deny-all이라 서로 부를 수 없어요. 부르게 하려면 정책에 박스 간 통로를 열어야 하고, 그 순간 "송신은 전부 막는다"는 가장 단순하고 검증하기 쉬운 규칙이 깨져요. 이번 규모에서는 한 박스 안에서 loopback으로 대화하게 하는 쪽이 정책이 단순하고, 외부 노출도 8080 하나로 줄어요. 대가는 "Spring이 뚫리면 FastAPI 파일도 보인다"인데, 둘 다 읽기 전용이고 비밀(모델 키)이 박스 안에 없어서 피해가 작아요.

### 7-2. 왜 FastAPI에 인증을 새로 넣지 않았나 (뺀 이유)
FastAPI에 JWT 검증을 따로 넣으면 키 공유, 만료, 사용자 매핑을 두 번 구현해야 해요. 대신 **바깥에서 아예 닿지 못하게** 만들면 FastAPI를 부를 수 있는 건 같은 박스의 Spring뿐이에요. Spring은 로그인을 확인한 뒤에만 부르고, 방금 만든 사건 번호로만 안내를 요청해요. 그래서 남의 사건 번호를 넣을 통로가 없어요. "인증을 추가"보다 "도달 경로를 없앰"이 코드는 적고 효과는 같아요.

### 7-3. 왜 세션 ID를 Spring이 만드나
위험 점수는 세션마다 쌓여요. 브라우저가 세션 ID를 정하면 3번 걸릴 때마다 새 ID로 바꿔 점수를 0으로 만들 수 있어요. 이제는 Spring이 로그인 사용자 이름으로 고정된 ID(`spring-` + UUID)를 만들어서 같은 사람은 계속 같은 점수판을 써요.

### 7-4. 왜 ENV가 아니라 시작 스크립트에 고정했나
OpenShell은 이미지에 적힌 ENV를 프로세스에 넘기지 않을 수 있어요 (Cathy의 NemoClaw 실측 기록 #15). 하드닝을 ENV에 두면 "로컬에서는 안전, 샌드박스에서는 H2 콘솔이 열림" 같은 일이 생겨요. 그래서 시작 스크립트 안에서 `export`와 `-D` 인자로 박았어요. CI도 일부러 이미지 ENV 도움 없이 이 스크립트만으로 띄워서 확인해요.

### 7-5. 왜 `--no-auto-providers`가 차단 결함인가
provider가 붙으면 OpenShell이 그 provider의 송신 규칙을 정책에 자동으로 더해요. 정책 파일은 deny-all인데 실제로는 구멍이 생길 수 있어요. 그래서 끄고, 실측 때는 `policy get --base`(파일 그대로)와 `--full`(실제 적용)을 비교해 차이가 없는지 봐요.

### 7-6. 왜 출처는 "인용한 것만"인가
검색 결과 전체를 출처로 붙이면 답이 쓰지도 않은 안내문이 근거처럼 보여요. 법률 안내에서 "이 자료를 근거로 했다"는 표시는 신뢰를 만드는 부분이라 정확해야 해요. 또 원래 API는 인용이 없을 때 답을 그대로 돌려줘야 하는데 출처를 붙이면서 기존 시험이 깨졌어요. 인용한 것만 붙이면 둘 다 해결돼요.

### 7-7. 왜 지어낸 인용은 "차단 + reasonCode"인가
모델이 검색하지 않은 `[G99]` 같은 번호를 쓰면 근거를 지어낸 거예요. 예전에는 조용히 대체 문구로 바꿔서 나중에 왜 바뀌었는지 알 수 없었어요. 이제는 `BLOCKED_UNVERIFIED_CITATION`으로 막고 위험 기록에 남겨서 감사할 수 있어요. 응답 모양은 다른 차단과 같아서 화면 코드는 바꿀 필요가 없어요.

### 7-8. 왜 온톨로지는 JSON 하나인가
`langchain-rag-research-agent`의 RuleLabeler 코드를 통째로 가져오면 저장소 간 결합이 생기고 패치가 커져요. 필요한 건 "개념, 사건유형, 단서 단어, 근거 안내문"의 관계뿐이라 그 모양만 빌려 JSON 10줄로 만들었어요. 로딩할 때 안내문 번호와 사건유형이 실제 자료와 맞는지 검사하고, 틀리면 검색을 멈춰요 (`RETRIEVAL_UNAVAILABLE`). 오타 하나로 엉뚱한 근거가 섞이는 걸 막기 위해서예요.

### 7-9. 왜 Spring AI 코드를 지우지 않고 껐나
지우는 게 깔끔하지만 남의 원본(`legal-ai-intake-system`)을 크게 바꾸는 패치가 돼요. 최소 코딩 원칙에 맞게 주소만 닫힌 포트로 돌려서 아무것도 못 부르게 했어요. Spring의 NeMo 클라이언트가 FastAPI에 없는 경로(`/v1/input-rails/check`)를 부르던 계약 불일치도 같은 방법으로 무력화됐어요.

### 7-10. 왜 시험 단계를 이미지 빌드에 묶었나
시험을 별도 명령으로 두면 누군가 안 돌리고 넘어갈 수 있어요. 최종 이미지가 시험 단계의 결과 파일을 복사하게 하면, 시험이 실패하는 순간 이미지 자체가 만들어지지 않아요. 이번 회귀가 가려졌던 원인을 구조로 막은 거예요.

## 8. 항목별로 어떻게 고쳤나 (21개 아키텍트 점검)

| # | 점검 | 고치기 전 | 고친 뒤 | 어떻게 | 파일 | 커밋 |
|---|---|---|---|---|---|---|
| 1 | 패치 적용 | 통과 | 통과 | 두 패치 모두 고정 커밋 위에서 `--fuzz=0` | `legal_rag.patch`, `spring_guidance.patch` | `a4ef038` |
| 2 | 새 시험 skip | 통과 | 통과 | 7개 모두 실행, skip 없음 | `test_legal_rag.py` | `a4ef038` |
| 3 | 원래 시험 전체 | 실패 | 통과 | `fastapi-test` 단계에서 216개 실행, 최종 이미지가 결과 파일 의존 | `Dockerfile` | `fa78e83` |
| 4 | 계층 방향 | 실패 | 통과 | 참조 규칙을 `app/security/reference_policy.py`로 이동 | `reference_policy.py`, `legal_rag.py`, `legal_rag.patch` | `a4ef038` |
| 5 | `intake_guard` 미러 동기화 | 실패 | 통과 | 미러 대상(`policy_core.py`)은 건드리지 않고 새 파일에 규칙을 둠. 미러 일치 시험이 216개 안에서 통과 | `reference_policy.py`, `Dockerfile` | `a4ef038` |
| 6 | `/api/intakes` 이름 겹침 | 주의 | 해소 | FastAPI 경로는 박스 밖에서 보이지 않음. 바깥 이름은 Spring 것 하나 | `Dockerfile` | `fa78e83` |
| 7 | Spring NeMo 클라이언트 계약 | 실패 | 무력화 | `-Dguardrails.base-url=http://127.0.0.1:9` | `Dockerfile` | `a4ef038` |
| 8 | 사건 소유 확인 (IDOR) | 실패 | 해소 | 8000 비노출 + Spring이 방금 만든 사건만 요청 | `docker-compose.yml`, `FastApiGuidanceClient.java` | `fa78e83`, `a4ef038` |
| 9 | 세션 ID 신뢰 | 실패 | 통과 | 로그인 사용자 → 고정 세션 ID | `FastApiGuidanceClient.java` | `a4ef038` |
| 10 | 메모리 저장소 | 주의 | 뺌 | 재시작 시 소실은 이번 실습 범위에서 허용 | 없음 | 없음 |
| 11 | 박스 간 통신 | 실패 | 통과 | 한 박스 loopback | `Dockerfile`, `docker-compose.yml` | `fa78e83` |
| 12 | 이미지 ENV 전달 | 미검증 | 통과 (설계상) | `start-app`에 고정, CI가 ENV 없이 확인 | `Dockerfile` | `fa78e83` |
| 13 | auto provider | 실패 | 통과 (설정) | `--no-auto-providers` | `docker-compose.yml` | `fa78e83` |
| 14 | CPU·메모리 상한 | 실패 | 통과 (설정) | `--cpu 2 --memory 2Gi` | `docker-compose.yml` | `fa78e83` |
| 15 | 정책 공유 | 주의 | 해소 | 박스 1개, 정책 1개 | `docker-compose.yml` | `fa78e83` |
| 16 | 출처 = 인용 | 실패 | 통과 | 인용한 안내문만, 중복 제거 | `legal_rag.py` | `fa78e83`, `a4ef038` |
| 17 | 대체 응답 사유 | 실패 | 통과 | `BLOCKED_UNVERIFIED_CITATION` + 위험 기록 | `legal_rag.patch` | `a4ef038` |
| 18 | RAG 이중 구현 (`app/rag`) | 주의 | 뺌 | 원본 프로젝트의 별도 실험 코드. 우리 경로에서 import하지 않음 | 없음 | 없음 |
| 19 | 모델 경로·가격 env | 미검증 | 뺌 | 비용. 경로 설계만 남김 | 없음 | 없음 |
| 20 | 정규식 오탐 | 주의 | 뺌 | 법률 상담 문장에 IP 모양 숫자가 나올 일이 드묾. 놓치는 것보다 막는 쪽이 안전 | 없음 | 없음 |
| 21 | 이미지 빌드 | 미검증 | 통과 | GitHub Actions에서 빌드와 E2E (Maven 429는 재실행으로 해결) | `.github/workflows/verify-agentic-rag.yml` | `fa78e83`, `a4ef038` |
| 22 | 고정 admin 계정 (security-audit F1) | 확인 대기 | 통과 | 설정 스위치 `legal.demo.admin-enabled`, 박스 실행은 `false`, 시험 2개 + CI E2E 401 확인 (13장) | `spring_guidance.patch`, `Dockerfile`, 워크플로 | `f8e83b5` |
| 23 | H2 콘솔 설정 잔재 (security-audit R1) | 기각 (콘솔 클래스 없음) | 정리 | `/h2-console/**` permitAll 줄과 콘솔 설정 2줄 삭제. 기각된 지적이라도 남겨 두면 나중에 콘솔 의존성이 들어올 때 바로 열림 | `spring_guidance.patch` | `f8e83b5` |

### 8-1. 고친 파일 목록

| 파일 | 한 일 |
|---|---|
| `Dockerfile` | Spring 패치 적용, `fastapi-test` 단계, 박스 하나용 `legal-app` 단계와 `start-app` 스크립트 |
| `docker-compose.yml` | 서비스 1개, 실행은 거부(`/bin/false`), OpenShell 생성·포워딩·점검 명령 주석 |
| `integrations/legal_rag.py` | 온톨로지 매칭과 재검색, 인용 기준 출처, 지어낸 인용 감지 |
| `integrations/reference_policy.py` (새) | URL·IP·로컬 주소 참조 규칙 (보안 계층) |
| `integrations/legal_ontology.json` (새) | 개념 10개 |
| `integrations/legal_rag.patch` | FastAPI 원본에 참조 차단과 인용 차단(reasonCode) 연결 |
| `integrations/spring_guidance.patch` (새) | `FastApiGuidanceClient`, 접수 서비스 연결, 시험 4개 |
| `integrations/test_legal_rag.py` | 시험 5개 → 7개 (온톨로지, 인용 차단) |
| `.github/workflows/verify-agentic-rag.yml` | 리슨 주소·H2 점검, 로그인→안내→차단 E2E |
| `ARCHITECTURE_SUMMARY.md`, `FLOWCHART.md` | 한 박스 구조로 갱신 |
| `docs/` (새) | 이 문서와 보안 공부자료 |
| `.gitignore` (새) | 파이썬 캐시 제외 |

### 8-2. CI가 잡은 문제 (`4ffe8fb`)

| 문제 | 원인 | 고친 방법 | 확인 |
|---|---|---|---|
| E2E에서 안내 문구가 늘 기존 정적 문장으로 나옴 | Java 기본 HTTP 클라이언트가 HTTP/2 업그레이드(h2c)를 먼저 제안하는데 uvicorn이 이를 거부 (`Unsupported upgrade request`, 422). 클라이언트가 실패를 조용히 대체 문장으로 바꿔서 화면은 멀쩡해 보였음 | `HttpClient.Version.HTTP_1_1` 고정. 시험에 "Upgrade 헤더를 보내지 않는다" 확인 추가 | 로컬에서 실제 uvicorn에 대고 기본값은 400, HTTP/1.1은 201·200 재현. CI E2E |
| Spring 빌드가 Maven Central 429로 가끔 실패 | 공유 CI 러너에 대한 요청 수 제한 | `gradlew build`를 최대 3번 시도 | CI |

이 버그는 "실패하면 안전한 대체 문장"이라는 좋은 설계가 오히려 결함을 숨긴 사례예요. 단위 시험의 가짜 서버(`com.sun.net.httpserver`)는 업그레이드 요청을 그냥 받아줘서 못 잡았고, 실제 FastAPI와 붙인 E2E가 잡았어요.

## 9. 뺀 것과 이유

| 뺀 것 | 이유 | 나중에 넣는다면 |
|---|---|---|
| 실제 모델 연결 | 비용. 이 환경에서 증거를 만들 수 없음 | `OPENAI_BASE_URL=https://inference.local/v1`, 키는 OpenShell provider가 보관, provider는 그 경로만 허용하도록 `policy add --dry-run`으로 확인 |
| RuleLabeler 코드 직접 import | 저장소 간 결합, 패치 크기 | 패키지로 배포되면 버전 고정해 의존 |
| IP 정규식 오탐 수정 | 놓치는 것보다 막는 편이 안전 | 실제 오탐 사례가 쌓이면 허용 목록 |
| 일반 데모 계정(user, lawyer 등) 교체 | 자기 기록만 보는 계정이고, 127.0.0.1 포워딩, 합성 데이터뿐. CI 로그인 시험이 user 계정을 씀. 모든 사용자를 보는 admin은 뺀 게 아니라 고쳤어요 (13장) | 실제 사용자 데이터가 들어오기 전 필수 (회원 DB와 비밀번호 정책) |
| 베이스 이미지 digest 고정 | 지적이 아니라 하드닝. 고정하면 보안 패치가 자동으로 안 들어와서 누군가 주기적으로 올려 줘야 함. 실습 저장소에서는 태그 고정(`3.14-slim-bookworm` 등)으로 충분 | 출시 전에 digest 고정 + 자동 갱신 봇 |
| FastAPI 자체 인증 | 도달 경로를 없애서 같은 효과 | 박스를 다시 나누면 필수 |
| 메모리 저장소 영속화 | 이번 실습 범위 | DB나 볼륨 |
| `app/rag` 중복 정리 | 원본의 별도 실험, 우리 경로와 무관 | 원본 저장소에서 정리 |
| Spring AI 코드 삭제 | 최소 코딩. 주소를 막아 무력화 | 원본 저장소에서 삭제 |
| 해시 체인 감사 로그 (설계 #6) | 이번 실습 범위를 넘음. reasonCode와 위험 기록으로 대체 | 위험 기록에 이전 기록 해시를 이어 붙이는 방식 |
| PDP/PEP 분리 (설계 #9) | 이번 규모에서는 Spring 권한 + FastAPI 정책이 그 역할 | 정책 결정을 별도 서비스로 |

## 10. 아직 미검증인 것과 확인 방법

판정 용어는 security-audit-skill 것을 써요. **막힘**은 확인할 환경이 없어서 판정을 못 한 것, **확인 대기**는 코드로는 문제로 보이지만 실행으로 아직 증명하지 못한 것이에요. 확인 대기에는 심각도를 붙이지 않아요.

| 항목 | 판정 | 필요한 환경 | 확인 명령 | 기대 결과 |
|---|---|---|---|---|
| 송신 통제 실측 | 막힘 | OpenShell 게이트웨이 v0.1.12 | `openshell policy get --base homework-legal > base.yaml && openshell policy get --full homework-legal > full.yaml && diff base.yaml full.yaml` | 차이 없음 |
| FastAPI 비노출 실측 | 막힘 | 같은 환경 | `curl -fsS http://127.0.0.1:8000/health` (호스트에서) | 연결 거부 |
| 파일·프로세스 격리 | 막힘 | Landlock ABI 3 이상 커널 | 박스 안에서 `/opt/legal`에 파일 쓰기 시도 | 거부 |
| 브라우저 E2E (OpenShell 경유) | 막힘 | 같은 환경 + 브라우저 | 로그인 → 접수 → 안내 문구에 "(가짜 AI 안내)" | 표시됨, 전화번호는 마스킹 |
| 실제 모델 | 막힘 | 비용 승인 | 9장 첫 줄 | 승인 뒤 진행 |

컨테이너 안 E2E(로그인 없이 401, admin/admin123 401, 로그인 후 안내, 위험 입력 차단, 전화번호 마스킹)는 CI에서 매번 확인해요. 고정 admin 계정(F1)은 확인 대기였는데 13장에서 고쳐서 이 표에서 빠졌어요.

## 11. 시험 결과

| 시험 | 결과 | 어디서 |
|---|---|---|
| FastAPI 원래 시험 | 216 통과, 71 제외 (nemo 표시, 원래 기준과 같음) | 로컬 시뮬레이션, CI `fastapi-test` |
| RAG 통합 시험 | 7 통과 | 로컬, CI `fastapi-build` |
| Spring 시험 (새 `FastApiGuidanceClientTest` 4개 포함) | CI의 `gradlew build` | CI |
| 리슨 주소·H2 점검 | 모든 리슨이 127.0.0.1, `/h2-console` 404 | CI |
| 로그인→안내→차단 E2E | 401, 안내 표시, 전화번호 없음, 위험 입력 차단 (`4ffe8fb`에서 HTTP/1.1 버그 수정 뒤) | CI |
| 세 문제 시험 (간접 인젝션, 사용자 격리) | 새 시험 10개, 전체 17 통과 | 로컬, CI `fastapi-build` (`8dc089e`) |
| 샌드박스 정책 시험 | 4 통과 | CI `fastapi-test` |
| 탈출 시도·사용자 격리 실행 점검 | 쓰기 4곳·외부 연결 2곳·DNS 실패, 다른 세션 404 | CI 실행 49719368364 |
| 고정 admin 계정 회귀 (`DemoAdminAccountTest`) | 2 통과: 스위치를 끄면 admin/admin123 401, user/user123 200 | 로컬 Gradle, CI `gradlew build` |
| Spring 전체 시험 (패치 적용 뒤) | 282 통과, 실패 0 | 로컬 Gradle (`f8e83b5` 패치 기준) |
| 박스 실행에서 admin 로그인 | 401 | CI E2E 단계 |

## 12. 병합 기록 (2026-12-16)

Cathy가 추천안대로 병합하라고 해서 아래처럼 했어요.

| 항목 | 내용 |
|---|---|
| 무엇을 | 작업 브랜치 `claude/project-thread-jea7up`을 제출 브랜치 `codex/agentic-rag`에 |
| 방법 | **fast-forward**: 기준 브랜치 포인터를 작업 브랜치의 마지막 커밋으로 옮김. 병합 커밋 없음, 강제 푸시 없음, PR 없음 |
| 병합 전 기준 | `codex/agentic-rag` = `430dee4` (작업 시작 뒤 바뀐 적 없음) |
| 들어간 커밋 | `a7d3add` 빌드 확인, `fa78e83` 차단 결함 4개, `a4ef038` 고칠 목록, `4ffe8fb` HTTP/1.1·빌드 재시도, `4afcebe` md ①②③, `8dc089e` 세 보안 문제, `f5eca89` md ④, 그리고 이 기록 커밋 |

**이 방법을 고른 이유**

| 이유 | 설명 |
|---|---|
| 충돌이 날 수 없음 | `430dee4`가 작업 브랜치의 조상이라서 (`git merge-base --is-ancestor`로 확인) 합칠 때 새로 섞이는 코드가 없어요. |
| CI가 통과시킨 바로 그 커밋이 기준이 됨 | 병합 커밋을 만들면 CI가 한 번도 돌지 않은 새 트리가 생겨요. fast-forward는 녹색 CI를 받은 커밋이 그대로 제출본이 돼요. |
| 문제별로 되돌리기 쉬움 | 커밋을 하나로 뭉치지(squash) 않아서, 예를 들어 세 문제 해결만 빼고 싶으면 `git revert 8dc089e` 하나로 돼요. |
| PR 없이 한 이유 | 실습 저장소이고 PR 요청이 없었어요. 검수 기록은 이 문서와 md ②③④가 대신해요. |

**같이 바꾼 것:** CI가 `codex/agentic-rag`에 푸시될 때도 돌도록 워크플로 대상에 추가했어요. 앞으로 제출 브랜치에 무엇이 들어가든 같은 빌드·시험·격리 점검을 거쳐요.

**되돌리는 법:** 전체를 되돌리려면 `git revert --no-edit 430dee4..codex/agentic-rag`로 되돌림 커밋을 만들면 돼요. 기록을 지우는 강제 푸시는 쓰지 않아요.

**병합 뒤에도 남는 미검증:** OpenShell 안에서의 실제 실행과 Landlock 강제, 실제 모델 호출 (10장).

**병합 뒤 CI (2026-12-16):** `codex/agentic-rag`의 첫 실행(49720389083)은 빌드 단계에서 실패했어요. 원인은 코드가 아니라 Maven Central이 같은 시간에 너무 많은 요청을 받아 `429 Too Many Requests`로 돌려보낸 것이에요 (빌드 안의 재시도 3번이 모두 같은 응답). 같은 커밋 `40db126`은 작업 브랜치에서 이미 녹색이었어요. 그래서 코드는 고치지 않고 실패한 작업만 다시 돌렸어요.

**저장소 이름 변경:** Cathy가 저장소 이름을 `legal-security-refactor`로 바꿨어요. 목적도 과제 제출보다 보안 리팩터링 실습이 중심이라서, 네 문서의 제목과 목적 문구를 그 기준으로 다듬었어요.

## 13. 고정 admin 계정 수정 (2026-12-16, `f8e83b5`)

security-audit-skill로 평가했더니 F1이 나왔고, Cathy가 "수정 진행"을 골라서 고쳤어요.

**문제**

| 항목 | 내용 |
|---|---|
| 무엇이 | 원본 Spring의 `SecurityConfig`가 admin/admin123을 코드에 고정해서 만들어요. 실행 설정(profile)과 상관없이 항상 생겨요 |
| 왜 위험한가 | ADMIN 역할은 `/api/legal/intake/history`, `/summary`로 **모든 사용자의 분석 기록**을 볼 수 있어요. 비밀번호가 공개 저장소에 있으니, 8080에 닿는 사람은 누구나 사용자 격리를 건너뛸 수 있어요 |
| 이전 판단 | 9장에서 "데모 계정 교체"를 통째로 뺐었어요. 일반 계정은 자기 기록만 보니 괜찮지만, admin은 격리 자체를 무너뜨리니 뺄 대상이 아니었어요. 판단을 바꿨어요 |

**어떻게 고쳤나**

| 파일 | 바꾼 것 |
|---|---|
| `integrations/spring_guidance.patch` → `SecurityConfig.java` | 설정 스위치 `legal.demo.admin-enabled`(기본 `true`)를 받아서, `false`면 admin 사용자를 아예 만들지 않음 |
| `integrations/spring_guidance.patch` → `DemoAdminAccountTest.java` (새 파일) | 스위치를 끄고 admin/admin123 → 401, user/user123 → 200 확인 |
| `integrations/spring_guidance.patch` → `SecurityConfig.java`, `application.properties` | 쓰지 않는 `/h2-console/**` permitAll 줄과 콘솔 설정 2줄 삭제 (R1 정리) |
| `Dockerfile` → `start-app` | `-Dlegal.demo.admin-enabled=false` 추가. 다른 하드닝 값처럼 ENV가 아니라 시작 인자로 고정 |
| `.github/workflows/verify-agentic-rag.yml` | 실행 중인 박스에 admin/admin123 로그인 → 401인지 확인하는 줄 추가 |

**왜 이 방법인가**

| 후보 | 판단 | 이유 |
|---|---|---|
| 설정 스위치로 박스에서 끄기 | **채택** | 비밀이 아예 없음(만들지 않으니 맞출 비밀번호도 없음). 원본 시험 3개가 admin123을 쓰는데 기본값을 그대로 두니 원본 코드를 건드리지 않음. 패치 15줄 |
| `@Profile("demo")`로 계정 묶음 전체를 숨기기 | 안 함 | user 계정까지 사라져서 CI 로그인 시험과 화면 데모가 깨짐. 원본 시험에 profile을 다 붙여야 해서 패치가 커짐 |
| 실행마다 무작위 admin 비밀번호 | 안 함 | 비밀번호가 로그나 환경에 남을 수 있고, 박스에서 admin을 쓸 일이 없으니 만들 이유가 없음 |
| 기본값을 `false`로 | 안 함 | 더 안전한 기본값이지만 원본 시험 3개를 고쳐야 함. 우리가 배포하는 건 박스뿐이고 박스는 `false`로 고정했으니 효과는 같음. 원본 저장소를 정리할 때 기본값을 뒤집는 걸 추천 |

**증거**

| 확인 | 결과 |
|---|---|
| 새 패치가 원본 `6c0be1a`에 `--fuzz=0`로 붙는가 | 붙음, 결과 트리가 작업본과 같음 |
| Spring 전체 시험 | 282 통과, 실패 0 (로컬 Gradle) |
| 새 회귀 시험 | 2 통과 |
| 박스 실행 E2E | CI에서 admin/admin123 401 확인 |

**남은 것**: 일반 데모 계정(user, lawyer 등)은 9장대로 실제 사용자 데이터가 들어오기 전에 회원 DB로 바꿔야 해요. security-audit 평가 원본과 판정 근거는 `SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md` 2장에 있어요.


## 판 기록

- v1 · 2026-12-16 · 첫 판 (`codex/agentic-rag` e52df34와 같은 내용)

# Legal Intake · Codex 개발계획서 (/codex 양식)

base: `codex/agentic-rag@9c643a8` (CI 49730518260 녹색) · 작업 브랜치: `night/legal-1217` (이 문서가 있는 `claude/project-thread-qj39ei`에서 만든다) · coder: codex · Claude는 검수만.
업스트림: Spring/React = `legal-ai-intake-system@6c0be1a36fe94fe52cadfbe8043020173624253a` (`backend/guardrail-ready-policy-checker`), FastAPI = `legal-intake-fastapi-lab@c351a6511a6a020919702ec5995c1f65c18386bf`. 업스트림 원본은 고치지 않는다. 바뀐 것은 모두 `integrations/spring_guidance.patch`, `integrations/legal_rag.patch`, `integrations/*.py`, `Dockerfile`, `openshell/`, `.github/`에 남는다.

## I. 선언된 결정 (대표 확정 2026-12-16 "추천대로")

| ID | 결정 | 구현에서 뜻하는 것 |
|---|---|---|
| D-L1 | 회원 DB | `POST /api/auth/signup`(공개), 역할 USER만, BCrypt, 비밀번호 12자 이상·72바이트 이하, 5번 틀리면 15분 잠금, H2 메모리 유지(새 DB 서버 없음) |
| D-L2 | 데모 계정 | `legal.demo.accounts-enabled` 기본 true(업스트림 시험용), 박스 start-app은 false. CI E2E는 가입한 계정으로 로그인 |
| D-L3 | 변호사 계정 | 환경변수 `LEGAL_LAWYER_PASSWORD`가 있으면 시작 때 LAWYER 1개(`legal.lawyer.username` 기본 lawyer). 없거나 비면 안 만듦. 12자 미만이면 시작 실패 |
| D-L4 | 예산 R9 | 전체 하루 $1.00(`budget_limit_usd` 뜻을 하루로), 사용자당 하루 $0.20(`budget_owner_daily_limit_usd`), 하루 = UTC+9 자정 기준(고정 오프셋, tzdata 안 씀) |
| D-L5 | 요청 한도 | 사용자당 분당 10회(최근 60초 창), 세는 곳은 `PaidCallService.call` 한 곳, 넘으면 `SecurityError("RATE_LIMITED", 429)` + `Retry-After: 60` + 안내 "요청이 많아요. 1분 뒤에 다시 시도해 주세요." Spring도 같은 문구 |
| D-L6 | 실제 모델 | 경로만, 기본 꺼짐. Codex는 실제 모델을 부르지 않는다. 실제 1회 호출은 대표 비용 승인 뒤 낮 작업 |
| D-L7 | Redis R10 | 상태 저장소 인터페이스 + 기본 메모리. Redis 구현은 `state_backend=redis`일 때만, 새 의존성 1개(redis-py, 해시 고정). Redis 오류면 AI 안내만 `SecurityError("STATE_STORE_UNAVAILABLE",503)` → Spring 대체 안내 |
| D-L8 | 회색 분류기 R11 | 약한 신호(WEAK_SIGNAL)만 보내는 자리 + 가짜 분류기, `gray_classifier=off` 기본, 0.8초 넘거나 오류면 규칙 결과 유지, `attack`이면 강한 차단으로 셈 |
| D-L9 | 박스 2개 | `openshell/policy-web.yaml`·`policy-ai.yaml` + `start-web`·`start-ai` 스크립트만. 기본은 지금 1박스. 전환은 OpenShell 실측 뒤 |
| D-L10 | 감사 해시 체인 | 감사 JSON 줄마다 `prev`·`hash`(sha256), 프로세스마다 시작 줄, `integrations/verify_audit_chain.py`(표준 입력, 정상 0·깨짐 1). DB 없음 |
| D-L11 | 타임아웃 | 기본 A안 값 그대로. `start-app --real-model`일 때만 B: 동시 4·대기 8·대기 8초, 공급자 15초, 생성 18초, Spring 28초 |
| D-L12 | 브랜치·병합 | `night/legal-1217`에서 단위마다 커밋·푸시, CI 대상에 `night/**` 추가. 병합은 Claude 검수 + 대표 허락 뒤 fast-forward. md는 NIGHT_REPORT·REVIEW_QUEUE만 |

Claude가 안전값으로 정한 것(대표 이의 없으면 확정): D-S1 가입 회원 수 상한 1000(넘으면 503 `MEMBER_LIMIT`) · D-S2 잠긴 계정 응답 = 틀린 비밀번호와 같은 401(계정 존재 노출 안 함) · D-S3 아이디 `^[a-z0-9_]{3,30}$`, 데모 이름 5개(admin,user,user2,lawyer,lawyer2)는 가입 금지 409 · D-S4 예산 소진 안내 "오늘 AI 안내 사용량을 모두 썼어요. 내일 다시 이용해 주세요." · D-S5 한도 저장소 사용자 1000명 상한(빈 창 정리 뒤에도 차면 503 `RATE_STORE_CAPACITY_EXCEEDED`).

**예비 규칙:** 표에 없는 결정을 만나면 멈추지 않는다. 가장 안전한 기본값(꺼짐·거부·보내지 않음)을 설정 스위치 뒤에 두고 `docs/nightcoder/review/REVIEW_QUEUE.ko.md`에 결정 ID·선택지·끼워질 파일·함수를 적고 다음 단위로 간다.

## 실행 순서 (after)

L-00 → L-01 → L-02 → L-03 → L-04 → L-05 → L-06 → L-07 → L-08 → L-09 → L-10 → L-11 → L-12 → L-13. 4단위마다(L-03, L-07, L-11, L-13 뒤) 전체 검사. 예상 합계 약 11시간(단위 45~60분).

## B. 의도와 금지 해석 (전체)
- 목적: 과제 제출본(6 layer 보안 + OpenShell 1박스)을 상용 B안으로 올리되 **기본 실행은 지금과 같게** 둔다. 새 기능은 모두 스위치이고 기본은 안전 쪽.
- 이렇게 해석하지 말 것: ① "회원 DB" = PostgreSQL 추가 아님(H2 메모리). ② "Redis" = 기본 저장소를 Redis로 바꾸는 것 아님. ③ "실제 모델 1건" = Codex가 API 키로 호출하는 것 아님. ④ "박스 2개" = 기본 실행을 2박스로 바꾸는 것 아님.

## C. 마스터 대조
| 계획 | 마스터 | 같음/다름 |
|---|---|---|
| L-01~L-03 | docs/FINAL_DEVELOPMENT_PLAN.md 5-2 (3) 데모 계정→회원 DB | 같음, D-L1~3 |
| L-04 | SIX_LAYER_TUNING_PLAN.md 4장 R9 | 같음, D-L4 |
| L-05 | 8-2 B안 사용자별 분당 10회 | 같음, D-L5 |
| L-06~L-07 | R10 Redis | 다름: 기본 메모리 유지 → D-L7 |
| L-08 | 8-2 감사 해시 체인 | 같음, D-L10 |
| L-09 | 5-2 (5) 실제 모델, 8-2 B 수치 | 다름: 경로만 → D-L6, D-L11 |
| L-10 | R11 분류기 | 다름: 가짜만 → D-L8 |
| L-11 | 8-2 박스 2개 | 다름: 파일만 → D-L9 |
| L-12 | 5-2 (4) OpenShell 실측 | 같음(스크립트, 실행은 낮) |
| L-13 | 5-2 (7) 베이스 이미지 digest + 자동 갱신 | 같음 |
| 안 함 | 5-2 (2) 주민번호 날짜·Luhn | 안 넣기로 결정됨(SIX_LAYER_TUNING_RESULT.md) |

## D. 고정 아키텍처 제약
1. **패치 방식:** 업스트림은 `scripts/patch_workspace.py`(L-00)로 `.work/`에 받아 고치고 `save`로 패치를 다시 만든다. 새 패치 파일 만들지 않음. FastAPI 변경은 전부 `legal_rag.patch`, Spring 변경은 전부 `spring_guidance.patch`. 덮어쓰기 파일(`integrations/legal_rag.py`, `reference_policy.py`, `legal_ontology.json`)은 원본 그대로 integrations에서 고친다.
2. **시험 위치:** 새 FastAPI 시험은 `integrations/test_<주제>.py`(unittest만, pytest 의존 없음, cwd에 app/ 있음 가정). 새 Spring 시험은 패치 안 `src/test/...`(gradle build가 돌림).
3. **단일 관문:** 비용·한도 = `PaidCallService.call`(app/services/paid_call_service.py) 하나. 입력·출력 검사 = `ContextSessionGuard`. 감사 = `session_actions.audit_line` 하나. 로그인 = `AuthController.login` + `LoginAttemptService`. 새 관문 만들지 않음.
4. **계층:** Spring Controller → Service → Repository, 컨트롤러에 규칙 없음. FastAPI router → service → security 액션(NeMo 레지스트리 `ResourceActions.registry()`).
5. **박스:** 리슨은 127.0.0.1만, 8080만 포워드, 쓰기는 /tmp만, UID 10001, 외부 네트워크 0(`network_policies: {}`). OpenShell 정책은 `policy add --dry-run`만, `policy set` 금지.
6. **데이터:** 로그·감사·오류 응답에 원문·비밀번호·해시·API 키 없음. 세션은 sha256 앞 12자만.

## E. 금지 패턴 (검사)
- 업스트림 원본 저장소 수정·푸시(리뷰) / `.work/` 커밋(`.gitignore`)
- 새 패치 파일, fuzz 허용(`patch --fuzz=0` 유지, `patch_workspace.py check`)
- 기능별 예산·한도 저장소를 PaidCallService 밖에 만들기(grep `BudgetStore(`·`RateStore(`가 main.py와 시험에만)
- 빈 catch, 비밀값 기본값(`grep -n "password\s*=" application.properties`에 실제 값 없음)
- 시험을 끄거나 건너뛰어 녹색 만들기(`@Disabled`, `skip`, `-x test` 0건)
- 실제 외부 호출(OpenAI·Redis 원격) 시험 안에서 금지, Redis는 CI 컨테이너만
- `policy set`, 0.0.0.0 리슨, 새 포트 포워드

## F. 파일 경계 (전체)
만들 수 있음: `scripts/patch_workspace.py`, `scripts/test_patch_workspace.py`, `integrations/test_*.py`, `integrations/verify_audit_chain.py`, `integrations/requirements-redis.txt`, `openshell/policy-web.yaml`·`policy-ai.yaml`·`verify.sh`, `.github/dependabot.yml`, `docs/nightcoder/review/*.ko.md`.
고칠 수 있음: 두 패치, `Dockerfile`, `docker-compose.yml`, `.github/workflows/verify-agentic-rag.yml`, `openshell/test_policy.py`, `.gitignore`, `.gitattributes`.
읽기만: `docs/*.md`(이 계획서 포함), `ARCHITECTURE_SUMMARY.md`, `FLOWCHART.md`, `openshell/policy.yaml`(L-11에서만 비교용).
금지: `main` 브랜치, `codex/agentic-rag` 직접 푸시, 업스트림 저장소.

## H. 데이터 수명주기
| 데이터 | 생성 | 저장 | 보관 | 삭제 경로 | 범위 |
|---|---|---|---|---|---|
| 회원(legal_member) | 가입·변호사 부트스트랩 | H2 메모리 | 프로세스 수명 | 재시작 시 전부 사라짐(H2 mem, create-drop) | username 하나 |
| 로그인 실패 수·잠금 시각 | 로그인 실패 | legal_member 행 | 성공 시 0, 15분 지나면 다음 시도에서 0 | 회원과 같이 | 회원 |
| 예산 합계 | 유료 호출 예약 | 메모리(또는 Redis) | 그날(UTC+9)만 | 날짜 바뀌면 지난 날 버림 / Redis 키 TTL 48시간 | 전체 + 세션 해시 |
| 요청 한도 창 | 유료 호출 | 메모리(또는 Redis) | 60초 | 창 밖 항목 제거 / Redis 키 TTL 120초 | 세션 해시 |
| 위험 점수 | 강한 차단 | 메모리(또는 Redis) | 900초 | 기존 RiskStore 규칙 / Redis TTL 900초 | 세션 해시 |
| 감사 줄 | 보안 사건 | stdout | 박스 로그 정책 | 박스 삭제 | 원문 없음 |

## J. 빈칸 금지 설정
| 키 | 기본(박스) | 출처 | 비었을 때 |
|---|---|---|---|
| `legal.demo.accounts-enabled` | true / start-app false | properties·-D | 해당 없음(불리언) |
| `LEGAL_LAWYER_PASSWORD` | 없음 | 박스 환경 | 변호사 계정 안 만듦, 로그 1줄(값 없음) |
| `budget_owner_daily_limit_usd` | 0.20 | Settings | 기본값 |
| `request_rate_per_minute` | 10 | Settings | 기본값, 0 이하면 시작 실패 |
| `state_backend` | memory | Settings | memory |
| `redis_url` | 없음 | 환경(SecretStr) | backend=redis인데 비면 시작 실패 |
| `gray_classifier` | off | Settings | off |
| `gray_classifier_timeout_seconds` | 0.8 | Settings | 기본값 |
| `openai_base_url` | 없음 | 환경 | 없으면 SDK 기본, 있으면 `https://inference.local/`로 시작해야 함(아니면 시작 실패) |
| 가격 2개 | 없음 | 환경 | `fake_llm=false`인데 없으면 시작 실패(L-09) |

## K. 합격 숫자 (시작 → 목표)
FastAPI upstream pytest 216 → 216(0 실패) · integrations unittest 27 → ≥ 27 + 새 시험 · Spring 282 → ≥ 282 + 새 시험(0 실패) · openshell 정책 시험 4 → ≥ 4 · CI 단계 6개 녹색 + 새 단계 녹색. 숫자는 명령 출력에서 붙인다.

## L. 커밋 규칙
단위 1개 = 커밋 1개, 제목 `L-NN: <English one line>`, **모든 커밋** 꼬리말 `Co-Authored-By: Codex`. `night/legal-1217`에만 커밋·푸시(단위마다). main·codex/agentic-rag 금지. 앞 단위 CI가 빨간 채로 다음 단위 금지(빨강이면 고치는 커밋은 같은 ID `L-NN: fix ...`). Maven·PyPI 429는 30초~2분 쉬고 같은 명령 재시도, 미러 금지.

## M. 건너뛰기 조건 (밤은 멈추지 않음)
결정 표에 없는 빈칸 / 시그니처 변경 필요 / 새 라이브러리(redis 1개 외)·새 포트·forbid 경로 / 실기기·OpenShell·실제 키 필요 / 같은 시험 3번 실패 → 되는 부분만 커밋, REVIEW_QUEUE에 "막힘·이유·필요한 것", 다음 독립 단위.

## N. 보고 양식 `docs/nightcoder/review/NIGHT_REPORT_<YYYY-MM-DD>.ko.md`
```
## 브랜치
| 브랜치 | HEAD SHA(40자) | push |
## 단위별
| ID | 결과(통과/막힘/보류) | 커밋 SHA | 시험 이름·수 | 숫자 시작→끝 |
## CI
| SHA | 실행 링크 | 결론 |   ← 링크의 head_sha가 이 SHA와 같아야 함
## 숫자 (명령 출력 그대로)
pytest N passed · unittest Ran N · gradle tests N · openshell Ran N
## 명세 대비 차이
| 항목 | 한 것 | 결정 ID(없으면 '없음 — 결정 필요') |
## 결정 대기 · 막힘 · 낮 작업 · 미검증
```

## O. 공통 규칙
한국어 사용자 문구는 이 문서 그대로 복사. 로그에 원문·비밀값 없음. 기존 시험 수정은 기대값이 이 계획 결정으로 바뀐 경우만(이유를 커밋 본문에). 업스트림 시험 삭제 금지. 의존성은 redis-py 1개만(L-07).

## P. 현재 코드 근거 (기준: 업스트림 SHA + 9c643a8 패치 적용 트리)
세는 명령: `python scripts/patch_workspace.py init` 뒤 `grep -n`.
- Spring `config/SecurityConfig.java:33` `PUBLIC_POST_APIS = {"/api/auth/login","/api/intakes/classify-preview","/api/intake-events"}` · `:149-169` `InMemoryUserDetailsManager users(PasswordEncoder, @Value("${legal.demo.admin-enabled:true}") boolean)` 데모 5개(admin/admin123, user/user123, lawyer/lawyer123, lawyer2/lawyer2123, user2/user2123) · `:172` BCrypt PasswordEncoder.
- `security/AuthController.java:26-44` `login(@Valid LoginRequest)` → `authenticationManager.authenticate(...)` → `LoginResponse(token, name, role)`; 실패는 예외 → 401 JSON.
- `config/SecurityRouteInventoryTest.java:33-54` 모든 /api 라우트가 SecurityConfig 목록에 있어야 함 → 새 라우트는 목록에 추가.
- `legal/FastApiGuidanceClient.java:52` `Optional<String> guide(String caseType, String maskedStatement, String desiredNextStep, String username)`, `:78` `catch (RuntimeException)` → empty, `:24` `FALLBACK_NOTICE`, `:31` timeout-ms 기본 35000. `MinimalLegalIntakeService.java:42,53`.
- 데모 비밀번호를 쓰는 시험 4개: `grep -rln "user123\|lawyer123" src/test` → DemoAdminAccountTest, GuardTimeSeriesSecurityTest, AdditionalFiveApiIntegrationTest, AiSecurityIntegrationTest (그래서 accounts-enabled 기본 true).
- FastAPI `app/core/config.py:15-31` (fake_llm True, openai_timeout_seconds 30, generation_concurrent 2, waiters 4, wait 0.5, timeout 30, budget_limit_usd 1.00, reservation 0.01). openai_base_url 없음.
- `app/security/budget_store.py:14-34`:
```python
class BudgetStore:
    def __init__(self, limit: Decimal): ...
    def reserve(self, amount: Decimal) -> str | None: ...
    def settle(self, key: str, state: str, actual: Decimal | None = None) -> bool: ...  # REPORTED|ESTIMATED|RELEASED
```
- `app/services/paid_call_service.py` `PaidCallService(adapter, admission, budget, reservation_usd, timeout).call(source, client, instructions)`: lease → `check_generation_admission` → `check_request_budget(ticket=BudgetTicket)` → BLOCK면 `PolicyBlocked` → timeout → `client.ask` → finally `settle`.
- `app/security/resource_actions.py:21,27,37` 액션 2개 + `registry()`. `app/security/decisions.py:22` `SecurityError(code, status=503)`.
- `app/core/exceptions.py` SecurityError → `{code, description:"보안 검사를 완료하지 못했습니다."}`; PolicyBlocked → 200 `{blocked, reasonCode, answer}`.
- `app/security/session_actions.py:22-38` `_AUDIT` + `audit_line(source,*,stage,reason,outcome,rule=None,severity=None)`.
- `app/security/session_guard.py:23,31-33` `protect_input` WEAK_SIGNAL 분기(기록만).
- `app/main.py:28-36` RiskStore·AdmissionManager·BudgetStore·ResourceActions·PaidCallService 조립.
- `app/clients/llm_client.py:52` `MODEL_PRICE_NOT_CONFIGURED`, `:65` `AsyncOpenAI(api_key, timeout, max_retries=0)`.
- `Dockerfile:33-34` 업스트림 pyproject·uv.lock으로 `uv sync --locked`, `:41` integrations 시험 COPY(파일 이름 나열), `:80-95` start-app(-Dlegal.demo.admin-enabled=false 등).
- `.github/workflows/verify-agentic-rag.yml:4` 브랜치 3개만, `:72-102` E2E가 user/user123 로그인.
단위마다 "시작 전 확인" 명령 결과가 위와 다르면 그 단위는 건너뛰고 REVIEW_QUEUE.

## Q. 정합성 점검
| 새 것 | 쓰는 곳 | 읽는 곳 |
|---|---|---|
| legal_member 표 | MemberService(L-01), LoginAttemptService(L-02), LawyerAccountBootstrap(L-03) | MemberUserDetailsService(L-01) |
| 오류 코드 USERNAME_TAKEN/USERNAME_INVALID/PASSWORD_TOO_SHORT/PASSWORD_TOO_LONG/MEMBER_LIMIT | SignupController | 시험, 프론트는 상태코드만 |
| RATE_LIMITED(429) | PaidCallService(L-05) | exceptions.py 핸들러, Spring FastApiGuidanceClient |
| COST_LIMIT_BLOCKED | ResourceActions(기존) | exceptions.py(L-04 문구) |
| STATE_STORE_UNAVAILABLE(503) | Redis 저장소(L-07) | Spring 대체 안내(기존 catch) |
| 감사 prev/hash | audit_line(L-08) | verify_audit_chain.py |
| GrayVerdict attack/benign/unknown | 분류기(L-10) | session_guard(L-10) — 셋 다 읽음 |
ID 타입: username = String(가입·JWT·FastAPI 세션 원천 모두 문자열), 세션 = 문자열 sha256. 삭제 × 고유키: username UNIQUE, 회원 삭제 API 없음, 재시작 시 전부 사라져 재가입 가능 → 모순 없음.

## R. 전환 경계 (L-06·L-07: 저장소 교체)
옛 메모리 클래스(RiskStore, BudgetStore)는 **지우지 않고** 인터페이스의 메모리 구현으로 남는다. 전환 = 설정 `state_backend` 하나(기본 memory), 배포 단위 = 박스 재시작(롤링 없음, 1박스). 옛 데이터 이전 없음(메모리 상태는 재시작 때 원래 사라짐). Redis 키 이름 `legal:v1:<종류>:<세션해시|global>:<날짜?>`. 옛 코드 삭제 단위 없음.

---

# 단위 카드

공통: 시작 전 `git fetch origin && git checkout night/legal-1217 && python scripts/patch_workspace.py init`(L-00 뒤). 끝에 `python scripts/patch_workspace.py save && python scripts/patch_workspace.py check && python scripts/patch_workspace.py test all`. `S:` = `.work/spring/backend/guardrail-ready-policy-checker/src/main/java/com/ohgiraffers/handlermethod/`, `ST:` = 같은 곳 `src/test/...`, `F:` = `.work/fastapi/`.

## L-00 · 작업 틀과 CI 대상
```
files: scripts/patch_workspace.py, scripts/test_patch_workspace.py, .gitignore, .gitattributes, Dockerfile, .github/workflows/verify-agentic-rag.yml, docs/nightcoder/review/REVIEW_QUEUE.ko.md
forbid: integrations/*.patch(내용 변경 금지), main
effort: medium · after: 없음 · purpose: test · 예상 50분
```
해석 확인: 업스트림을 받아 고치고 패치를 바이트 그대로 다시 만들 수 있고, `night/**` 푸시에 CI가 돈다.
- `patch_workspace.py` (표준 라이브러리만, Windows·Linux): 하위 명령 `init`(두 업스트림을 고정 SHA로 `.work/spring`, `.work/fastapi`에 clone, `core.autocrlf=false`, Spring은 `git apply --directory=backend/guardrail-ready-policy-checker`, FastAPI는 `git apply`, 덮어쓰기 3파일을 Dockerfile과 같은 위치로 복사하고 `.git/info/exclude`에 추가, 각 트리에서 `git add -A && git commit`은 하지 않음) · `save`(Spring: `git add -A && git -c core.abbrev=7 diff --cached --no-color --no-ext-diff --relative=backend/guardrail-ready-policy-checker`, FastAPI: 같은 명령 relative 없이, 덮어쓰기 3파일은 diff에서 빼고 integrations로 되복사) · `check`(빈 임시 폴더에 init 후 save 결과가 저장소 패치와 바이트 같으면 0) · `test fastapi|spring|all`(FastAPI: `uv sync` 후 `uv run python -m unittest discover -s <repo>/integrations -p "test_*.py"`, 그리고 `uv run python -m pytest -q -m "not nemo" --ignore=tests/rag --ignore=tests/test_rag_b03_b05.py`; Spring: `gradlew(.bat) --no-daemon test`).
- `.gitignore`에 `.work/`, `.gitattributes`에 `*.patch -text`.
- Dockerfile:41 COPY를 `COPY integrations/legal_rag.patch integrations/test_*.py /tmp/legal-rag/`로.
- 워크플로 `branches`에 `night/**` 추가(기존 3개 유지).
- REVIEW_QUEUE.ko.md: 표 머리 `| 날짜 | 단위 | 막힘/결정 | 선택지 | 끼워질 파일·함수 |`만.
시험: `test_patch_workspace.py` — `test_check_regenerates_both_patches_byte_identical`(9c643a8 패치로 check 0), `test_save_excludes_overlay_files`(덮어쓰기 3파일이 diff에 없음). 클론은 로컬 경로 인자로도 받게(시험이 네트워크 없이 돌 수 있도록 `--source-spring`, `--source-fastapi` 선택 인자).
끝난 줄: `check` 출력 `spring_guidance.patch identical`, `legal_rag.patch identical`, CI가 `night/legal-1217` 첫 푸시에서 녹색.

## L-01 · 회원 저장소와 가입 API (Spring)
```
files: S:member/LegalMember.java, S:member/MemberRole.java, S:member/LegalMemberRepository.java, S:member/MemberService.java, S:member/SignupController.java, S:member/MemberUserDetailsService.java, S:config/SecurityConfig.java, ST:member/MemberSignupTest.java, integrations/spring_guidance.patch
forbid: AuthController 로그인 흐름 변경(L-02 몫), 데모 계정 값 변경
effort: high · after: L-00 · purpose: feature · 예상 60분
```
해석 확인: 누구나 USER 계정을 만들고 그 계정으로 기존 로그인 API에 로그인한다. 데모 계정은 그대로 산다.
시작 전 확인: `grep -n "PUBLIC_POST_APIS\|InMemoryUserDetailsManager users" S:config/SecurityConfig.java` → 33, 149.
```java
@Entity @Table(name = "legal_member")
public class LegalMember { @Id @GeneratedValue Long id; @Column(unique=true, nullable=false, length=30) String username;
  @Column(nullable=false, length=60) String passwordHash; @Enumerated(EnumType.STRING) MemberRole role;
  int failedLogins; Instant lockedUntil; Instant createdAt; }
public enum MemberRole { USER, LAWYER }
public interface LegalMemberRepository extends JpaRepository<LegalMember, Long> {
  Optional<LegalMember> findByUsername(String username); boolean existsByUsername(String username); }
public record SignupRequest(@NotBlank String username, @NotBlank String password) {}
public record SignupResponse(String username, String role) {}   // role = "USER"
@RestController @RequestMapping("/api/auth") class SignupController { @PostMapping("/signup") ResponseEntity<SignupResponse> signup(@Valid @RequestBody SignupRequest r) }  // 201
public class MemberService { SignupResponse signup(String username, String rawPassword); }  // 규칙 여기만
public class MemberUserDetailsService implements UserDetailsService { // DB 회원 먼저, 없으면 데모(InMemory, admin-enabled 규칙 그대로)
  UserDetails loadUserByUsername(String username); }
```
- `users()` 빈은 `UserDetailsService` 하나로 바꾸고 데모 5개는 이 서비스 안 InMemory로 유지. 역할 문자열은 데모와 같은 형식(`roles("USER")` → `ROLE_USER`).
- 오류: 409 `{"code":"USERNAME_TAKEN"}`(중복·데모 이름 5개), 400 `USERNAME_INVALID`(D-S3), `PASSWORD_TOO_SHORT`(<12자), `PASSWORD_TOO_LONG`(UTF-8 >72바이트), 503 `MEMBER_LIMIT`(D-S1 1000). 본문의 다른 필드(role 등) 무시.
- `PUBLIC_POST_APIS`에 `"/api/auth/signup"` 추가(인벤토리 시험 통과).
시험 `MemberSignupTest`: `signup_returns_201_user_role_and_login_works`, `password_11_chars_400_12_chars_201`, `password_over_72_bytes_400`, `duplicate_username_409`, `demo_names_reserved_409`, `role_in_body_is_ignored`, `password_stored_as_bcrypt_not_raw`(hash `$2`로 시작, raw와 다름), `member_limit_503`(설정으로 상한 2로 낮춰서), `existing_demo_user_still_logs_in`.
끝난 줄: Spring 시험 282 + 9 이상 0 실패, SecurityRouteInventoryTest 통과.

## L-02 · 로그인 잠금
```
files: S:security/AuthController.java, S:member/LoginAttemptService.java, S:member/LegalMemberRepository.java, S:config/ClockConfig.java, ST:member/LoginLockoutTest.java, integrations/spring_guidance.patch
forbid: 응답 본문 형식 변경, 데모 계정 잠금 처리(DB 회원만)
effort: medium · after: L-01 · purpose: feature · 예상 45분
```
해석 확인: DB 회원이 5번 틀리면 15분 동안 맞는 비밀번호도 401이고, 응답은 틀린 비밀번호와 똑같다.
```java
public class LoginAttemptService {
  boolean isLocked(String username);      // lockedUntil > clock.instant()
  void onFailure(String username);        // DB 회원만. 5번째에 lockedUntil = now + 15분, failedLogins = 0으로 다시 셈 시작
  void onSuccess(String username); }      // failedLogins = 0, lockedUntil = null
// AuthController.login: isLocked → throw new BadCredentialsException("locked"); authenticate 실패 → onFailure 후 다시 던짐; 성공 → onSuccess
@Bean Clock clock() { return Clock.systemUTC(); }   // 이미 Clock 빈이 있으면 그것을 쓰고 이 빈은 만들지 않음(@ConditionalOnMissingBean)
```
- 잠금 만료 뒤 첫 실패는 1번째로 센다. 리포지토리에 `@Lock(PESSIMISTIC_WRITE) Optional<LegalMember> findForUpdateByUsername(String)` 추가, `@Transactional`.
시험 `LoginLockoutTest`(@Primary 가변 Clock): `five_failures_lock_correct_password_401`, `lock_expires_after_15_minutes`(15분+1초 → 200), `success_resets_counter`(4실패·성공·4실패 → 안 잠김), `unknown_username_creates_no_row`, `locked_response_equals_wrong_password_response`(상태·본문 같음), `demo_user_never_locked`.
끝난 줄: 시험 6개 통과, 기존 로그인 시험 0 실패.

## L-03 · 데모 계정 스위치·변호사 계정·박스·CI E2E
```
files: S:member/MemberUserDetailsService.java, S:member/LawyerAccountBootstrap.java, .work/spring/.../src/main/resources/application.properties, ST:member/DemoAccountsSwitchTest.java, ST:member/LawyerAccountBootstrapTest.java, integrations/spring_guidance.patch, Dockerfile, .github/workflows/verify-agentic-rag.yml
forbid: 데모 비밀번호 값 변경, 업스트림 시험 4개 수정
effort: medium · after: L-02 · purpose: feature · 예상 60분
```
해석 확인: 박스에서는 데모 계정이 하나도 없고, 가입한 계정과 (비밀번호를 준 경우) 변호사 1명만 로그인한다.
- `legal.demo.accounts-enabled=true` 기본(properties에 명시). false면 데모 5개 모두 없음. admin은 둘 다 true일 때만.
- `LawyerAccountBootstrap implements ApplicationRunner`: `legal.lawyer.username`(기본 lawyer), `legal.lawyer.password`(환경 `LEGAL_LAWYER_PASSWORD`로 바인딩, properties에 값 쓰지 않음). 비면 로그 `lawyer account not created` 한 줄. 12자 미만이면 `IllegalStateException`(시작 실패). 같은 이름 회원 있으면 아무것도 안 함. 역할 LAWYER, 잠금 규칙 적용.
- Dockerfile start-app에 `-Dlegal.demo.accounts-enabled=false` 추가(비밀번호는 -D로 넘기지 않음, 환경으로만).
- CI E2E(`:72-102`): `user/user123` 로그인 대신 `POST /api/auth/signup` (`ci-user`, 16자 무작위 `openssl rand -hex 8`) 201 → 로그인 200 → 기존 안내·차단 검사 그대로. 추가 단언: `user/user123` 401, `lawyer/lawyer123` 401, admin 401.
시험: `DemoAccountsSwitchTest`(`accounts_disabled_all_five_demo_logins_401`, `accounts_disabled_signup_and_login_work`), `LawyerAccountBootstrapTest`(`password_set_creates_lawyer_role`, `password_empty_creates_nothing`, `password_11_chars_fails_startup`, `existing_member_not_overwritten`).
끝난 줄: CI 녹색(새 E2E 단언 포함). **전체 검사 1**(`test all` + `docker compose --profile image-build build`).

## L-04 · 하루·사용자 예산 (R9)
```
files: F:app/security/budget_store.py, F:app/security/resource_actions.py, F:app/core/config.py, F:app/main.py, F:app/core/exceptions.py, integrations/test_daily_budget.py, integrations/legal_rag.patch
forbid: settle 상태 이름 변경, PaidCallService 밖 예산 확인
effort: high · after: L-03 · purpose: feature · 예상 60분
```
해석 확인: 같은 사용자는 하루 $0.20(가짜 모델 20회), 전체는 하루 $1.00까지 쓰고, UTC+9 자정에 다시 찬다.
```python
KST = timezone(timedelta(hours=9))
class BudgetStore:
    def __init__(self, limit: Decimal, owner_limit: Decimal | None = None,
                 clock: Callable[[], datetime] = lambda: datetime.now(KST)): ...
    def reserve(self, amount: Decimal, owner: str | None = None) -> str | None: ...   # 그날 전체·owner 둘 다 남아야 예약
    def settle(self, key: str, state: str, actual: Decimal | None = None) -> bool: ...  # 예약한 날에 청구
    def spent(self, owner: str | None = None) -> Decimal: ...   # 오늘 합계(열린 예약 포함)
```
- 날짜가 바뀌면 지난 날 합계는 버리고 열린 예약만 남긴다. owner_limit None이면 사용자 한도 없음(업스트림 시험 호환).
- `check_request_budget`: `self.budget.reserve(ticket.amount, owner=source.context.session_id)`. 코드 `COST_LIMIT_BLOCKED` 유지.
- Settings: `budget_owner_daily_limit_usd: Decimal = Decimal("0.20")`(ge=0). main.py 조립에 전달.
- exceptions.py PolicyBlocked: reasonCode `COST_LIMIT_BLOCKED`면 answer = D-S4 문구.
시험 `test_daily_budget.py`: `test_owner_blocked_after_20_fake_calls`, `test_other_owner_still_allowed`, `test_global_blocks_at_one_dollar_across_owners`, `test_resets_at_kst_midnight`(15:00Z 전후 시계), `test_reservation_settles_to_reserving_day`, `test_owner_none_keeps_old_behaviour`, `test_api_returns_budget_message`(TestClient로 21번째 안내 요청 answer = D-S4).
끝난 줄: 7개 통과, upstream pytest 216 0 실패.

## L-05 · 사용자당 분당 10회
```
files: F:app/security/rate_store.py, F:app/security/resource_actions.py, F:app/services/paid_call_service.py, F:app/core/config.py, F:app/main.py, F:app/core/exceptions.py, S:legal/FastApiGuidanceClient.java, ST:legal/FastApiGuidanceClientTest.java, integrations/test_rate_limit.py, 두 패치
forbid: 라우터·GuidanceService에 한도 코드
effort: medium · after: L-04 · purpose: feature · 예상 60분
```
해석 확인: 같은 사용자의 11번째 AI 요청(60초 안)은 모델을 부르지 않고 429와 안내 문구를 받는다.
```python
class RateStore:
    def __init__(self, per_minute: int, capacity: int = 1000, clock: Callable[[], float] = time.monotonic): ...
    def hit(self, owner: str) -> bool: ...   # True=허용. 60초 지난 항목 제거, 빈 창 사용자 정리, 그래도 차면 SecurityError("RATE_STORE_CAPACITY_EXCEEDED")
# ResourceActions.check_request_rate(source) -> ActionDecision  BLOCK "RATE_LIMITED"; registry()에 추가
# PaidCallService.call 첫 줄(lease 전): receipt = await adapter.check("check_request_rate", source); BLOCK → raise SecurityError("RATE_LIMITED", 429)
```
- Settings `request_rate_per_minute: int = 10`(ge=1). exceptions.py: code RATE_LIMITED면 description = D-L5 문구, 헤더 `Retry-After: 60`.
- Spring `guide`: `catch (HttpClientErrorException.TooManyRequests e) { return Optional.of(RATE_LIMIT_NOTICE); }`를 RuntimeException catch 앞에. `static final String RATE_LIMIT_NOTICE = "요청이 많아요. 1분 뒤에 다시 시도해 주세요.";`
시험: `test_rate_limit.py`(`test_eleventh_call_in_60s_is_429_and_model_not_called`, `test_window_slides_after_60s`, `test_owners_independent`, `test_retry_after_header_and_message`, `test_capacity_exceeded_503`), Spring `rate_limited_reply_shows_notice_not_fallback`.
끝난 줄: 시험 통과, 기존 PaidCallService 시험 0 실패.

## L-06 · 상태 저장소 인터페이스 (메모리 기본)
```
files: F:app/security/state_store.py, F:app/security/risk_store.py, F:app/security/budget_store.py, F:app/security/rate_store.py, F:app/main.py, F:app/core/config.py, integrations/test_state_store.py, integrations/legal_rag.patch
forbid: 동작 변경(순수 리팩터), 새 의존성
effort: medium · after: L-05 · purpose: rewrite · 예상 50분
```
해석 확인: 위험·예산·한도 저장소가 프로토콜 뒤로 가고, 기본 동작은 바이트 단위로 같다.
```python
class RiskStoreProtocol(Protocol):
    def blocked(self, session: str) -> bool: ...
    def record(self, session: str, trace: str, stage: str, reason: str) -> int: ...   # 현재 RiskStore 시그니처 그대로(다르면 실제 것을 복사)
class BudgetStoreProtocol(Protocol):
    def reserve(self, amount: Decimal, owner: str | None = None) -> str | None: ...
    def settle(self, key: str, state: str, actual: Decimal | None = None) -> bool: ...
class RateStoreProtocol(Protocol):
    def hit(self, owner: str) -> bool: ...
def build_stores(settings: Settings) -> tuple[RiskStoreProtocol, BudgetStoreProtocol, RateStoreProtocol]: ...  # state_backend == "memory"만, "redis"는 L-07 전까지 NotImplementedError로 시작 실패
```
- Settings `state_backend: Literal["memory","redis"] = "memory"`, `redis_url: SecretStr | None = None`. main.py는 `build_stores`만 부른다.
시험: `test_memory_backend_is_default`, `test_build_stores_types_satisfy_protocols`, `test_redis_backend_without_url_fails_startup`. 끝난 줄: 기존 시험 전부 같은 수 통과.

## L-07 · Redis 구현 (꺼진 채)
```
files: F:app/security/redis_stores.py, F:app/security/state_store.py, integrations/requirements-redis.txt, integrations/test_redis_stores.py, integrations/legal_rag.patch, Dockerfile, .github/workflows/verify-agentic-rag.yml
forbid: 기본 backend 변경, 앱 이미지에서 Redis 서버 실행
effort: high · after: L-06 · purpose: feature · 예상 60분
```
해석 확인: `STATE_BACKEND=redis`, `REDIS_URL`을 주면 세 저장소가 Redis에 원자적으로 저장되고, Redis가 죽으면 AI 안내만 503으로 막혀 Spring이 대체 안내를 보인다.
- 의존성: PyPI 최신 안정 `redis` 한 개를 `==`로, `uv pip compile --generate-hashes`로 `requirements-redis.txt`. Dockerfile:34 뒤에 `uv pip install --python /opt/legal/venv/bin/python --require-hashes -r requirements-redis.txt`(업스트림 lock 안 건드림). 버전은 NIGHT_REPORT에.
- 클라이언트: `socket_timeout=0.25, socket_connect_timeout=0.25`, 재시도 없음. 연산은 Lua 스크립트 1개씩(예약·청구·한도·위험 기록)으로 원자적. 키·TTL은 H·R절. 모든 `redis.RedisError` → `SecurityError("STATE_STORE_UNAVAILABLE", 503)`. 위험 확인 실패도 같은 503(열어 주지 않음).
- CI: 새 단계 — `redis:<최신 8.x>@sha256:<digest>` 컨테이너 + fastapi-test 단계 이미지에서 `REDIS_TEST_URL`로 `test_redis_stores.py` 실행. 이 단계에서 `REDIS_TEST_URL`이 없으면 시험은 **실패**(건너뜀 금지). 로컬에 Redis 없으면 이 파일만 건너뛰고 NIGHT_REPORT 미검증에 적음.
시험: `test_budget_same_rules_as_memory`(L-04 시험 시나리오 재사용), `test_rate_same_rules_as_memory`, `test_risk_lock_same_as_memory`, `test_concurrent_reserve_never_exceeds_limit`(50 동시), `test_redis_down_returns_503_and_spring_fallback_path`(잘못된 포트), `test_keys_have_ttl`.
끝난 줄: CI Redis 단계 녹색. **전체 검사 2**.

## L-08 · 감사 해시 체인
```
files: F:app/security/session_actions.py, integrations/verify_audit_chain.py, integrations/test_audit_chain.py, integrations/legal_rag.patch
forbid: 감사 줄에 원문 추가, 기존 필드 이름 변경
effort: low · after: L-07 · purpose: feature · 예상 40분
```
- `audit_line`이 `prev`(앞 줄 hash, 첫 줄은 `"0"*64`)와 `hash = sha256(prev + json.dumps(record_without_hash, ensure_ascii=False, sort_keys=True, separators=(",",":")))`를 더한다. 모듈 수준 `threading.Lock`. 프로세스 시작 시 첫 줄 `event:"chain_start"`.
- `verify_audit_chain.py`: stdin의 JSON 줄 중 event가 security·chain_start인 줄만, 깨지면 줄 번호와 함께 exit 1, 정상 0.
시험: `test_chain_verifies`, `test_edit_one_line_detected`, `test_deleted_line_detected`, `test_no_raw_text_in_any_field`, `test_threads_keep_chain`(스레드 20개).

## L-09 · 실제 모델 경로 (꺼진 채) + B 수치
```
files: F:app/core/config.py, F:app/clients/llm_client.py, F:app/main.py, integrations/test_real_model_path.py, integrations/legal_rag.patch, Dockerfile, openshell/test_policy.py
forbid: 실제 API 호출, 키 값을 저장소에, network_policies 변경
effort: medium · after: L-08 · purpose: feature · 예상 50분
```
해석 확인: `start-app --real-model`이면 가짜 모델이 꺼지고 B 수치와 `https://inference.local/v1`로 시작하며, 가격·키가 없으면 시작이 실패한다. 인자 없으면 지금과 같다.
- Settings `openai_base_url: str | None = None`(있으면 `https://inference.local/`로 시작해야 함, 아니면 ValidationError). `AsyncOpenAI(..., base_url=settings.openai_base_url)`.
- `fake_llm=false`인데 가격 2개 없으면 lifespan에서 시작 실패(`MODEL_PRICE_NOT_CONFIGURED`). 키가 없으면 기존 ValueError 그대로.
- start-app: 첫 인자 `--real-model`이면 `FAKE_LLM=false OPENAI_BASE_URL=https://inference.local/v1 GENERATION_CONCURRENT=4 GENERATION_WAITERS=8 GENERATION_WAIT_SECONDS=8 OPENAI_TIMEOUT_SECONDS=15 GENERATION_TIMEOUT_SECONDS=18`, Spring `-Dlegal.guidance.timeout-ms=28000`. 그 외 인자는 거부(exit 2).
시험(가짜 HTTP 서버 또는 respx 없이 `httpx.MockTransport` 불가하면 클라이언트 생성만 검사): `test_default_is_fake_and_a_values`, `test_base_url_must_be_inference_local`, `test_real_mode_without_prices_fails_startup`, `test_start_app_real_model_sets_b_values`(스크립트를 `sh -n`과 env 출력 모드로 검사). 낮 작업: 실제 1회 호출.

## L-10 · 회색 영역 분류기 자리 (꺼진 채)
```
files: F:app/security/gray_classifier.py, F:app/security/session_guard.py, F:app/core/config.py, F:app/main.py, integrations/test_gray_classifier.py, integrations/legal_rag.patch
forbid: 강한 규칙 결과 변경, 실제 모델 호출
effort: medium · after: L-09 · purpose: feature · 예상 50분
```
```python
GrayVerdict = Literal["attack", "benign", "unknown"]
class GrayZoneClassifier(Protocol):
    async def classify(self, text: str) -> GrayVerdict: ...
class FakeGrayZoneClassifier:   # 시험용 정해진 문장 표 → attack, 나머지 benign
    async def classify(self, text: str) -> GrayVerdict: ...
# ContextSessionGuard(..., classifier: GrayZoneClassifier | None = None, timeout: float = 0.8)
# protect_input WEAK_SIGNAL 분기에서만: asyncio.timeout(timeout) 안에서 classify. attack → 강한 차단과 같게(record strong + PolicyBlocked "GRAY_ZONE_ATTACK"). benign/unknown/시간초과/예외 → 지금처럼 기록만 통과
```
- Settings `gray_classifier: Literal["off","fake"] = "off"`, `gray_classifier_timeout_seconds: float = 0.8`. 감사 줄 reason에 `GRAY_ZONE_ATTACK`·`GRAY_ZONE_TIMEOUT`.
시험: `test_off_by_default_no_call`, `test_only_weak_signal_reaches_classifier`, `test_attack_blocks_and_counts_risk`, `test_timeout_keeps_rule_result`, `test_exception_keeps_rule_result`, `test_r7_benign_set_still_0_of_40_false_positives`(integrations/test_policy_tuning.py 목록 재사용).

## L-11 · 박스 2개 파일 (기본 1박스 유지)
```
files: openshell/policy-web.yaml, openshell/policy-ai.yaml, openshell/test_policy.py, Dockerfile, docker-compose.yml
forbid: openshell/policy.yaml 변경, 기본 start-app 변경
effort: medium · after: L-10 · purpose: feature · 예상 50분
```
해석 확인: 같은 이미지에 `start-web`, `start-ai`가 생기고 정책 파일 2개가 시험으로 검사되지만, 기본 실행은 지금 1박스다.
- policy-web: policy.yaml과 같은 파일 규칙, 네트워크는 AI 박스 8000만. policy-ai: 같은 파일 규칙, 네트워크는 inference.local(+Redis 쓰면 Redis)만. **OpenShell 박스 간 네트워크 문법은 저장소 문서에 없다** → 그 항목은 `network_policies: {}`로 두고 YAML 주석 없이 REVIEW_QUEUE에 "박스 간 허용 문법 실측 필요"(예비 규칙). 
- start-web: Spring만 `-Dlegal.guidance.base-url=${LEGAL_AI_URL}`(비면 exit 2), CPU1·1Gi 권장은 compose 주석. start-ai: uvicorn `0.0.0.0:8000`이 아니라 `${AI_BIND:-127.0.0.1}`(전환은 낮 작업).
시험(`openshell/test_policy.py` 추가): `test_web_and_ai_keep_landlock_and_uid`, `test_web_and_ai_read_write_only_tmp`, `test_default_policy_unchanged`(sha256 고정), `test_start_web_requires_ai_url`. **전체 검사 3**.

## L-12 · OpenShell 실측 스크립트 (실행은 낮)
```
files: openshell/verify.sh, openshell/test_policy.py, .github/workflows/verify-agentic-rag.yml
forbid: policy set, 박스 밖 포트 추가
effort: medium · after: L-11 · purpose: test · 예상 45분
```
해석 확인: 대표가 OpenShell 있는 PC에서 `sh openshell/verify.sh`만 돌리면 실측 결과 표가 나온다.
- 순서: 이미지 빌드 → `openshell sandbox create --no-auto-providers --cpu 2 --memory 2Gi` (docker-compose.yml 주석의 명령 그대로) → 8080 포워드 → 검사: 정책 `policy add --dry-run`으로 base/full 차이 출력, 8000 외부 접속 거부, `/opt/legal` 쓰기 거부(Landlock), `/tmp` 쓰기 허용, 외부 1.1.1.1:443 실패, 가입→로그인→안내(가짜 AI 문구)→URL 입력 차단, 감사 줄 `verify_audit_chain.py` 0 → 각 줄 `PASS|FAIL 이름` → 박스 삭제.
- `sh -n` 문법 검사와 shellcheck(가능하면)를 CI에. 실제 실행은 CI에서 안 함.
시험: `test_verify_script_has_no_policy_set`, `test_verify_script_cleans_up_sandbox`(trap 있음).

## L-13 · 베이스 이미지 digest 고정 + Dependabot
```
files: Dockerfile, .github/dependabot.yml, .github/workflows/verify-agentic-rag.yml, openshell/test_policy.py
forbid: 자동 병합, 이미지 메이저 버전 변경
effort: low · after: L-12 · purpose: fix · 예상 40분
```
- Dockerfile `FROM` 5개와 `COPY --from=` 이미지 2개(uv, temurin jre)를 `태그@sha256:<digest>`로(지금 태그 유지, digest는 `docker buildx imagetools inspect`로).
- dependabot.yml: `docker`(/ 디렉터리) + `github-actions`, 주 1회, PR만, `open-pull-requests-limit: 3`.
시험: `test_every_from_is_digest_pinned`(정규식), `test_actions_pinned_by_sha`. 끝난 줄: CI 녹색. **전체 검사 4** + NIGHT_REPORT.

## 점검 연결 (/merge 16번 고정 10 중 해당)
비용 관문(PaidCallService 하나) · 격리(세션 해시·username) · 결과 모름(Redis 503 → 대체 안내) · 빌드별 설정(박스 -D) · 단일 감사.

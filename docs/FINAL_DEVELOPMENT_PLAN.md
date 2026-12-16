# Legal Intake 보안 리팩터링 최종 설계·개발계획서 (갱신판)

> 갱신일 2026-12-16. Cathy가 처음 쓴 "Legal Intake 제출판 최종 설계·개발계획서"를 이번 리팩터링 결과에 맞게 고친 판이에요. 장 구성은 원본과 같아요.
> 저장소: `ai-agent-orchestrator/legal-security-refactor` (옛 이름 `homework-legal-security`). 목적이 과제 제출보다 **보안 리팩터링 실습**으로 바뀌었어요.
> 기준 브랜치 `codex/agentic-rag` = `5f44701` (CI 실행 49726281808 녹색). 원래 검수 기준은 `430dee4`였어요.

## 1. 목표와 현재 기준선

로펌 초동 상담 준비를 시연하면서, 그 위에서 AI 보안을 직접 고쳐 보는 실습이에요. React에서 합성 문의를 접수하면 Spring이 로그인과 사건 소유를 확인하고, 같은 OpenShell 박스 안의 FastAPI가 준비자료를 검색해 인용한 출처만 붙여 답해요.

| 요건 | 430dee4 (원래 계획서 시점) | 지금 (5f44701) | 근거 |
|---|---|---|---|
| RAG 챗봇 | 유형별 검색, 재검색 1회, 출처 ID 검증. 출처를 "검색한 것"으로 표시 | 같은 경로 + **답에 실제로 인용한 안내문만 출처**로 표시, 지어낸 인용은 `BLOCKED_UNVERIFIED_CITATION`으로 차단 | `legal_rag.py`, RAG 시험 17개 |
| 온톨로지 + LLM 서빙 | 유형 메타데이터만, 관계 없음 | `legal_ontology.json`의 유형→준비항목→안내문 관계가 검색 후보를 실제로 정함 (`민사 → 임대차 보증금 → 계약서·종료 통지 → G02`). 모델은 가짜 모델 | `legal_ontology.json`, `a4ef038` |
| React·Spring E2E | Spring과 FastAPI가 서로 못 부름 (박스 2개) | 박스 1개 안에서 Spring 접수 결과 화면이 FastAPI를 loopback으로 호출. CI가 로그인→안내→차단을 매번 확인 | `spring_guidance.patch`, CI E2E 단계 |
| 실제 모델 | 미검증 | **아직 안 함** (비용 승인 뒤) | 5장 |

## 2. 최종 실행 설계

```text
[React 기존 접수 화면]
        |  127.0.0.1:8080 만 포워딩
        v
+-- OpenShell 박스 1개 (UID 10001, Landlock, 앱 경로 읽기 전용, /tmp만 쓰기) ------+
|  송신 정책 {} (전부 차단), provider 자동 연결 끔, CPU 2 / 메모리 2Gi           |
|                                                                                |
|  Spring :8080  로그인(JWT, 실행마다 새 키), 사건 소유 확인                     |
|                고정 admin 없음, H2 콘솔·검색·Spring AI 경로 닫힘               |
|       |  loopback, HTTP/1.1, 세션 ID = 로그인 사용자에서 만든 고정 값         |
|       v                                                                        |
|  FastAPI :8000 (127.0.0.1만)                                                   |
|    입력: 세션 위험 → 정책 → PII 마스킹 → 참조(URL·IP) 차단                     |
|    검색: 온톨로지 관계로 후보 → 공용 안내문 + "내 사건 문서"만 → 최대 2개       |
|          문서는 들어올 때 분류기로 숨은 명령 문단 격리                         |
|    생성: 요청마다 바뀌는 경계로 자료를 감싸서 가짜 모델 1회 (예산·동시성 관문) |
|    출력: 정책 → 카나리·경계 노출 차단 → 인용 확인 → PII 마스킹 → 인용한 출처만 |
+--------------------------------------------------------------------------------+
        |
        v
[Spring 기존 응답 계약 → React 결과]
```

| 결정 | 원래 계획서 | 지금 | 이유 |
|---|---|---|---|
| 박스 수 | 2개 유지안 60분 실증, 안 되면 1개 검토 | **1개로 확정** | 박스 2개는 서로 부를 길이 없었고 8000이 호스트로 열려 있었어요. 1개면 loopback 하나로 끝나고 바깥에는 8080만 남아요 (md ① 7-1) |
| 하드닝 값 위치 | 이미지 ENV | **시작 스크립트 `start-app`의 `export`·`-D`** | OpenShell이 이미지 ENV를 넘기지 않을 수 있어요. 넘기지 않으면 H2 콘솔이 켜지고 0.0.0.0에 열려요 |
| provider | 실제 모델 때 승인 | **`--no-auto-providers`로 자동 연결 끔**, 정책 변경은 `policy add --dry-run`만 | provider가 몰래 송신 규칙을 더할 수 있어요 |
| FastAPI 인증 | 언급 없음 | 새로 넣지 않음. 박스 밖에서 도달할 길을 없앰 | 같은 효과를 코드 0줄로 (md ① 7-2) |
| 고정 admin | 언급 없음 | **박스 실행에서 아예 만들지 않음** (`legal.demo.admin-enabled=false`) | admin/admin123은 모든 사용자 분석 기록을 봐요 (security-audit F1, md ① 13장) |

## 3. 코드 재사용 결정

| 소스 (고정 커밋) | 쓰는 것 | 이번에 바꾼 것 |
|---|---|---|
| [legal-ai-intake-system](https://github.com/ai-agent-orchestrator/legal-ai-intake-system/tree/6c0be1a36fe94fe52cadfbe8043020173624253a) `6c0be1a` | React·Spring 화면, 로그인, API 계약 | 패치 하나(`spring_guidance.patch`): FastAPI 호출 클라이언트, admin 스위치, H2 콘솔 줄 삭제, 시험 6개 |
| [legal-intake-fastapi-lab](https://github.com/ai-agent-orchestrator/legal-intake-fastapi-lab/tree/c351a6511a6a020919702ec5995c1f65c18386bf) `c351a65` | 접수·안내, 정책, 마스킹, 세션 위험, 동시성, 예산, 모델 어댑터 | 패치 하나(`legal_rag.patch`) + 새 파일 3개(`legal_rag.py`, `reference_policy.py`, `legal_ontology.json`). 미러 원본 `policy_core.py`는 손대지 않음 |
| [langchain-rag-research-agent](https://github.com/ai-agent-orchestrator/langchain-rag-research-agent) | RuleLabeler의 규칙 모양만 참고 | 코드 import 없음 (저장소 결합을 피함) |
| [ai-security-architecture](https://github.com/ai-agent-orchestrator/ai-security-architecture) | 6 layer 설계 기준 | 어긋난 곳은 md ① 4장, md ③ |
| [spring-ai-privacy-guardrails](https://github.com/ai-agent-orchestrator/spring-ai-privacy-guardrails) | 주민번호 날짜 검사, 카드 Luhn 규칙 **아이디어만** (추천, 아직 안 옮김) | 라이브러리째 넣지 않음: 2.7배 느리고 계좌를 놓치고 의존성이 늘어요 (md ⑤ 1장) |
| [security-audit-skill](https://github.com/ai-agent-orchestrator/security-audit-skill) `c1c8a8c` | 평가 절차와 검증기 | `/security` 스킬로 연결 |
| AI-agents-for-cybersecurity, langsmith-multi-agent-nemoclaw | 검색 분기·격리 검증 방식 (원래 계획서와 같음) | 바꾼 것 없음 |

새로 들어온 것: DB 서버 0, 벡터 DB 0, 외부 검색 0, 네트워크 스캐너 0, 새 Python·Java 의존성 0.

## 4. 보안 경계 (6 layer + 격리)

| layer | 원래 계획서 | 지금 상태 | 시험 |
|---|---|---|---|
| 1. 권한·데이터 경계 | Spring 권한, 필요한 값만 전달 | + FastAPI는 loopback만, 고정 admin 없음, **사용자 격리**: 사건 주인이 아니면 404, 사용자별 문서 칸(`TenantDocuments`), 검색 함수에 `tenant` 필수 | CI "Tenant isolation", RAG 시험 |
| 2. 세션 위험 | 누적 위험 검사 | 그대로 (수치 튜닝은 md ③ R4, 미개발) | 원래 시험 216 |
| 3. 입력 방어 | 인젝션 정책, PII, 참조 차단 | + **간접 인젝션**: 문서가 들어올 때 분류기로 숨은 명령 문단 격리, 프롬프트 안에서 요청마다 바뀌는 경계로 자료 감쌈 | RAG 시험 (숨은 명령 11종 격리, 정상 5문장 통과) |
| 4. 자원 | 동시성·대기·예산 | 그대로 + 박스 CPU 2·메모리 2Gi | 원래 시험, 설정 |
| 5. 출력 방어 | 정책, PII, 검색 밖 ID 거부 | + 카나리·경계 노출 차단(`BLOCKED_PROMPT_LEAK`), 인용한 것만 출처, 지어낸 인용 차단 | RAG 시험 |
| 6. 감사 | 요청 ID·사유 | reasonCode와 위험 기록 (해시 체인은 뺌) | 원래 시험 |
| 격리 | UID 10001, 읽기 전용, deny-all | 같음 + 정책 파일 시험 4개, CI가 쓰기 4곳·외부 연결 2곳·DNS 실패를 직접 시도 | `test_policy.py`, CI "Containment" |

## 5. 남은 작업과 승인 기준

### 5-1. 원래 계획서 5장 대비

| 순서 | 원래 작업 | 상태 | 커밋 / 남은 이유 |
|---|---|---|---|
| 1 | 격리 검증 | **절반**: 설정·CI 컨테이너 실측 끝 / OpenShell 게이트웨이·Landlock 실측 남음 | `fa78e83`, `8dc089e` / 이 환경에 게이트웨이·커널 없음 |
| 2 | E2E 연결 | **끝** (박스 1개 결정 포함) | `fa78e83`, `a4ef038`, `4ffe8fb` |
| 3 | 온톨로지 최소 경로 | **끝** | `a4ef038` |
| 4 | 실제 모델 1회 | **남음** | 비용 승인 필요 |
| 5 | Claude 검수와 증거 | **끝** (md 6개, security-audit 평가) | `4afcebe` ~ `5f44701` |

### 5-2. 앞으로 할 일 (모두 Cathy 허락 뒤)

| 순위 | 할 일 | 규모 | 근거 문서 |
|---|---|---|---|
| 1 | md ③ R7 → R1~R6 → R8: 정상 법률 문장 세트로 숫자 재고, 규칙 강·약 등급, 오탐 4종 좁히기, 누락 보강, 위험 셈은 강 등급만·900초, 출력 전용 규칙, 타임아웃 순서, JSON 감사 로그 | 파일 6~8개, 패치 2개 재생성 | md ③ 4장 |
| 2 | 주민번호 날짜 검사·카드 Luhn·계좌/카드 이중 매칭 제거 (Spring 마스킹) | 작음 | md ⑤ 1-3 |
| 3 | 일반 데모 계정(user, lawyer 등) → 회원 DB와 비밀번호 정책 | 중간 | md ① 9장 |
| 4 | OpenShell 실측: base/full 정책 비교, 호스트에서 8000 거부, Landlock 쓰기 거부, 브라우저 E2E | 환경 준비 후 1~2시간 | md ① 10장 |
| 5 | 실제 모델 1건: `OPENAI_BASE_URL=https://inference.local/v1`, 키는 provider가 보관 | 1~2시간 + 비용 | md ① 9장 |
| 6 | 상용 B안: R9 사용자별 예산, R10 Redis, R11 애매한 문장만 작은 분류기, 박스 2개 분리 | 큼 | md ③ 7·8장 |
| 7 | 출시 전: 베이스 이미지 digest 고정 + 자동 갱신 | 작음 | md ① 9장 |

## 6. 환경과 분담

| 항목 | 지금 |
|---|---|
| 실행 환경 | GitHub Actions에서 이미지 빌드, 원래 시험, 컨테이너 격리 시도, E2E, 사용자 격리를 매번 실행. OpenShell 실측은 Linux 또는 WSL2 + Landlock ABI 3 이상 + 게이트웨이 v0.1.12 필요 |
| 크레딧 | 실제 모델 호출은 0회. 원래 계획서의 키 분리 원칙 그대로 (키는 provider, 이미지·프론트·Git·로그에 없음) |
| 브랜치 | 작업은 `claude/project-thread-jea7up`, 기준은 `codex/agentic-rag`에 Cathy 허락마다 fast-forward |
| 검수 | `/security` (security-audit-skill `c1c8a8c` 고정), `/merge` |

## 7. 문서 목록

| 번호 | 파일 | 내용 | 상태 |
|---|---|---|---|
| ① | [`SECURITY_REVIEW_AND_REFACTOR.md`](SECURITY_REVIEW_AND_REFACTOR.md) | 검수 결과, 6 layer 평가, NemoClaw 리팩터링안, 최종안, 판단 근거, 고친 방법, 병합 기록, admin 수정 | 끝 |
| ② | [`SECURITY_STUDY_GUIDE.md`](SECURITY_STUDY_GUIDE.md) | 공부자료: 흐름도(통짜·전체·부분 확대), 리팩토링 요약표, 항목별 설명 | 끝 |
| ③ | [`SIX_LAYER_TUNING_PLAN.md`](SIX_LAYER_TUNING_PLAN.md) | 6 layer 세부 수치 진단, 튜닝·리팩토링 계획(R1~R11), 효과, NemoClaw A/B, NemoClaw 붙였을 때 최선 세팅 | 문서 끝, 개발은 허락 대기 |
| ④ | [`SECURITY_THREE_PROBLEMS_PRESENTATION.md`](SECURITY_THREE_PROBLEMS_PRESENTATION.md) | 발표자료: 간접 인젝션, egress·읽기 전용, 사용자 격리 | 끝 |
| ⑤ | [`SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md`](SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md) | privacy-guardrails 추천, security-audit-skill 평가, /security 스킬 평가 | 끝 |
| ⑥ | `FINAL_DEVELOPMENT_PLAN.md` (이 문서) | 최종 설계·개발계획서 갱신판 | 끝 |

## 판 기록

- v1 · 2026-12-16 · 첫 판 (`codex/agentic-rag` e52df34와 같은 내용)

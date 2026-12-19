**한국어** · [English](README.md)

## A안과 A+B안 · security-audit 비교 평가표

A안은 합성 회귀 시험으로, A+B안은 엔진 통합 CI로 검증했습니다. 실제 OpenShell 운영 환경과 실제 모델의 성능은 실측 대기입니다.

### 리팩터 결과 정리표

| 검수 항목 | 리팩터 전 | A안 · 리팩터 + NemoClaw |
|---|---|---|
| 접근·사건 격리 | FastAPI 8000이 호스트에 노출 | 8000 내부 전용 · 타 사용자 사건 **404** |
| Spring→FastAPI | 화면과 AI 안내 연결 단절 | 로그인→안내→차단 **CI 통과** |
| 문서·인용 | 검색 결과 전체를 출처로 표시 | 실제 인용만 표시 · 근거 없는 인용 차단 |
| 입력·출력 | 입력 오탐 **11/40**, 공격 누락 **12/30**, 출력 오탐 **4/4** | 같은 합성 세트에서 각각 **0/40**, **0/30**, **0/4** |
| 실행 경계 | 두 박스 연결 실패 · 하드닝 설정 누락 | 한 박스·송신 차단 정책 · Docker 격리 확인 |

### A안 vs A+B안 상용 엔진

서버 전체의 최대 동시 접속 수와 실제 모델 처리량은 별도 실측 항목입니다.

| 평가 항목 | A안 | A+B안 · 상용 엔진 |
|---|---|---|
| 모델 호출 슬롯 설정 | 동시 **2건** | 공유 Redis 사용 시 합산 **4건** · 독립 프로세스 2개의 합성 시험 요청 **12건 모두 완료** |
| 예산 통제 | 호출 전 예약·정산 | 전체·사용자별 일 한도와 한국시간 자정 초기화 검증 |
| 입력 보안 | 강·약 규칙과 개인정보 마스킹 | 계좌·카드·도로명 마스킹 확대, 약한 신호만 보조 분류 |
| 모델 연동 | 모의 모델로 안내 경로 검증 | 마스킹 처리와 모의 HTTP 호출 **CI 통과** |
| 감사 증적 | 요청 원문을 제외한 JSON 로그 | 해시 체인 무결성 검증, 운영 지표 집계 |

#### 슬롯 부하 시험 · 실제 사용에서는 어떤 차이가 있나

**16슬롯을 초기 운영 후보로 잡았습니다.** 초당 12건을 보낸 모의 시험에서 360건을 모두 처리했고, 성공한 응답의 95%는 0.81초 이내에 도착했습니다. 이 결과와 현재 기능 범위를 보면 **1~5인 부티크 로펌의 내부 상담 준비 도구로는 충분히 검토할 만합니다.** 실제 운영값은 사용할 모델로 부하를 다시 확인한 뒤 확정합니다.

**슬롯은 AI가 동시에 답변을 만드는 자리**입니다. 4슬롯이면 네 건까지 답변을 만들고, 자리가 모두 차면 다음 요청은 대기합니다. 대기열까지 차면 새 요청이 거절될 수 있습니다.

초당 12건씩 요청이 들어오고, 모의 모델이 답변 하나를 만드는 데 0.8초가 걸리는 조건에서 비교했습니다.

| 동시 답변 자리 | 안내를 받은 요청 | 성공 처리량 | 성공 응답의 95%가 걸린 시간 |
|---:|---:|---:|---:|
| 4슬롯 | 162/360건 · **55% 거절** | 초당 4.68건 | 2.46초 이내 |
| 8슬롯 | 304/360건 · **15.56% 거절** | 초당 9.30건 | 1.62초 이내 |
| 16슬롯 | **360/360건** · 거절 0건 | 초당 11.45건 | 0.81초 이내 |

**사용자가 몰릴 때 차이가 납니다.** 같은 모의 조건에서 초당 6건은 8슬롯으로 모두 처리했고, 초당 12건은 시험한 설정 중 16슬롯에서 모두 처리했습니다. 다만 모의 모델의 대기 시간을 2초로 늘리자, 초당 12건을 받는 16슬롯도 **28.33%를 거절**했습니다. 운영에서는 이용자가 가장 몰리는 시간대의 요청량과 실제 모델의 응답 속도를 함께 측정해 슬롯을 정합니다.

[기존 security-audit 평가](docs/SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md) · [리팩터 검수 상세](docs/SECURITY_REVIEW_AND_REFACTOR.md) · [A안 CI](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49729950099)

<!-- docs:start -->
## 문서 진행표

| 순서 | 종류 | 문서 (최신) | 버전 | 마지막 날짜 | 핵심 내용 요약 |
|---|---|---|---|---|---|
| 1 | 개발계획서 | [최종 설계·개발계획서](docs/FINAL_DEVELOPMENT_PLAN.md) | v2 | 2026-12-17 | Cathy가 처음 쓴 최종 설계·개발계획서를 리팩터링 결과로 고친 판. 목표와 기준선(430dee4 → 5f44701), OpenShell 박스 하나 실행 설계, 재사용 코드, 6 layer와 격리, A안 검증 작업 |
| 2 | 개발계획서 | [6 layer 튜닝·리팩토링 계획서](docs/SIX_LAYER_TUNING_PLAN.md) | v2 | 2026-12-17 | 6 layer 실측, A안(R1~R8) 개발 계획, OpenShell 한 박스 구성과 검수 기준 |
| 3 | 개발 결과 | [6 layer 튜닝 A안 개발 결과](docs/SIX_LAYER_TUNING_RESULT.md) | v2 | 2026-12-17 | 계획서 A안(R1~R8)을 개발한 결과. 오탐 11/40→0/40, 누락 12/30→0/30, 출력 오탐 4/4→0/4, 잠금 15분(마지막 사건부터), 감사 JSON, Spring 35초. 고친 파일·시험 결과·넣지 않은 것과 이유 |
| 4 | 검수 | [보안 검수와 NemoClaw 리팩터링안](docs/SECURITY_REVIEW_AND_REFACTOR.md) | v2 | 2026-12-17 | 과제 보안 검수 결과(차단 결함 4개 포함), 6 layer 장단점, NemoClaw 리팩터링안과 최종안, 판단 근거, 항목별로 어떻게 고쳤는지(파일·커밋), 고정 admin 계정 수정 |
| 5 | 보안 평가 | [security-audit 평가와 가드레일 추천](docs/SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md) | [v1](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/e52df34/docs/SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md) | 2026-12-16 | security-audit-skill 기준 평가 결과, spring-ai-privacy-guardrails에서 더하거나 바꿀 것 추천, 검수 문서 수정 제안, /security 스킬 실용성 평가 |
| 6 | 발표자료 | [보안 문제 세 가지 발표자료](docs/SECURITY_THREE_PROBLEMS_PRESENTATION.md) | v2 | 2026-12-17 | 간접 프롬프트 인젝션, 샌드박스 외부 송신·읽기 전용, 사용자 간 데이터 격리를 문제 → 원리 → 우리 설계 → 해결 → 증거 순으로 정리하고 검증 질문에 답함 |
| 7 | 공부자료 | [AI 보안 스터디 가이드](docs/SECURITY_STUDY_GUIDE.md) | [v1](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/e52df34/docs/SECURITY_STUDY_GUIDE.md) | 2026-12-16 | 강사 시점 공부 노트. 재설계 보안 흐름도(간단한 한 장, 전체, 부분 확대), 리팩토링 이유와 방법 요약표, 항목별 자세한 설명 |
| 8 | 개발 환경 점검 | [로컬 구동 검증](docs/LOCAL_ENVIRONMENT_CHECK.md) | v2 | 2026-12-17 | night/legal-1217을 Windows에서 Docker 없이 FastAPI·Spring·화면까지 띄워 확인. 자동 시험 결과, 미확인 항목, 실행 명령 |
| 9 | 진행 현황 | [남은 작업 현황](docs/REMAINING_WORK.md) | v2 | 2026-12-17 | A안 완료 항목과 OpenShell 실측 등 남은 검증 작업 |
| 10 | 초기 환경 셋업 | [초기환경셋업.md](docs/초기환경셋업.md) | v2 | 2026-12-17 | Windows PowerShell에서 WSL 2·Ubuntu 설치, Docker Desktop 다운로드 및 연동, NVIDIA NemoClaw 설치, OpenShell과 A+B안 평가 환경 확인 |
| 11 | 설계서 | [Rag-DB 설계서](docs/RAG_DB_DESIGN.md) | v1 | 2026-12-18 | PostgreSQL·pgvector 범용 문서 적재와 Top-K 검색 |
| 12 | 설계서 | [Rag-DB 설계서 · 새 A안](docs/RAG_DB_DESIGN_A_PLAN.md) | v1 | 2026-12-18 | 상업용 개발 버전과 비교할 일반 범용 모델 구현 · 사건 DB, 공개 법령·판례 검색, 인용 근거 표시 |
| 13 | 개발계획서 | [Rag-DB 개발계획서 · 새 A안](docs/RAG_DB_DEVELOPMENT_PLAN_A.md) | v2 | 2026-12-18 | 11번 범용 Rag-DB와 12번 새 A안 설계서를 구현하는 개발계획서. PostgreSQL·pgvector 영속 DB, 사건별 등록·검색, 공개 법령·판례 검색, 인용 검증, 화면·종합 시연(PR 1~4) |
| 14 | 개발 결과 | Rag-DB 구현 결과 A : 11 + 12번 개발 · 기준 계획서 [12번 새 A안 Rag-DB 개발계획서 v2](docs/RAG_DB_DEVELOPMENT_PLAN_A.md) | — | 2026-12-18 | **PR별 검수 반영 사항**<br>**1. 사건 DB** — OpenShell에서 PostgreSQL 연결과 영속성을 먼저 확인합니다. 계정 ID와 사건 UUID로 접근을 제한하고, 자료 버전·문단 위치를 보존합니다. 사건 내부 정확 검색을 Top-3 검증 기준으로 삼습니다.<br>**2. 공개 법령·판례** — 실시간 검색과 RAG용 공개 자료의 수집·배포를 각각 정의했습니다. 0건·본문 미제공·제공처 장애를 구분하고, 법령의 인용 버전과 시행일을 기록합니다.<br>**3. 상담 안내·인용** — citations가 FastAPI에서 Spring을 거쳐 브라우저까지 전달되는 계약을 추가했습니다. 응답 게시 직전에 자료가 수정·삭제됐는지 다시 확인합니다.<br>**4. 화면·종합 시연** — 합성 사건 등록부터 공식 원문 열기와 인용 구절 확인까지 검증합니다. 사건 격리, 자료 변경, 기존 A안 회귀도 합격 기준에 포함했습니다. |
| 15 | 진행 현황 | 상업용 버전 개발 중 | — | 2026-12-21 ~ | — |

<!-- docs:end -->

<img width="1672" height="941" alt="legal-intake-system-concept" src="https://github.com/user-attachments/assets/3e350db7-088e-4c09-8f66-a504c6b38880" />

<table>
  <tr>
    <td><img width="360" height="360" alt="judge-penguin-samo" src="https://github.com/user-attachments/assets/a13f402e-8dd9-435b-85ad-0c3299c65c86" /></td>
    <td><img width="360" height="360" alt="의사봉을 내리치는 둥근 판사 펭귄" src="./assets/judge-penguin-round.webp" /></td>
  </tr>
</table>


<!-- PROJECT_EVOLUTION:START -->
## 적용 개발 원칙과 프로젝트 발전 순서

**기존 10가지 AI Technical PM 운영 원칙으로 개발한 1·2·3 프로젝트를 기반으로, 진화한 designed + grilled + feedbacked Loop + Graph 방법론을 적용해 Legal AI 2차 상업화 개발을 진행할 계획입니다.** 아래 표에는 기존 개발 결과물과 후속 보안 리팩터링 실습, 새로운 방법론과 2차 개발안을 함께 정리했습니다.

| 순서 | 원칙·저장소 | 핵심 개발 내용과 발전 방향 |
|---|---|---|
| **0. 적용 개발 원칙** | [**AI Technical PM Operating Principles**](https://github.com/ai-agent-orchestrator/ai-technical-pm-checklist#ai-technical-pm-operating-principles) | 기술 PM·시장 중심 포지셔닝, AI 시대 개발 방식, 초반 유연·후반 확정, 개발·운영·검증의 균형을 적용합니다. 전체·중간·세부 구조를 이해하고, 이벤트를 코드에 연결하며, 모듈별 완료 검증·오류 시 중단·최종 산출물 구축까지 이어지는 **10가지 운영 원칙**입니다. |
| **1차 개발 묶음 · 1~3** | **기존 10가지 운영 원칙 적용** | 아래 세 공개 프로젝트는 0번 운영 원칙을 적용해 개발한 결과물입니다. 서비스 기반 구축 → Python 기능 확장·검증 → 재사용 RAG·리서치 모듈로 이어집니다. |
| **1. 법률 AI 서비스 기반** | [**legal-ai-intake-system**](https://github.com/ai-agent-orchestrator/legal-ai-intake-system/blob/main/README.ko.md) | **Spring Boot 기반 법률 접수·상담 준비 프로토타입.** 선택형 접수·사건 분류·준비 자료·공개 정보 검색, 변호사 배정·상태·내부 메모를 연결했습니다. 인증·역할/문의 접근 권한, 입력·세션·출력 보안, 개인정보 마스킹·비용 통제, 운영·마케팅 집계와 위험 이력·Incident·지표 관측을 함께 정리했습니다. [최종 보고서 PDF](https://github.com/ai-agent-orchestrator/legal-ai-intake-system/blob/main/docs/presentation-pdfs/LEGAL_AI_INTAKE_TEAM_PROJECT_REPORT_FINAL_2026-10-26.pdf). |
| **2. Python 기능 확장·검증** | [**legal-intake-fastapi-lab**](https://github.com/ai-agent-orchestrator/legal-intake-fastapi-lab/blob/main/README.ko.md) | **FastAPI 단독에서 접수·비동기 안내·법률 마케팅을 검증.** 보안 action 9개(문맥·세션 위험·입력 정책·마스킹·실행 용량·예산·출력 정책·마케팅 검토·위험 기록), 용량 확보→예산 예약→호출→정산→반환을 연결했습니다. 게시글·후기·M01 요약·M02 답변 초안까지 **11개 API**로 제한하며, 검사한 초안만 제공하고 자동 외부 게시하지 않습니다. 검색·RAG는 3번 저장소로 분리합니다. |
| **3. 재사용 RAG·리서치 설계** | [**langchain-rag-research-agent**](https://github.com/ai-agent-orchestrator/langchain-rag-research-agent/blob/main/README.ko.md) | **구 `python-memvid-guardrail`에서 확장한 검색·브리프·리서치 모듈.** memvid는 테스트 환경에서 쓰기가 불안정해 **Chroma 기반 RAG를 개발 기본값**으로 확정했습니다. 키워드+벡터 하이브리드 검색·리랭킹, 보호 구간·토큰 예산·근거 없으면 생성 중단을 설계했습니다. **LangGraph State·엣지**가 분기·재시도·중단·비용을 통제하고, 리서치는 계획→찬성·반대·한계 검색→추출·비교→누락 재검색→작성·검증으로 분업합니다. 도메인 필터와 보안 어댑터를 분리하고, **골든룰 엣지·유사도·놀람도 세 신호**는 공개 구조만 제공합니다. 보정 가중치·게이트와 후속 엔진 개발은 비공개이며, 합성·규칙 기반 시험과 실제 모델 품질 검증은 구분합니다. |
| **4. Legal AI 보안 리팩터링** | [**legal-security-refactor**](https://github.com/ai-agent-orchestrator/legal-security-refactor#readme) | **Legal AI 접수 서비스의 보안 리팩터링 실습.** OpenShell 샌드박스 하나에서 React·Spring·FastAPI를 연결하고, 6계층 가드레일·사건별 데이터 격리·온톨로지 기반 RAG 인용 검증을 모의 모델로 확인합니다. [최종 설계·개발계획서](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/main/docs/FINAL_DEVELOPMENT_PLAN.md). |
| **방법론 진화 · 2차 개발에 적용** | [**designed + grilled + feedbacked Loop + Graph**](https://github.com/ai-agent-orchestrator/ai-agent-orchestrator/blob/main/README.md) | 1~3의 개발 경험을 바탕으로 설계→질문·검증→계획→피드백→전체 구조 재검토→구현을 반복합니다. `/draft → /grillme → /plan → /feedback → /zoomout → /nightcoding` 루프와 모듈·의존 관계·검증 경로를 연결한 Graph로 모듈 검증과 전체 통합·리팩토링을 함께 수행할 계획입니다. [방법론 소개·시각 자료](https://github.com/ai-agent-orchestrator/ai-agent-orchestrator/blob/main/README.md) · [Loop + Graph 가이드](https://github.com/ai-agent-orchestrator/ai-agent-orchestrator/blob/main/docs/loop-graph-dark.pdf). |
| **2차 개발안 · Legal AI 상업화** | **Spring + FastAPI 통합 → 비공개 · 상업화 (private + commercial)** | **Spring + FastAPI 통합·비공개 상용화 단계는 Legal AI 2차 개발안에 해당하며, 실제 개발은 비공개 · 상업화(private + commercial) 저장소에서 진행합니다.** 위의 진화한 **Loop + Graph 방법론을 적용해 개발할 계획**이며, 1~3에서 검증한 보안·검색 모듈을 재사용해 Spring 인증·인가·업무 경계와 FastAPI AI 처리를 연결합니다(`spring-fastapi-async-refactor` 후속 방향). 도메인 온톨로지·자체 DB·다층 보안을 갖춘 Legal AI로 발전시키는 후속 개발·출시 계획입니다. [Legal AI의 위치와 공통 개발 기반](https://github.com/ai-agent-orchestrator/ai-agent-orchestrator/blob/main/README.md). |

### 방법론의 진화와 Legal AI 2차 개발안

[![경험을 기반으로 Loop + Graph를 갱신하며 다음 개발·상업화에 적용하는 발전 흐름](https://raw.githubusercontent.com/ai-agent-orchestrator/legal-ai-intake-system/6c0be1a36fe94fe52cadfbe8043020173624253a/assets/methodology/loop-graph-evolution.png)](https://raw.githubusercontent.com/ai-agent-orchestrator/legal-ai-intake-system/6c0be1a36fe94fe52cadfbe8043020173624253a/assets/methodology/loop-graph-evolution.png)

[![designed + grilled + feedbacked Loop + Graph를 공통 기반으로 하는 Multi-Agent Core·Legal AI·Medical AI](https://raw.githubusercontent.com/ai-agent-orchestrator/legal-ai-intake-system/6c0be1a36fe94fe52cadfbe8043020173624253a/assets/methodology/three-domains-loop-graph.png)](https://raw.githubusercontent.com/ai-agent-orchestrator/legal-ai-intake-system/6c0be1a36fe94fe52cadfbe8043020173624253a/assets/methodology/three-domains-loop-graph.png)

**이 문서의 2차 개발안은 두 번째 그림의 Legal AI 영역입니다.** 기존 1~3의 결과물을 재사용하고, 진화한 방법론을 적용해 Spring + FastAPI 통합과 별도 비공개 Legal AI 상업화 개발로 이어갈 계획입니다. [방법론 원문](https://github.com/ai-agent-orchestrator/ai-agent-orchestrator/blob/main/README.md)

<!-- PROJECT_EVOLUTION:END -->

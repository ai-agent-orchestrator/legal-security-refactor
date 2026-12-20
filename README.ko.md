**한국어** · [English](README.md)

[공개 A안 구현 코드 보기](https://github.com/ai-agent-orchestrator/legal-security-refactor/tree/eff41165f6edf8a0f33c483b0f4456cae619d966) · FastAPI 접수, PostgreSQL·pgvector 검색, 인용 검증.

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

![고치기 전과 뒤의 오탐·누락 비교](assets/security-accuracy.ko.svg)

### 한눈에 보기

| | |
|---|---|
| **무엇인가** | 1~5인 부티크 로펌을 위한 의뢰인 접수·상담 준비 AI입니다. React · Spring · FastAPI가 NemoClaw/OpenShell 샌드박스 한 개 안에서 돌아갑니다. 변호사가 검토할 **검증된 초안**만 만들고, 스스로 게시하거나 결정하지 않습니다. |
| **작은 사무실이 쓸 수 있는 이유** | 사건별로 의뢰인 정보가 격리되고 샌드박스 밖으로 나가지 못합니다 · 모든 답변은 확인 가능한 인용만 달고 나옵니다 · 모델 비용은 일·사용자별로 상한이 있습니다 · 박스 하나에 열린 포트 하나, AI 경로가 멈추면 정적 안내로 대체합니다. |
| **검증된 것** | A안: FastAPI 원본 시험 216개, RAG·격리·튜닝 시험 27개, Spring 시험 282개가 CI를 통과했습니다. 프로젝트의 합성 세트에서 입력 오탐·공격 누락·출력 오탐이 11/40 · 12/30 · 4/4에서 0/40 · 0/30 · 0/4로 줄었습니다. A+B안: 상용 엔진이 엔진 통합 CI를 통과했습니다. |
| **적합성 검수 방식** | Codex(6.2 sol, extra high)가 1차 검수하고, Claude Opus(보안 검수)와 Claude Sonnet(이 레포의 시험 결과와 문서를 기준으로 다듬고 재확인)이 2차 검수했습니다. 두 검수 모두 1~5인 부티크 로펌에 시범 운영할 만하다는 같은 결론입니다. 공학적 검수이며 아래 검증 관문을 대신하지 않습니다. |
| **아직 검증 전인 것** | 위 결과는 모두 모의 모델 기준입니다. 실제 모델의 답변 품질, 실제 모델 부하, OpenShell 실기동 실측은 대기 중입니다. |

### 보안 실험 · NemoClaw와 6 layer 리팩터

기존 접수 서비스의 보안 6 layer를 평가하고, 경계 통제를 NemoClaw/OpenShell 샌드박스로 옮긴 뒤 다시 측정했습니다. 모든 시험은 CI에서 모의 모델로 했습니다(실제 모델 호출 0회). 아래 검수와 평가는 Claude Opus가 수행한 보안 검수를 요약한 것이며, 상세는 링크된 `docs/`에 있습니다.

#### 6 layer 평가

| Layer | 리팩터 전 진단 | 바꾼 것 | 효과 |
|---|---|---|---|
| 1. 권한·데이터 경계 | FastAPI에 인증이 없고 8000이 호스트로 열려 Spring 로그인을 우회할 수 있었음 · 순번 사건 ID로 남의 사건 조회 · 고정 admin 계정 | FastAPI는 박스 안 loopback에서만 접근 · 세션 ID는 Spring이 정함 · 박스 실행에서 고정 admin 제거 | 타 사용자 사건 404 · `admin/admin123` 401 · 우회 경로 차단 |
| 2. 세션 위험 | 정직한 사용자에게 역효과: 첫 사건부터 잠금을 셌고, 클라이언트가 세션 ID를 바꾸면 점수가 초기화됨 | 강한 신호만 셈 · 마지막 사건부터 15분 · 약한 신호는 기록만 | 오탐으로 정상 의뢰인이 잠기지 않음 |
| 3. 입력 방어 | 개인정보 마스킹은 유효, 공격 문장 규칙은 약하고 오탐이 많음 | 강·약 규칙 분리 · 띄어쓰기·숫자 치환·base64로 숨긴 글을 풀어 재검사 · 마스킹 확대 | 오탐 11/40 → 0/40 · 누락 12/30 → 0/30 (자체 회귀 세트) |
| 4. 자원 통제 | Spring(15초)이 FastAPI(30초)보다 먼저 포기 · 박스 상한 없음 | Spring 대기 35초와 대체 안내 표시 · 박스 CPU 2·메모리 2Gi | 버려진 생성 작업 없음 · 대체 안내가 나온 이유가 화면에 보임 |
| 5. 출력 방어 | 인용·개인정보 검사는 유효, 입력 규칙 재사용으로 정상 경고문이 막힘 · 검색 결과 전체를 출처로 표시 | 출력 전용 유출 규칙 · 인용한 것만 출처 · 지어낸 인용은 `BLOCKED_UNVERIFIED_CITATION`으로 차단 | 출력 오탐 4/4 → 0/4 |
| 6. 위험 기록·감사 | 메모리 기록뿐이라 재시작하면 사라짐 | 원문 없는 JSON 한 줄 기록 (A안) · 해시 체인 무결성 (A+B안) | 막힌 이유를 사후에 추적 가능 |
| + NemoClaw / OpenShell 격리 | 서로 못 부르는 박스 2개 · 자동 provider · 자원 상한 없음 | 박스 1개·정책 1개: 송신 전부 차단, 자동 provider 끔, Landlock 필수, 비루트 사용자, 앱 읽기 전용, `/tmp`만 쓰기 | 가장 가치 높은 layer: 인젝션이 성공해도 피해 상한이 정해짐 |

![고치기 전과 뒤의 검수 항목 판정](assets/review-items.ko.svg)

| 검수 지표 | 고치기 전 | 고친 뒤 |
|---|---|---|
| 보안 검수 10개 항목 | 통과 3 · 실패 4 · 미검증 3 | 통과 7 · 실패 0 · 미검증 3 |
| 제출 차단 결함 | 4개 | 0개 |
| 아키텍트 점검 21개 | 통과 2 · 실패 11 · 주의 5 · 미검증 3 | 통과·해소 17 · 뺀 것 4 · 실패 0 |
| 세션 잠금 | 첫 사건부터 30분 | 마지막 사건부터 15분 |

**보안 효과.** 실제 방어의 대부분은 규칙이 아니라 **구조**에서 나옵니다. 8000 포트를 닫고, 송신 전부 차단 샌드박스 하나에, 도구·비밀이 없는 모델, 출력 검사가 있으면 프롬프트가 아무리 교묘해도 피해 상한이 정해집니다. 규칙 튜닝의 효과는 주로 정직한 의뢰인을 벌주지 않게 하고 모든 차단을 추적 가능하게 만든 것입니다.

**이 결과가 보여 주지 않는 것**

- **모의 모델 기준입니다.** 실제 모델의 동작은 측정하지 않았습니다.
- **자체 시험 세트입니다.** 정상 40·공격 30·답변 4건은 튜닝과 함께 만든 세트라서, 0/30은 회귀 결과이지 탐지율이 아닙니다. 독립 레드팀 시험은 대기 중입니다.
- **격리는 CI·Docker 기준입니다.** OpenShell 실기동에서의 송신 차단·Landlock 실측은 스크립트(`openshell/verify.sh`)만 있고 아직 실행하지 않았습니다.

### A안 vs A+B안 상용 엔진

**A안이 보안 구조를 증명했다면, A+B안은 그것을 사무실이 매일 쓸 수 있는 엔진으로 만듭니다: 공유 한도, 예산 통제, 넓어진 마스킹, 변조를 알아챌 수 있는 감사 기록.** 표의 2건·4건은 처리 능력의 상한이 아닙니다. 서버가 여러 개여도 같은 한도를 지키는지 본 값이고, 실제로 감당하는 양은 아래 그래프에 있습니다.

| 평가 항목 | A안 | A+B안 · 상용 엔진 | 로펌에는 어떤 의미인가 |
|---|---|---|---|
| 동시 답변 자리(슬롯) | **2자리** 고정 · 서버 한 개 안에서만 지켜짐 | 서버가 여러 개여도 **하나의 한도**를 함께 지킴(서버 2개 합산 4자리, 12/12건 완료) · 자리 수를 늘려 **16자리**까지 시험 | 문의가 몰리면 자리를 늘려 대응하고, 서버를 늘려도 한도가 새지 않음 |
| 예산 통제 | 호출 전 예약·정산 | 전체·사용자별 일 한도와 한국시간 자정 초기화 검증 | 한 사용자나 폭주하는 반복이 사무실 예산을 다 쓸 수 없음 · 하루 경계가 한국 업무일과 일치 |
| 입력 보안 | 강·약 규칙과 개인정보 마스킹 | 계좌·카드·도로명 마스킹 확대, 약한 신호만 보조 분류 | 정상 진술은 막지 않고 의뢰인 식별 정보는 모델 호출 전에 가림 |
| 모델 연동 | 모의 모델로 안내 경로 검증 | 마스킹 처리와 모의 HTTP 호출 **CI 통과** | 모델 호출 경로는 만들어 시험했고, 실제 모델 시험은 대기 |
| 감사 증적 | 요청 원문을 제외한 JSON 로그 | 해시 체인 무결성 검증, 운영 지표 집계 | 민감한 원문을 저장하지 않고도 변조를 알아챌 수 있는 사후 검토 기록 |

#### A+B 엔진 + 16자리 · 문의가 몰릴 때

**문의가 가장 몰리는 순간(초당 12건)에도 16자리면 360건에 모두 답했고, 의뢰인 95%가 0.81초 안에 답을 받았습니다.** 같은 조건에서 4자리는 55%를 거절했습니다. 이 결과와 현재 기능 범위로 보면 **1~5인 부티크 로펌의 내부 상담 준비 도구로 충분히 검토할 만합니다.**

![초당 12건일 때 자리 수별 답을 받은 문의와 대기 시간](assets/slot-peak.ko.svg)

**슬롯은 AI가 동시에 답을 만드는 자리**입니다. 자리가 다 차면 다음 문의는 기다리고, 대기열까지 차면 거절됩니다.

![문의 몰림 정도별 답을 받은 문의 비율](assets/slot-load.ko.svg)

| 답변 자리 (초당 12건) | 답을 받은 문의 | 초당 처리 | 의뢰인 95%가 답을 받기까지 |
|---|---:|---:|---:|
| A안 · 2자리 | 측정 안 함 | 측정 안 함 | 측정 안 함 |
| A+B · 4자리 | 162/360건 · **55% 거절** | 4.68건 | 2.46초 |
| A+B · 8자리 | 304/360건 · **15.56% 거절** | 9.30건 | 1.62초 |
| A+B · 16자리 | **360/360건** · 거절 0건 | 11.45건 | **0.81초** |

**AI가 느려지면 자리가 더 필요합니다.** 16자리, 초당 12건 기준입니다.

| AI가 한 답에 걸리는 시간 | 답을 받은 문의 | 의뢰인 95%가 답을 받기까지 |
|---|---:|---:|
| 0.8초 | 360/360건 | 0.81초 |
| 1.2초 | 360/360건 | 1.21초 |
| 2.0초 | 258/360건 · **28.33% 거절** | 3.34초 |

그래서 16자리는 운영 후보이고 아직 배포 설정에는 넣지 않았습니다. 실제로 쓸 모델로 가장 몰리는 시간대 요청량을 다시 재서 확정합니다. 시험 조건: A+B 엔진, 서버 프로세스 2개, 모의 AI, 조건마다 15초씩 2회, 총 2,970건.

### 왜 1~5인 부티크 로펌에 맞는 모델인가

표시는 그 행을 가장 중시하는 심사 관점입니다: **[A]** 수석 아키텍트 · **[L]** 현업 변호사 · **[V]** 투자 심사.

| # | 적합 기준 | 작은 사무실에 필요한 것 | 이 설계가 주는 것 (근거) | 결론 |
|---|---|---|---|---|
| 1 | **의뢰인 비밀 보호** [L][A] | 의뢰인 정보가 다른 의뢰인이나 외부로 새지 않아야 함 | 사건별 격리(타 사용자 사건 → 404) · 송신 전부 차단 샌드박스 · 계좌·카드·도로명은 모델 호출 전 마스킹 · 감사 로그에 원문 없음 | 비밀유지 의무를 기준으로 설계했습니다. CI에서 검증, OpenShell 실측은 대기 |
| 2 | **변호사가 검증할 수 있는 답변** [L] | AI 초안은 인용을 빠르게 확인할 수 있어야 쓸모가 있음 | 실제 인용한 출처만 표시 · 근거 없는 인용은 사유 코드와 함께 차단 · 초안만 만들고 스스로 게시하지 않음 | 검토가 재조사가 아니라 출처 확인이 됩니다. 모의 모델에서 검증, 실제 모델의 인용 품질은 대기 |
| 3 | **예측 가능한 비용** [V][L] | 작은 사무실은 예상 밖 청구서를 감당할 수 없음 | 호출 전 예약·후 정산 · 전체·사용자별 일 한도, 한국시간 자정 초기화 · 박스 CPU 2·2Gi 상한 | 지출에 상한이 있습니다. 상담 한 건당 실제 비용은 실제 모델 시험 전까지 미측정 |
| 4 | **알맞은 규모** [A][V] | 변호사 몇 명과 상담 예정자를 감당할 만큼이면 충분하고 과한 클러스터는 불필요 | 16슬롯이 초당 12건을 거절 0건으로 처리(모의, 0.8초) · AI가 2초로 느려지면 초당 6건은 모두 처리, 12건은 28.33% 거절 | 5인 로펌 접수가 필요로 할 양보다 여유가 있습니다(자체 추정). 실제 모델로 재측정 |
| 5 | **작은 운영 면적** [A] | 전담 IT 인력이 없음 | 샌드박스 1개·열린 포트 1개(8080)·함께 멈추는 프로세스 2개 · AI 경로 장애 시 정적 안내 · 모든 시험을 통과해야만 이미지가 만들어짐 | 하나의 단위만 운영·관찰하면 됩니다 |
| 6 | **사후 책임 추적** [L][A] | 의뢰인이 조언에 이의를 제기하면 경위를 재구성해야 함 | 해시 체인 감사(A+B안) · 추적 ID·세션 해시·사유·규칙·결과를 담은 JSON 기록, 원문은 없음 | 민감한 원문을 저장하지 않고도 변조를 알아챌 수 있는 기록입니다. 엔진 통합 CI에서 검증 |
| 7 | **공격을 추측하지 않아도 되는 보안** [A] | 규칙 목록은 늘 공격자보다 늦음 | 포트 차단, 송신 전부 차단, 도구·비밀 없는 모델, 출력 검사가 피해 상한을 정함 | 규칙이 놓쳐도 방어가 유지됩니다 |
| 8 | **심사자가 확인할 수 있는 주장** [V] | 초기 단계의 주장은 검증 가능해야 함 | 앞선 공개 프로젝트 3개의 모듈 재사용 · 위 결과마다 시험 또는 CI 실행이 연결됨 · 한계를 이 README에 명시 | 근거는 범위가 한정되지만 실제이고, 남은 위험은 이름이 있고 측정 가능합니다 |

**총결론.** 1~5인 로펌에게 중요한 질문은 AI가 똑똑한가가 아니라, 의뢰인 정보를 맡겨도 되는가, 비용을 예측할 수 있는가, IT 인력 없이 운영할 수 있는가입니다. 이 설계는 세 질문에 약속이 아니라 구조로 답합니다: 닫힌 샌드박스 안의 사건별 격리, 확인 가능한 인용만 단 답변, 상한이 있는 비용, 하나의 운영 단위. 근거는 모의 모델 기준 CI 결과이므로 "운영에서 검증됨"이 아니라 "시범 운영할 만함"까지 뒷받침합니다. 시장 규모와 변호사 광고 규정은 이 문서의 범위 밖입니다. 다음 이정표는 기능을 더하는 것이 아니라 아래 관문을 통과하는 것입니다.

| 다음 검증 관문 | 무엇을 재나 | 왜 중요한가 |
|---|---|---|
| 실제 모델 부하 재시험 | 실제 모델의 응답 시간과 이용 집중 시간대 요청량에서의 슬롯 | 운영 슬롯 값을 확정 (16은 후보) |
| OpenShell 실기동 실측 | `sh openshell/verify.sh` · 송신 차단과 Landlock | CI 수준의 격리를 실행 증거로 바꿈 |
| 실제 모델 품질 | 변호사가 검토한 답변·인용 품질 | 모의 모델로는 유용성이 증명되지 않음 |
| 독립 레드팀 시험 | 튜닝과 따로 만든 공격 세트 | 회귀 결과를 탐지율로 바꿈 |

[기존 security-audit 평가](docs/SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md) · [리팩터 검수 상세](docs/SECURITY_REVIEW_AND_REFACTOR.md) · [6 layer 튜닝 계획서](docs/SIX_LAYER_TUNING_PLAN.md) · [A안 결과](docs/SIX_LAYER_TUNING_RESULT.md) · [A안 CI](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49729950099)

<!-- docs:start -->
## 구현·검증 가이드

아래 문서 진행표에는 프로젝트 결과를 정리했습니다. 현재 공개 설계와 구현 브랜치에 남은 작업을 확인할 때는 다음 경로부터 보세요.

| 영역 | 문서와 브랜치에서 확인할 내용 |
| --- | --- |
| 아키텍처와 제출 범위 | [아키텍처 요약](ARCHITECTURE_SUMMARY.md)과 [최종 개발계획서](docs/FINAL_DEVELOPMENT_PLAN.md)에서 React·Spring·FastAPI의 역할, 단일 샌드박스 실행 기준, 제출 전 확인 항목을 볼 수 있습니다. 모의 모델로 CI와 Docker에서 검증한 변경은 [6 layer 튜닝 결과](docs/SIX_LAYER_TUNING_RESULT.md)에 있습니다. |
| RAG-DB 과제 | [공개 RAG-DB 설계서](docs/RAG_DB_DESIGN.md)는 문서 등록과 검색, 근거를 포함한 상담 안내, 시험과 제출물의 순서를 설명합니다. |
| PostgreSQL·pgvector 실습 | [학습 프로필](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/eff41165f6edf8a0f33c483b0f4456cae619d966/docs/PGVECTOR_RAG.md)은 공개·합성 자료로 실습하는 경로입니다. FastAPI가 PostgreSQL에 문서와 청크를 저장합니다. 문서를 올리고 같은 분류의 합성 접수를 등록한 뒤 안내를 요청해 검색 근거와 인용을 확인합니다. |
| 에이전트형 RAG와 B안 | [구현 브랜치](https://github.com/ai-agent-orchestrator/legal-security-refactor/tree/codex/agentic-rag)에 검색·인용 검증, 세션 상태, 요청 제한, 비용 한도, 감사 기록 관련 코드와 테스트가 있습니다. 실행 구성과 [남은 작업 체크리스트](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/codex/agentic-rag/docs/nightcoder/review/REMAINING_WORK.ko.md)도 여기에서 확인할 수 있습니다. |
| 병합 검수와 참고 소스 | Spring·React의 요청 및 응답 규격, FastAPI 응답 형식, 검색 근거, 비용 정산, 샌드박스 기본 정책을 대조합니다. [참고 소스 목록](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/reference/merge-compatibility/reference-sources/SOURCES.tsv)에 원본 버전과 복제·발췌 구분이 있습니다. 재사용 전에 각 원본의 이용 조건을 확인합니다. |

구현 브랜치를 `main`에 병합하기 전에 변경분을 독립 검수하고 통합된 상태에서 CI를 다시 실행합니다. 합성 자료와 모의 모델로 단일 샌드박스에서 접수 흐름을 확인합니다. OpenShell 실기동, 실제 모델 품질과 부하, 런타임 분리 구성은 별도 검증 항목입니다.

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
| 12 | 설계서 | Rag-DB 설계서 · 새 A안 | v1 | 2026-12-18 | — |
| 13 | 개발 결과 | Rag-DB 구현 결과 A : 11 + 12번 개발 | — | 2026-12-18 | **PR별 검수 반영 사항**<br>**1. 사건 DB** — OpenShell에서 PostgreSQL 연결과 영속성을 먼저 확인합니다. 계정 ID와 사건 UUID로 접근을 제한하고, 자료 버전·문단 위치를 보존합니다. 사건 내부 정확 검색을 Top-3 검증 기준으로 삼습니다.<br>**2. 공개 법령·판례** — 실시간 검색과 RAG용 공개 자료의 수집·배포를 각각 정의했습니다. 0건·본문 미제공·제공처 장애를 구분하고, 법령의 인용 버전과 시행일을 기록합니다.<br>**3. 상담 안내·인용** — citations가 FastAPI에서 Spring을 거쳐 브라우저까지 전달되는 계약을 추가했습니다. 응답 게시 직전에 자료가 수정·삭제됐는지 다시 확인합니다.<br>**4. 화면·종합 시연** — 합성 사건 등록부터 공식 원문 열기와 인용 구절 확인까지 검증합니다. 사건 격리, 자료 변경, 기존 A안 회귀도 합격 기준에 포함했습니다. |
| 14 | 진행 현황 | 상업용 버전 개발 중 | — | 2026-12-21 ~ | — |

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

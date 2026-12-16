# Legal Intake 제출판 최종 설계·개발계획서

## 1. 제출 목표와 현재 기준선

로펌의 초동 상담 준비를 시연한다. React에서 합성 문의 하나를 접수하면 Spring이 사용자 권한과 사건 범위를 확인하고, FastAPI가 관련 준비자료를 검색해 출처가 표시된 답변을 반환한다. 기존 화면, API 경로, 모델 호출 및 예산 통제를 재사용한다. 과제 요건과 보안 실습에 필요한 작업만 추가한다.

| 과제 요건 | 현재 구현과 증거 | 제출판 합격 기준 |
| --- | --- | --- |
| 기업 수요 중심 RAG 챗봇 | 기존 FastAPI 안내 경로에 사건 유형별 검색, 검색이 비었을 때 용어 확장 1회, 출처 ID 검증이 들어 있다. 합성 가이드 10개를 사용한다. | React에서 합성 임대차 보증금 문의를 접수하고, 상담 준비 질문과 `G02` 등 실제 검색한 가이드 ID가 나온다. 근거가 없으면 법률적 결론을 보류한다. |
| 온톨로지 기반 지식 베이스와 LLM 서빙 레이어 | 사건 유형 메타데이터와 어댑터가 이미 있다. 현재 기본 시연에는 모의 LLM이 연결되어 있다. | 유형·준비항목·문서의 관계가 검색 선택에 실제로 쓰인다. 과제에서 허용한 실제 모델이 한 건의 합성 요청에 응답하고 모델 ID와 사용량으로 확인된다. |
| React·Spring 연동 E2E AI 서비스 | React·Spring과 FastAPI 이미지를 각각 빌드했다. 두 서비스 사이의 호출 경로는 후속 작업이다. | 로그인한 사용자가 기존 React 화면에서 보낸 한 요청을 Spring과 FastAPI의 동일 요청 식별자로 추적하고 화면의 결과까지 확인한다. |

구현 기준은 `codex/agentic-rag`의 `430dee462ff8e85bf3735c56f5338d83039e5ceb`이다. 검증 브랜치는 이 커밋에 CI 파일만 더했다. Compose 설정 검사, React 빌드, Spring Gradle 빌드, FastAPI 방어·RAG 테스트 5개가 통과했다. OpenShell 실기동과 차단 증거, 실제 모델 호출, 브라우저 E2E는 검증 대기다. [구현 커밋](https://github.com/ai-agent-orchestrator/homework-legal-security/commit/430dee462ff8e85bf3735c56f5338d83039e5ceb) · [GitHub Actions 결과](https://github.com/ai-agent-orchestrator/homework-legal-security/actions/runs/49697085156) · [현재 흐름도](https://github.com/ai-agent-orchestrator/homework-legal-security/blob/codex/agentic-rag/FLOWCHART.md)

## 2. 최종 실행 설계

```text
[React existing intake UI]
             |
             v
[Spring authentication / case access / service request mapping]
             |
             v
+-- OpenShell AI sandbox -----------------------------------------------------+
| FastAPI: request context, input policy, PII masking, reference check       |
| Case type and document relations -> local search -> one retry if needed    |
| Admission and budget -> one LLM call -> cost settlement                    |
| Output policy -> masking -> citation check -> risk event if blocked        |
+----------------------------------------------------------------------------+
             |
             v
[Spring existing response contract -> React result]
```

**서비스 연결**은 기존 Spring 안내 기능에 서버 간 호출을 한 곳 연결한다. Spring에서 인증과 사건 소유권을 확인한 뒤 필요한 최소 필드만 전달한다. Spring 사건 ID와 FastAPI 접수 ID는 각 서비스의 계약에 따라 대응시킨다. 기존 저장 건을 확인하고 재시도할 때 중복 접수나 모델 중복 호출이 생기지 않는지 검수한다. 연결 실패는 기존 오류·안내 표시 영역에서 처리한다.

**지식 베이스**는 기존 합성 가이드와 사건 유형 메타데이터를 쓴다. 제출에 필요한 명시적 관계는 예컨대 `민사 → 임대차 보증금 → 계약서·종료 통지 → G02` 한 경로로 시작한다. 자료 관계와 문서 ID는 고정된 로컬 파일로 관리하고 실제 검색 후보를 결정하는 데 사용한다. 문서 ID, 제목, 판본을 유지한다. 현재 유형 필터에서 이 관계를 한 단계 확장하면 새 서버나 저장 엔진이 필요 없다. [FastAPI 합성 가이드 목록](https://github.com/ai-agent-orchestrator/legal-intake-fastapi-lab/blob/c351a6511a6a020919702ec5995c1f65c18386bf/fixtures/rag/guides.json) · [기존 규칙 기반 온톨로지 분류기](https://github.com/ai-agent-orchestrator/langchain-rag-research-agent/blob/main/src/rag_research_agent/ontology/rule_labeler.py)

**생성 경로**는 기존 FastAPI 호출 어댑터와 예산 통제를 유지한다. 검색 문서는 최대 2개, 로컬 재검색은 최대 1회, 모델 호출은 정상 요청당 최대 1회다. 근거 없는 요청에는 현재 코드처럼 접수 사실에 근거한 일반 준비 안내만 허용하고 출처와 법률 결론을 만들어 내지 않는다. 문서 본문은 참고 데이터로 전달하고, 응답에는 검색한 문서 ID만 사용할 수 있게 확인한다. 제공자 응답이 이 검사를 통과하지 못하면 기존 차단·안내 응답을 사용한다. [구현된 검색·검증 코드](https://github.com/ai-agent-orchestrator/homework-legal-security/blob/codex/agentic-rag/integrations/legal_rag.py) · [기존 모델 클라이언트](https://github.com/ai-agent-orchestrator/legal-intake-fastapi-lab/blob/c351a6511a6a020919702ec5995c1f65c18386bf/app/clients/llm_client.py)

## 3. 코드 재사용 결정

| 소스 | 적용 결정과 이유 |
| --- | --- |
| Legal AI Intake System | React·Vite와 Spring Boot를 빌드해 같은 출처에서 제공한다. 로그인·권한·화면·API 계약을 그대로 사용하면 새 UI나 인증 체계가 필요 없다. [기존 Spring·React 소스](https://github.com/ai-agent-orchestrator/legal-ai-intake-system/tree/6c0be1a36fe94fe52cadfbe8043020173624253a) |
| Legal Intake FastAPI Lab | 접수·안내 서비스, 입력·출력 정책, PII 마스킹, 세션 위험, 실행 용량, 토큰·비용 정산, 모의·실제 모델 어댑터를 유지한다. 제출 저장소의 작은 패치를 Docker 빌드 시 고정된 원본에 적용한다. [FastAPI 원본](https://github.com/ai-agent-orchestrator/legal-intake-fastapi-lab/tree/c351a6511a6a020919702ec5995c1f65c18386bf) · [적용 패치](https://github.com/ai-agent-orchestrator/homework-legal-security/blob/codex/agentic-rag/integrations/legal_rag.patch) |
| LangChain RAG Research Agent | 사건 유형 분류, 로컬 검색, 근거 판정의 검증 기준을 참고한다. 현재 10개 문서에 필요한 관계와 랭킹만 사용하고 Chroma·새 임베딩 모델·별도 DB 서버 도입은 범위에서 제외한다. [기존 RAG 구성](https://github.com/ai-agent-orchestrator/langchain-rag-research-agent) |
| AI Agents for Cybersecurity | Agentic RAG의 검색 분기, ReAct 예제의 도구 선택 개념, Docstore 예제의 문서 문맥 전달, Part 4의 분할·출처 추적 원칙을 적용했다. 원본 Docstore 코드는 Chroma 기반이므로 문서 보관은 현재 읽기 전용 인메모리 가이드를 사용한다. 원본의 SSRF는 검색 주제다. 참조 차단과 답변 검증은 FastAPI 정책 경로에 구현했다. 실대상 스캐너와 Wikipedia 연동은 제출 범위에서 제외한다. [Agentic RAG 예제](https://github.com/ai-agent-orchestrator/AI-agents-for-cybersecurity/tree/main/part5_agents_and_tools/agentic_rag) · [Docstore 예제](https://github.com/ai-agent-orchestrator/AI-agents-for-cybersecurity/blob/main/part5_agents_and_tools/agent_deep_dive/agent_docstore.py) · [Part 4](https://github.com/ai-agent-orchestrator/AI-agents-for-cybersecurity/tree/main/part4_rag_examples) |
| NemoClaw 참고 아키텍처 | 기존 앱 이미지를 직접 OpenShell에 올린다. 참고 프로젝트의 워커 정책과 격리 검증 방식에서 읽기 전용 코드, 비루트 실행, 기본 송신 차단, 양성 대조군을 적용한다. [참고 워커 운영 절차](https://github.com/ai-agent-orchestrator/langsmith-multi-agent-nemoclaw/blob/main/nemoclaw/README.md) |

## 4. 보안 실습과 런타임 경계

- **권한과 데이터 경계.** Spring은 사용자와 사건 권한을 확인한다. AI 요청에는 처리에 필요한 값만 전달한다.
- **문맥과 세션 위험.** FastAPI는 요청·저장 사실·응답을 같은 문맥에 묶고 세션의 누적 위험을 검사한다. 세션 식별자는 위험 이벤트를 묶는 값으로 사용한다.
- **입력 방어.** 프롬프트 인젝션 정책, 지원되는 개인정보 유형 마스킹, 비인가 참조 차단을 생성보다 앞에 둔다. 애플리케이션은 사용자 참조 URL을 가져오지 않는다. 공개 모델 호출에는 PII 처리된 합성 데이터와 검수된 발췌문만 넘긴다.
- **자원 통제.** 기존 동시 실행 수·대기·시간 제한 및 비용 예약·정산을 사용한다. 요청 차단 시 생성 호출 수가 0이고, 정상 시 1회인지 확인한다. 결제 계정 사용량과 애플리케이션 추정 비용을 각각 기록한다.
- **출력 방어.** 모델 출력의 정책 위반, 개인정보 재노출, 검색 집합 밖의 문서 ID를 확인한다. 검사를 통과한 결과만 응답에 사용한다.
- **위험 기록과 감사.** 차단 사유와 위험 이벤트를 요청 식별자로 추적한다. 검수 증거에는 식별자·정책 사유·단계·호출 수를 남긴다. 합성 자료로만 시연한다.
- **OpenShell 격리.** Compose는 이미지 빌드만 담당한다. 컨테이너 실행은 OpenShell에서 하고 비루트 UID/GID `10001`, 앱 경로 읽기 전용, `/tmp` 등 지정 경로 쓰기, Landlock `hard_requirement`, 기본 외부 송신 차단을 적용한다. 서비스는 로컬 포워딩으로 확인한다. 실제 모델을 연결할 때는 AI 샌드박스의 제공자 경로만 승인하고, 제공자 추가 후에도 적용된 정책을 다시 검사한다. [제출 정책](https://github.com/ai-agent-orchestrator/homework-legal-security/blob/codex/agentic-rag/openshell/policy.yaml) · [OpenShell 기본·적용 정책](https://docs.nvidia.com/openshell/latest/how-it-works/policies/default-policy) · [OWASP SSRF 예방](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)

## 5. 남은 작업과 승인 기준

| 순서 | 작업과 완료 조건 | 예상 순작업 시간 |
| --- | --- | --- |
| 1 | **격리 검증.** 기존 두 이미지를 같은 로컬 Docker 엔진에 빌드하고 OpenShell에서 기동한다. 샌드박스 건강 응답, 정책, 비루트 UID, 파일 쓰기·외부 통신 차단 증거를 확보한다. | Docker가 준비된 경우 45–90분 |
| 2 | **E2E 연결.** Spring의 기존 안내 서비스에서 FastAPI를 호출하는 지점 하나를 연결한다. 동일 사건의 사용자 권한, 중복 요청, 서비스 실패, 기존 React 표시를 검증한다. 두 샌드박스 유지안의 제한된 내부 경로를 60분 내 실증한다. 그 안에 확인할 수 없으면 Spring·FastAPI를 한 OpenShell 샌드박스의 로컬 연결로 구성하는 안을 검토한다. 공동 샌드박스는 통신이 단순해지는 대신 실행 권한 경계를 공유하므로 적용 전 사용자 결정이 필요하다. | 3–5시간 |
| 3 | **온톨로지 최소 경로.** 합성 민사 문의 1건의 유형·준비항목·가이드 관계를 추가하고, 관계가 검색 선택에 쓰인다는 증거를 남긴다. | 1–2시간 |
| 4 | **실제 모델 1회 확인.** 학원에 호스팅 제공자 인정 여부를 확인한다. 허용되면 기존 FastAPI Responses API 어댑터로 합성 요청 1건을 실행하고 모델 ID·비용 내역을 확인한다. 자체 호스팅이 필수라면 별도 소요를 산정해 승인받는다. | 호스팅 인정 및 키·모델 접근이 준비된 경우 1–2시간 |
| 5 | **Claude 검수와 발표 증거.** 빌드·격리·E2E·실제 모델의 근거를 정리하고, 차단 항목과 중대한 결함을 재시험한다. | 1–1.5시간 |

작업 환경과 호스팅 모델 권한이 준비되면 **약 7–12시간**을 예상한다. GPU·자체 모델 서버·OCR·범용 업로드·외부 검색·상용 업무 로직이 추가로 필요하면 사용자 결정 전 보류한다. 필수 항목의 증거가 없으면 제출표에 보류 사유를 남긴다.

## 6. 환경과 개발 분담

- **실행 환경.** Linux를 우선 사용한다. Windows는 WSL2의 배포판과 Docker 연동을 먼저 확인하고, 사용 중인 커널과 게이트웨이에서 Landlock ABI v3 이상이 실제로 동작하는지 샌드박스 기동으로 확인한다. OpenShell CLI·게이트웨이 버전을 맞추고 앱 이미지를 빌드한 Docker 엔진을 게이트웨이도 사용하도록 한다. 현재 Compose의 실행 예시는 OpenShell v0.1.12 기준이다. [OpenShell 설치 요건](https://docs.nvidia.com/openshell/latest/about/installation/) · [Compose 실행 설정](https://github.com/ai-agent-orchestrator/homework-legal-security/blob/codex/agentic-rag/docker-compose.yml)
- **크레딧.** 학원 OpenAI 프로젝트에서 허용 모델·잔여 크레딧·비용 상한을 확인한다. 로컬 Codex에 프로젝트 키로 로그인할 수 있다. 앱 시연이 같은 크레딧을 쓰더라도 모델 제공자용 인증은 개발 도구 인증과 분리한다. 앱에는 샌드박스 제공자 경로를 우선 검증하고 키 값을 빌드·프론트엔드·Git·로그에 넣지 않는다. [Codex 인증](https://learn.chatgpt.com/docs/auth) · [OpenAI 프로젝트 관리](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform) · [NemoClaw OpenAI 제공자](https://docs.nvidia.com/nemoclaw/v0/user-guide/openclaw/inference/hosted-inference/use-openai)
- **NightCoder v2.** 사용자가 알려준 로컬 폴더는 `nightcoder-v2-main`이다. 로컬 런타임은 Windows 오류 1920으로 확인하지 못했다. 확인한 v2 저장소 코어는 구독 로그인 코더를 사용하며 API 키 환경을 차단한다. 학원 크레딧은 로컬 Codex와 앱 제공자 경로에서 사용하고, NightCoder는 기존 구독 레인에서 범위가 정해진 작업을 맡긴다. 과금 전환 기능 변경은 제출 작업에서 보류한다.
- **Git 분담.** Codex는 OpenShell 래퍼·Spring 호출 연결·빌드를 맡는다. NightCoder는 별도 worktree에서 승인받은 합성 온톨로지 데이터와 회귀시험만 작성한다. 작업당 이슈·담당자·브랜치를 하나씩 두고 기준 SHA, 허용 파일, 금지 파일, 시험 명령, 종료 조건을 명세한다. 같은 파일을 바꿔야 하면 앞 작업을 인수한 뒤 시작한다. Claude는 변경 구현과 분리해 같은 SHA를 검수하고 병합은 사용자가 결정한다.

기존 첨부 검수 계획서의 원문은 Windows 로컬 실행 오류로 확인하지 못했다. 현재 문서는 대화로 전달된 보안 요구와 확인 가능한 저장소·빌드 증거를 기준으로 작성했다.

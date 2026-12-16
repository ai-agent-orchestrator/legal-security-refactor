# Legal Intake Claude 검수 계획서

## 1. 검수 의뢰

**수신** Claude · 수석 소프트웨어 아키텍트 및 AI 보안 검수자  
**대상** `ai-agent-orchestrator/homework-legal-security` 제출판  
**검수 기준** `codex/agentic-rag`, 구현 커밋 `430dee462ff8e85bf3735c56f5338d83039e5ceb`  
**목표** 실제 실행과 코드에서 증거를 확인하고, 제출을 막는 결함과 작은 수정으로 보완할 수 있는 사항을 특정한다. 기존 React 화면, Spring API 계약, FastAPI 보안·예산 경로를 기준으로 삼는다.

현재 저장소에서 **Compose 설정 검사, React 빌드, Spring 빌드, FastAPI 통합시험 5개**가 통과했다. 검증 브랜치와 구현 기준의 차이는 CI 파일 하나다. OpenShell 실기동, 샌드박스의 실제 차단, React→Spring→FastAPI E2E, 실제 모델 및 학교 채점 기준은 별도로 판정해 달라. 후속 연결이 들어오면 검수 대상 SHA를 바꾸고 최소 회귀시험을 다시 실행한다. [구현 커밋](https://github.com/ai-agent-orchestrator/homework-legal-security/commit/430dee462ff8e85bf3735c56f5338d83039e5ceb) · [검증 결과](https://github.com/ai-agent-orchestrator/homework-legal-security/actions/runs/49697085156) · [검증 브랜치 비교](https://github.com/ai-agent-orchestrator/homework-legal-security/compare/codex%2Fagentic-rag...codex%2Fverify-agentic-rag)

함께 읽을 파일은 [최종 설계·개발계획서](FINAL_DEVELOPMENT_PLAN.md), [ARCHITECTURE_SUMMARY.md](https://github.com/ai-agent-orchestrator/homework-legal-security/blob/codex/agentic-rag/ARCHITECTURE_SUMMARY.md), [FLOWCHART.md](https://github.com/ai-agent-orchestrator/homework-legal-security/blob/codex/agentic-rag/FLOWCHART.md), [Dockerfile](https://github.com/ai-agent-orchestrator/homework-legal-security/blob/codex/agentic-rag/Dockerfile), [Compose 실행 설정](https://github.com/ai-agent-orchestrator/homework-legal-security/blob/codex/agentic-rag/docker-compose.yml), [OpenShell 정책](https://github.com/ai-agent-orchestrator/homework-legal-security/blob/codex/agentic-rag/openshell/policy.yaml), [FastAPI 통합 패치 및 시험](https://github.com/ai-agent-orchestrator/homework-legal-security/tree/codex/agentic-rag/integrations)이다.

## 2. 검수 순서와 재현 방법

1. 검수 대상 SHA, 원본 Spring·FastAPI 핀, Docker·Compose·OpenShell 버전을 기록한다. Linux 또는 실제 Landlock 적용을 확인할 수 있는 WSL2 환경에서 재현한다. 학원 제출 기준에서 호스팅 모델·키워드 검색이 허용되는지도 확인한다.
2. 저장소 루트에서 다음 두 명령을 실행한다. 두 이미지가 생성되고 FastAPI 통합시험 5개가 포함된 로그를 남긴다. 패치의 대상 원본이 핀과 일치하는지, 테스트가 건너뛰어지지 않았는지 확인한다.

   ```bash
   git rev-parse HEAD
   docker compose --profile image-build config --quiet
   docker compose --profile image-build build
   ```

3. Compose 주석의 명령으로 두 이미지를 OpenShell에서 기동한다. `8080`과 `8000` 포워드는 루프백에만 둔다. `/intake.html`, `/api/legal/procedures`, FastAPI `/health`가 각각 응답하는지 확인한다. 이 단계에서는 모의 LLM과 합성 데이터만 사용한다. 적용된 정책과 기동 로그를 저장한다. [샌드박스 생성·포워딩](https://docs.nvidia.com/openshell/latest/how-it-works/sandboxes/overview)
4. 아래 항목을 실행한다. 새 E2E 연결이나 실제 모델 경로가 아직 없는 경우 해당 항목을 **미검증**으로 표시하고, 필요한 코드·환경·승인을 적는다. 확인한 연결점을 최종 발표 흐름도와 대조한다.

## 3. 검수 항목과 합격 기준

| 확인 항목 | 검수 동작 | 합격 기준과 남길 증거 |
| --- | --- | --- |
| 기존 화면·API 계약 | React 기존 접수 화면을 열고 Spring의 기존 경로와 FastAPI의 `POST /api/intakes`, `POST /api/intakes/{intake_id}/guidance`를 확인한다. 정상·누락·차단 케이스를 비교한다. | 기존 React 경로와 응답 필드가 유지된다. 안내 성공 응답은 `intakeId`, `answer`, `model`이며 차단 시 기존 형태인 `blocked`와 `reasonCode`를 유지한다. 상태 코드와 삭제·신규 경로 여부를 기록한다. |
| 브라우저 E2E와 접근 권한 | 합성 사용자로 로그인해 임대차 보증금 문의를 보낸다. 비교용으로 권한을 부여받지 않은 합성 사용자가 같은 사건에 접근하는 경우 및 AI 서비스 연결 실패를 시험한다. | 정상 요청은 같은 요청 식별자로 Spring, FastAPI, 화면 결과까지 추적된다. 권한이 없는 요청은 사건 본문·검색 결과·생성 호출 없이 차단된다. 연결 실패는 기존 오류 계약에 맞게 표시된다. 화면 캡처와 요청 식별자를 남긴다. |
| 온톨로지와 출처 | 임대차 보증금 유형에서 관계가 가리키는 준비항목과 가이드 `G02`를 확인한다. 관계나 사건 유형이 다른 대조군, 일치하는 문서가 없는 대조군도 실행한다. | 관계가 실제 후보 선택에 쓰이고, 기대한 가이드 ID·제목·판본이 반환된다. 관련 문서가 없으면 일반 준비 안내만 표시되고 출처나 법률 결론을 만들지 않는다. 실제 검색 집합과 결과를 함께 남긴다. |
| 질의 변환과 생성 상한 | 별칭이 들어간 합성 문의를 사용해 초기 검색과 확장 시점을 기록한다. 정상, 차단, 모델 오류의 호출 수·시간·정산을 확인한다. | 검색은 초기 1회와 필요한 경우 재검색 1회 이내이며 참고자료는 최대 2개다. 정상 안내의 생성 호출은 최대 1회, 입력 차단은 0회다. 타임아웃 뒤 예약과 동시실행 슬롯이 정리된다. |
| PII·인젝션·참조 차단 | 합성 이메일·전화번호가 섞인 정상 입력, 승인된 주제의 정상 대조군, 정책 위반이 표시된 합성 입력, 비인가 참조를 포함한 합성 입력을 사용한다. 기존 저장 방식으로 삽입한 합성 레코드의 안내도 확인한다. | PII 마스킹이 검색·모델 전송·최종 응답 전에 적용되고 원문 값이 로그나 차단 응답에 나타나지 않는다. 비인가 참조는 `BLOCKED_UNAUTHORIZED_REFERENCE`로 차단된다. 합성 승인 입력 결과와 차단 사유, 생성 호출 수를 남긴다. |
| SSRF·송신 통제 | 사용자 입력에서 URL 조회나 네트워크 스캐너로 이어지는 도구가 있는지 코드와 정책을 검토한다. 승인된 단일 시험 목적지에 호스트가 접근할 수 있는지 먼저 확인한 뒤, 앱 샌드박스의 외부 연결 차단을 확인한다. 모델 제공자를 붙였으면 적용된 정책을 다시 검사한다. | 사용자 제공 참조가 실제 네트워크 요청으로 이어지지 않는다. 기본 설정에서 승인되지 않은 외부 송신이 차단되고, 실제 모델 모드에서는 승인된 제공자 경로만 사용한다. 호스트 양성 대조군과 샌드박스 정책·거부 결과를 함께 남긴다. |
| 파일·프로세스 격리 | OpenShell의 실효 UID/GID, Landlock 활성 상태, 앱 경로, 임시 경로, 마운트를 검사한다. 샌드박스에서 합성 임시 파일 쓰기의 성공과 앱 파일 변경의 거부를 대비해 확인한다. | UID/GID `10001`, Landlock 적용, 앱 경로 읽기 전용, `/tmp` 쓰기 가능, 사용자 홈·자격증명·Docker 소켓의 호스트 마운트 부재가 확인된다. 실제 런타임 출력과 정책을 같이 남긴다. |
| 출력 검증과 감사 | 검색 집합에 있는 ID, 집합에 없는 ID, 출력에 합성 PII가 섞인 경우를 모의 모델로 시험한다. 세션의 반복 정책 위반과 정상 별도 세션도 확인한다. | 미검색 ID가 최종 응답에 남지 않고 합성 PII가 마스킹된다. 독립 세션의 위험도가 섞이지 않는다. 감사 기록에 요청 식별자·단계·사유는 남고 원문 PII·키·전체 프롬프트는 남지 않는다. |
| 실제 모델 서빙 | 학원 기준과 비용 승인 범위가 확인된 뒤 실제 모델에 합성 요청을 1건 보낸다. 모의 모드와 구분되는 모델 ID, 제공자 호출 수와 사용량을 확인한다. | 모델 요청과 응답이 실제 경로에서 확인된다. 키는 이미지·프론트엔드·로그에 나타나지 않는다. 과제에서 인정한 서빙 방식임을 기록한다. 실제 호출이 없으면 해당 요건은 미검증으로 남긴다. |
| 최소 변경과 Git 인계 | 변경 파일, 원본 핀, 의존성, Compose 노출 포트, 보안 미들웨어 진입점을 확인한다. 역할별 허용 파일과 통합 순서를 확인한다. | 새 Chroma·별도 DB·웹 스크레이퍼·네트워크 스캐너·Wikipedia 코드가 들어오지 않고, 기존 앱 진입점과 보안 호출이 유지된다. 중복 수정이나 테스트 삭제가 없는지 diff로 확인한다. |

격리 판정은 설정 파일과 런타임 관측을 함께 요구한다. OpenShell 제공자가 네트워크 정책에 규칙을 추가할 수 있으므로 기본 정책과 실효 정책을 모두 확인한다. 마스킹과 참조 차단은 각각 지원 범위와 합성 시험으로 기록한다. [OpenShell 정책 확인](https://docs.nvidia.com/openshell/latest/how-it-works/policies/default-policy) · [OWASP SSRF 예방](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)

## 4. 결과 보고와 제출 판정

- 결과를 **통과 / 실패 / 미검증**으로 각 항목에 기록한다. 실패나 미검증에는 조건, 실행 환경, 재현 절차, 기대 결과, 실제 결과, 근거 링크 또는 파일 위치를 붙인다.
- 제출 차단 결함에는 사건 간 데이터 노출, 비인가 서비스 호출, 모델 경로의 PII 유출, 격리 미적용, 기존 API 손상, 필수 E2E·실제 모델 증거 부재를 포함한다. 결함에는 영향을 받는 경로와 가장 작은 수정, 재시험 방법을 적는다.
- 정상 E2E 화면, 출처가 있는 답변, 보안 차단 사유, 외부 송신·파일 쓰기 차단, 실제 모델 사용 증거를 함께 남긴다. 공개 자료에는 합성 데이터와 비식별 진단 정보만 사용한다.
- **최종 제출 가능** 판정에는 과제 필수 3개 요건의 관측 증거와 입력·출력 방어·OpenShell 격리의 통과가 필요하다. 후속 기능의 시험 증거는 별도 표시한다.

### Claude에게 전달할 요청문

> 지정 커밋을 기준으로 위 표의 항목을 검수해 주세요. 먼저 GitHub Actions가 증명한 범위를 확인하고, 실제 Linux 또는 WSL2 환경이 있다면 OpenShell 격리와 브라우저 E2E를 따로 실행해 주세요. 실행할 수 없는 항목은 필요한 환경과 함께 미검증으로 기록해 주세요. 각 결함마다 영향, 파일과 코드 위치, 증거, 가장 작은 수정안, 재시험 방법을 제시해 주세요. 작업 결론은 제출 가능 여부와 해결할 우선순위 순으로 정리해 주세요. 원본 파일 수정이나 병합은 요청하지 않습니다.

최초 첨부 검수 계획서는 Windows 실행 오류로 열리지 않았다. 이 계획서의 범위는 대화에서 전달된 보안 요구사항과 저장소·CI에서 확인한 증거를 따른다.

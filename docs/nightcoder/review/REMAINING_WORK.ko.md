# Legal Intake 남은 작업 명세

기준일 2026-12-17 · 작업 브랜치 `night/legal-1217` · 확인 기준 커밋 `5478375b1fb36d6a652a26d69f6a33dcc4058a5f`

## 구현 상태

- [개발계획서](../../codex/LEGAL_CODEX_PLAN.md)의 L-00~L-13은 작업 브랜치에 반영됐다. 기능 변경의 마지막 커밋은 L-13 `9881ed1`이며 [해당 CI](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49752809857)와 [야간 보고서 반영 후 CI](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49753368021)가 모두 성공했다.
- [야간 보고서](NIGHT_REPORT_2026-12-16.ko.md)에 단위별 커밋과 CI 기록이 있다. FastAPI 216건, 통합 58건, OpenShell 정책·스크립트 검사 13건이 기록돼 있다. Spring은 마지막 CI에서 빌드에 성공했고 최신 테스트 건수는 보고서에 집계되지 않았다.
- `main`은 `7e7e313`이다. 확인 시점에 작업 브랜치와 비교하면 작업 브랜치에만 32개, `main`에만 12개 커밋이 있어 fast-forward가 불가능했다. 아래 통합 절차에서 양쪽 변경을 보존해야 한다. [브랜치 비교](https://github.com/ai-agent-orchestrator/legal-security-refactor/compare/main...night%2Flegal-1217)

## 병합 전

| ID | 작업 | 완료 조건 |
| --- | --- | --- |
| R-01 | **L-09~L-13 독립 검수.** 작성자와 다른 검수자가 모델 경로, 회색 분류기, OpenShell 분리안·검증 스크립트, 이미지·Actions 고정을 실제 diff와 대조한다. | `--real-model`로 실행했을 때만 실제 모델 경로가 열리고 기본값은 가짜 모델과 1박스다. 분류기는 기본 꺼짐이며 기존 강한 차단 동작을 보존한다. L-12의 `policy get` 대체 방식이 확인할 수 있는 범위와 L-13의 이미지 고정 범위를 기록한다. 발견 사항은 [검수 대기열](REVIEW_QUEUE.ko.md)에 남기고, 수정한 최종 커밋의 CI까지 확인한다. |
| R-02 | **OpenShell 1박스 실측.** Docker와 OpenShell이 있는 검증 PC에서 `sh openshell/verify.sh`를 실행한다. 합성 데이터와 가짜 모델을 사용한다. | 8080으로 가입·로그인·안내 흐름이 통과하고 8000은 외부에 노출되지 않는다. `/opt/legal` 쓰기는 차단되고 `/tmp` 쓰기는 허용된다. 외부 연결 차단, 감사 해시 체인 검증, 종료 후 포워딩과 박스 정리를 확인한다. 버전, 대상 SHA, 검사별 PASS/FAIL을 기록한다. |
| R-03 | **`main` 통합.** R-01과 R-02 결과를 검토하고 양쪽 브랜치 변경을 보존하는 통합안을 승인받는다. | `main`의 고유 변경을 유지한 통합 후보에서 패치 재생성 검사와 전체 CI가 성공한다. 검수 및 대표 승인 뒤에만 병합한다. 병합 후 기본 브랜치에서 Dependabot 설정 인식을 확인한다. 외부 `COPY --from` 이미지 갱신은 수동 점검 항목으로 남긴다. |

## 운영 기능을 켜기 전

| ID | 작업 | 완료 조건 |
| --- | --- | --- |
| R-04 | **실제 모델 1회 확인.** 별도 비용 승인 후 격리된 환경에서 `start-app --real-model`과 합성 입력만 사용한다. | `https://inference.local/v1` 경로, B안 제한값, 응답과 사용량을 확인한다. 키와 가격은 실행 환경에만 제공한다. 키·가격 누락 차단은 기존 자동 시험 결과로 확인한다. 검증 뒤에는 승인된 설정과 결과만 기록한다. |
| R-05 | **OpenShell 2박스 통신 검증.** 운영 전환이 필요하면 실측 환경에서 web→AI 8000과 선택한 경우의 AI→Redis 허용 방식, AI의 `inference.local` 경로를 확인한다. | 필요한 경로만 허용하고 외부 직접 접근과 기타 통신은 차단됨을 시험한다. 규칙과 시험을 검수하기 전까지 기본 1박스 실행을 유지한다. 검수 뒤 별도 전환 여부를 결정한다. |

R-01과 R-02는 병행할 수 있다. R-03은 두 결과와 승인을 받아 진행한다. R-04와 R-05는 해당 운영 기능을 켜기 위한 검증 항목이다.

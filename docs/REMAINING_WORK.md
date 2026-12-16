# 남은 작업 현황 (2026-12-16)

코드는 [`night/legal-1217`](https://github.com/ai-agent-orchestrator/legal-security-refactor/tree/night/legal-1217) 브랜치에 있고 `main`에는 아직 병합하지 않았습니다. L-00~L-13 명세는 모두 끝났습니다.

## 원래 남은 일 대비 ([최종 설계·개발계획서](FINAL_DEVELOPMENT_PLAN.md) 5-2)

| 원래 남은 일 | 상태 |
|---|---|
| 1. 6 layer 튜닝 (R1~R8) | 완료 |
| 2. 주민번호·카드 검사 보강 | 안 하기로 결정 |
| 3. 회원 DB | 완료 (L-01~L-03) |
| 4. OpenShell 실측 | 스크립트만 있음 (L-12), 실행 남음 |
| 5. 실제 모델 1건 | 경로만 있음 (L-09), 호출 남음 |
| 6. 상용 B안: 예산, Redis, 분류기, 박스 2개 | L-04~L-07, L-10, L-11 완료. 분류기는 가짜, 박스 간 통신 미완 |
| 7. 베이스 이미지 고정 + 자동 갱신 | 완료 (L-13), 자동 갱신은 `main` 병합 뒤 동작 |

## 앞으로 할 일

| 항목 | 필요한 것 |
|---|---|
| L-09~L-13 독립 검수 | 작성자(Claude)와 다른 검토 |
| `main` 병합 | 검수와 승인 |
| OpenShell 실측 (`sh openshell/verify.sh`) | Docker, OpenShell (Windows는 WSL2) |
| 박스 2개 사이 통신 | 허용 문법 실측 |
| 실제 AI 모델 1회 호출 | 비용 승인 |
| NemoClaw 적용 | A안·B안 선택, 단위별 명세 작성 ([6 layer 튜닝 계획서](SIX_LAYER_TUNING_PLAN.md) 7·8장) |
